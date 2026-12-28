"""HTTP and Socket.IO behavior with generated hand landmarks and no OS input."""

import sqlite3
from types import SimpleNamespace
from unittest.mock import Mock

try:
    import pytest
except ImportError:
    from unittest import SkipTest

    raise SkipTest("HTTP integration needs the optional test environment") from None

from test_gestures import hand

from waytoagi_gesture.config import AppConfig
from waytoagi_gesture.gestures import DEFAULT_PROFILE, RANGES
from waytoagi_gesture.service import GestureControlService
from waytoagi_gesture.settings_store import SettingsStore

pytest.importorskip("flask_socketio")
pytest.importorskip("flask_cors")
from waytoagi_gesture.web import create_app, socketio


def console(tmp_path, **options):
    config = AppConfig(settings_db_path=str(tmp_path / "desktop.db"), **options)
    backend = Mock()
    backend.size.return_value = (1280, 720)
    service = GestureControlService(config, backend=backend)
    backend.reset_mock()
    app = create_app(config, service)
    return app, service, backend


def test_console_is_self_contained(tmp_path):
    app, service, backend = console(tmp_path)
    client = app.test_client()
    page = client.get("/").get_data(as_text=True)
    for asset in ("vendor/socket.io.min.js", "controller.js", "controller.css", "app.js"):
        assert asset in page
        assert client.get("/" + asset).status_code == 200
    assert "cdn.socket.io" not in page
    assert 'id="btnKeyboard"' in page and 'id="profileDialog"' in page
    assert not service.running and not backend.method_calls


def test_start_preview_rebind_and_trigger_a_single_keyboard_action(tmp_path):
    app, service, backend = console(tmp_path)
    client = app.test_client()
    assert client.post("/api/keyboard/toggle").status_code == 400
    service.running = True
    status = client.get("/api/controls").json
    assert not status["keyboard_enabled"] and not status["mouse_enabled"]
    assert client.post("/api/mouse/toggle").json["enabled"]
    assert client.post("/api/keyboard/toggle").json["enabled"]
    response = client.put("/api/gestures", json={"pinch": "right", "scroll_amount": 6})
    assert response.json["success"]
    assert not service.keyboard_enabled and not service.mouse_enabled
    assert client.post("/api/keyboard/toggle").json["enabled"]
    service._clock = Mock(side_effect=[0, 0.2, 0.32, 0.6])
    for name in ("point", "pinch", "pinch", "pinch"):
        service.process_hand_gesture(SimpleNamespace(landmark=hand(name)))
    backend.shortcut.assert_called_once_with("right")
    assert len(backend.method_calls) == 1
    assert client.post("/api/controls/disarm").json["running"]
    assert not service.keyboard_enabled
    assert not client.post("/api/camera/stop").json["running"]
    reopened, _, _ = console(tmp_path)
    assert reopened.test_client().get("/api/gestures").json["profile"] == {
        **DEFAULT_PROFILE,
        "pinch": "right",
        "scroll_amount": 6,
    }
    assert not reopened.test_client().get("/api/controls").json["keyboard_enabled"]


def test_migrate_existing_settings_without_overwriting_the_pointer(tmp_path):
    with sqlite3.connect(tmp_path / "desktop.db") as db:
        db.execute("CREATE TABLE app_settings (key TEXT PRIMARY KEY, value REAL NOT NULL)")
        db.execute("INSERT INTO app_settings VALUES ('smoothing', 0.75)")
    app, service, _ = console(tmp_path)
    assert service.get_runtime_settings()["smoothing"] == 0.75
    assert service.get_profile() == DEFAULT_PROFILE
    data = app.test_client().get("/api/gestures").json
    assert data["ranges"] == {name: list(bounds) for name, bounds in RANGES.items()}
    assert app.test_client().put("/api/gestures", json={"pinch": "Space"}).status_code == 200
    store = SettingsStore(str(tmp_path / "desktop.db"))
    assert store.load()["smoothing"] == 0.75 and store.load_profile()["pinch"] == "space"


def test_invalid_edit_or_save_error_is_atomic(tmp_path, monkeypatch):
    app, service, _ = console(tmp_path)
    client = app.test_client()
    for payload in ([], {}, {"foo": "ctrl+c"}, {"pinch": "ctrl+bad key"}, {"cooldown": 10}):
        assert client.put("/api/gestures", json=payload).status_code == 400
    monkeypatch.setattr(SettingsStore, "save_profile", Mock(side_effect=sqlite3.OperationalError))
    assert client.put("/api/gestures", json={"pinch": "space"}).status_code == 500
    assert service.get_profile() == DEFAULT_PROFILE
    assert SettingsStore(str(tmp_path / "desktop.db")).load_profile() == DEFAULT_PROFILE


def test_controls_stay_local_even_with_a_custom_viewer_origin(tmp_path):
    app, service, _ = console(tmp_path, cors_origin="*")
    client = app.test_client()
    service.running = True
    for headers in ({"Origin": "https://example.org"}, {"Host": "example.org"}):
        assert client.post("/api/mouse/toggle", headers=headers).status_code == 403
        assert client.put("/api/gestures", json={"pinch": "p"}, headers=headers).status_code == 403
    peer = {"REMOTE_ADDR": "192.0.2.2"}
    assert client.post("/api/keyboard/toggle", environ_overrides=peer).status_code == 403
    assert not service.keyboard_enabled and not service.mouse_enabled
    assert service.get_profile() == DEFAULT_PROFILE


def test_view_only_and_independent_switches(tmp_path):
    app, service, _ = console(tmp_path, disable_keyboard=True)
    service.running = True
    assert app.test_client().post("/api/keyboard/toggle").status_code == 409
    assert app.test_client().post("/api/mouse/toggle").json["enabled"]
    outside, _, _ = console(tmp_path, host="0.0.0.0")
    assert outside.test_client().post("/api/mouse/toggle").status_code == 403


def test_losing_console_connection_disarms_without_touching_a_device(tmp_path, monkeypatch):
    app, service, backend = console(tmp_path)
    service.running = True
    # Socket.IO's in-process client does not assign REMOTE_ADDR.
    old = socketio.server._handle_eio_connect

    def local_client(sid, environ):
        environ["REMOTE_ADDR"] = "127.0.0.1"
        return old(sid, environ)

    monkeypatch.setattr(socketio.server, "_handle_eio_connect", local_client)
    socket = socketio.test_client(app)
    assert socket.is_connected()
    assert any(item["name"] == "control_status" for item in socket.get_received())
    assert app.test_client().post("/api/keyboard/toggle").json["enabled"]
    socket.disconnect()
    assert service.running and not service.keyboard_enabled and not service.mouse_enabled
    assert not backend.method_calls
