from __future__ import annotations

import logging
import sqlite3
import threading
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit

from .config import AppConfig
from .gestures import DEFAULT_PROFILE, RANGES, normalize_profile
from .settings_store import SettingsStore, normalize

if TYPE_CHECKING:
    from .service import GestureControlService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

socketio = SocketIO(async_mode="threading")


def create_app(config: AppConfig, service: GestureControlService | None = None):
    root = Path(__file__).resolve().parent
    static_dir = root / "static"

    app = Flask(__name__, static_folder=str(static_dir), static_url_path="")
    app.config["SECRET_KEY"] = config.secret_key
    if config.cors_origin:
        CORS(app, resources={r"/*": {"origins": config.cors_origin}})
    socketio.init_app(app, cors_allowed_origins=config.cors_origin or None)

    loopback = {"127.0.0.1", "localhost", "::1"}

    @app.before_request
    def check_console_origin():
        origin = request.headers.get("Origin")
        host = urlsplit(request.host_url).hostname
        if config.local and host not in loopback:
            return jsonify(success=False, message="请使用本机地址"), 403
        if request.method not in {"POST", "PUT"}:
            return
        same_origin = not origin or origin == request.host_url.rstrip("/")
        if request.path in {"/api/mouse/toggle", "/api/keyboard/toggle", "/api/gestures"}:
            if not config.local or request.remote_addr not in loopback or not same_origin:
                return jsonify(
                    success=False, enabled=False, message="请在本机控制台使用此操作"
                ), 403
        elif not same_origin and config.cors_origin not in ("*", origin):
            return jsonify(success=False, message="请在本机控制台使用此操作"), 403

    if service is None:
        from .service import GestureControlService

        service = GestureControlService(config)
    settings_store = SettingsStore(config.settings_db_path)
    settings_lock = threading.Lock()
    service.apply_settings(**settings_store.load())
    service.apply_profile(**settings_store.load_profile())

    def on_frame(payload):
        socketio.emit("video_frame", payload)

    def on_status(payload):
        socketio.emit("control_status", payload)

    def reply(payload, code=200):
        on_status(payload)
        return jsonify(payload), code

    service.on_frame = on_frame
    service.on_status = on_status

    @app.get("/healthz")
    def healthz():
        return jsonify({"status": "ok", "running": service.running})

    @app.route("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.post("/api/camera/start")
    def start_camera():
        return reply(service.start())

    @app.post("/api/camera/stop")
    def stop_camera():
        return reply(service.stop())

    @app.get("/api/controls")
    def get_controls():
        return jsonify(service.control_status())

    def toggle(kind: str):
        if getattr(config, "disable_" + kind) or not getattr(service, kind + "_available"):
            return jsonify(success=False, enabled=False, message="当前环境只允许预览此操作"), 409
        result = service.toggle_control(kind)
        return reply(result, 200 if result["success"] else 400)

    @app.post("/api/mouse/toggle")
    def toggle_mouse():
        return toggle("mouse")

    @app.post("/api/keyboard/toggle")
    def toggle_keyboard():
        return toggle("keyboard")

    @app.post("/api/controls/disarm")
    def disarm():
        return reply({**service.disarm(), "success": True, "message": "键鼠控制已暂停"})

    @app.get("/api/gestures")
    def gesture_profile():
        return jsonify(profile=service.get_profile(), defaults=DEFAULT_PROFILE, ranges=RANGES)

    @app.put("/api/gestures")
    def save_gestures():
        patch = request.get_json(silent=True)
        if not isinstance(patch, dict) or not patch:
            return jsonify(success=False, message="请提供手势配置"), 400
        try:
            with settings_lock, service.state_lock:
                profile = normalize_profile({**service.get_profile(), **patch})
                settings_store.save_profile(profile)
                service.disarm()
                service.apply_profile(**profile)
                result = service.control_status()
        except ValueError as exc:
            return jsonify(success=False, message=str(exc)), 400
        except sqlite3.Error:
            return jsonify(success=False, message="配置写入失败，请检查数据库路径"), 500
        return reply({**result, "success": True, "message": "设置已保存，请重新启用需要的控制"})

    @app.post("/api/settings/flip")
    def toggle_flip():
        with service.state_lock:
            service.flip_horizontal = not service.flip_horizontal
            flipped = service.flip_horizontal
        return reply({**service.control_status(), "success": True, "flipped": flipped})

    @app.post("/api/settings")
    def update_settings():
        try:
            update = normalize(request.get_json(silent=True))
            with settings_lock:
                settings_store.save(**update)
                service.apply_settings(**update)
                settings = service.get_runtime_settings()
        except (TypeError, ValueError) as exc:
            return jsonify({"success": False, "message": str(exc)}), 400
        except sqlite3.Error:
            return jsonify({"success": False, "message": "配置写入失败，请检查数据库路径"}), 500
        return jsonify({"success": True, "settings": settings})

    @app.get("/api/settings")
    def get_settings():
        with settings_lock:
            return jsonify({"success": True, "settings": service.get_runtime_settings()})

    @socketio.on("connect")
    def handle_connect(auth=None):
        if config.local and (
            request.remote_addr not in loopback
            or urlsplit(request.host_url).hostname not in loopback
        ):
            return False
        emit("control_status", service.control_status())
        emit("status", {"message": "已连接到服务器"})

    @socketio.on("disconnect")
    def handle_disconnect(reason=None):
        on_status({**service.disarm(), "message": "控制台已断开，键鼠控制已暂停"})
        logger.info("客户端断开连接")

    app.gesture_service = service
    app.gesture_config = config
    return app


def create_default_app():
    config = AppConfig.from_env()
    app = create_app(config)
    return app, config


def run():
    app, config = create_default_app()
    print("🚀 WayToAGI 手势控制系统启动中...")
    print(f"📱 访问地址: http://localhost:{config.port}")
    socketio.run(app, host=config.host, port=config.port, debug=False)
