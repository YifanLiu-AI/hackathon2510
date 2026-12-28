"""HTTP integration. The only service here is an in-memory settings object."""

from pathlib import Path

from waytoagi_gesture.config import AppConfig
from waytoagi_gesture.settings_store import DEFAULT_SETTINGS, SettingsStore


class DemoService:
    def __init__(self):
        self.settings = dict(DEFAULT_SETTINGS)

    def apply_profile(self, **values):
        self.profile = values

    def apply_settings(self, **values):
        self.settings.update(values)

    def get_runtime_settings(self):
        return dict(self.settings)


def client(tmp_path: Path):
    import pytest

    pytest.importorskip("flask_socketio")
    pytest.importorskip("flask_cors")
    from waytoagi_gesture.web import create_app

    config = AppConfig(settings_db_path=str(tmp_path / "settings.db"), disable_mouse=True)
    app = create_app(config, DemoService())
    return app.test_client()


def test_calibration_link_serves_the_actual_page(tmp_path):
    session = client(tmp_path)
    assert b"/gesture_config.html" in session.get("/").data
    page = session.get("/gesture_config.html")
    assert page.status_code == 200
    assert b'id="pad"' in page.data
    assert b'id="apply"' in page.data


def test_runtime_and_reopened_database_agree(tmp_path):
    session = client(tmp_path)
    response = session.post("/api/settings", json={"smoothing": "1.2", "power_factor": 2.3})
    expected = {**DEFAULT_SETTINGS, "smoothing": 0.9, "power_factor": 2.3}
    assert response.status_code == 200
    assert response.json["settings"] == expected
    assert SettingsStore(str(tmp_path / "settings.db")).load() == expected
    assert client(tmp_path).get("/api/settings").json["settings"] == expected


def test_invalid_payload_keeps_the_last_good_state(tmp_path):
    session = client(tmp_path)
    for invalid in ([], {"smoothing": 0.6, "edge_boost": "nan"}, {"smoothing": True}):
        response = session.post("/api/settings", json=invalid)
        assert response.status_code == 400
        assert session.get("/api/settings").json["settings"] == DEFAULT_SETTINGS
    assert SettingsStore(str(tmp_path / "settings.db")).load() == DEFAULT_SETTINGS


def test_failed_save_leaves_runtime_alone(tmp_path, monkeypatch):
    import sqlite3

    session = client(tmp_path)

    def failed_save(self, **kwargs):
        raise sqlite3.OperationalError("example error")

    monkeypatch.setattr(SettingsStore, "save", failed_save)
    assert session.post("/api/settings", json={"smoothing": 0.8}).status_code == 500
    assert session.get("/api/settings").json["settings"] == DEFAULT_SETTINGS


def test_demo_mode_does_not_offer_mouse_control(tmp_path):
    session = client(tmp_path)
    response = session.post("/api/mouse/toggle")
    assert response.status_code == 409
    assert not response.json["enabled"]


def test_local_console_accepts_its_own_origin(tmp_path):
    session = client(tmp_path)
    response = session.post(
        "/api/settings", json={"smoothing": 0.4}, headers={"Origin": "http://localhost"}
    )
    assert response.json["settings"]["smoothing"] == 0.4
