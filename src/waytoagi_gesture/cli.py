"""CLI entrypoint for WayToAGI Gesture Control."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from .config import AppConfig
from .doctor import run_doctor
from .settings_store import BOUNDS, SettingsStore, normalize


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="WayToAGI Gesture Control CLI")
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("run", help="启动 Web 服务")

    doctor = subparsers.add_parser("doctor", help="运行环境自检")
    doctor.add_argument("--check-camera", action="store_true", help="检查摄像头可用性")
    profile = subparsers.add_parser("profile", help="检查离线练习台导出的设置")
    profile.add_argument("file", type=Path, help="gesture-settings.json")
    profile.add_argument("--save", type=Path, metavar="DB", help="写入指定的 SQLite 设置库")
    return parser


def _print_doctor(result: dict) -> None:
    print("\nWayToAGI Doctor")
    print("=" * 56)
    for item in result["checks"]:
        print(f"[{item['status'].upper():4s}] {item['name']:14s} {item['detail']}")
    print("-" * 56)
    print(f"Summary: pass={result['passed']} warn={result['warned']} fail={result['failed']}")


def run(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    command = args.command or "run"
    if command == "profile":
        try:
            with args.file.open("rb") as stream:
                raw = stream.read(4097)
            if len(raw) > 4096:
                raise ValueError("设置文件不能超过 4 KiB")
            values = normalize(json.loads(raw.decode("utf-8")), strict=True)
            if values.keys() != BOUNDS.keys():
                raise ValueError("请提供 smoothing、power_factor 和 edge_boost 三项设置")
            if args.save:
                if args.save.resolve() == args.file.resolve():
                    raise ValueError("请选择单独的数据库路径")
                SettingsStore(str(args.save)).save(**values)
                print(f"已保存到 {args.save}")
            print(json.dumps(values, sort_keys=True))
            return 0
        except (OSError, ValueError, RecursionError, sqlite3.Error) as exc:
            print(f"设置检查失败，{exc}")
            return 1

    config = AppConfig.from_env()

    if command == "run":
        from .web import create_app, socketio

        app = create_app(config)
        print("🚀 WayToAGI 手势控制系统启动中...")
        address = "127.0.0.1" if config.host == "0.0.0.0" else config.host
        print(f"📱 访问地址: http://{address}:{config.port}")
        socketio.run(app, host=config.host, port=config.port, debug=False)
        return 0

    if command == "doctor":
        result = run_doctor(config, check_camera=bool(args.check_camera))
        _print_doctor(result)
        return 1 if result["failed"] > 0 else 0

    return 1
