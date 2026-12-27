from waytoagi_gesture.config import AppConfig


def test_config_defaults(monkeypatch):
    for key in ("HOST", "PORT", "CORS_ORIGIN", "DISABLE_MOUSE"):
        monkeypatch.delenv(key, raising=False)
    cfg = AppConfig.from_env()
    assert cfg.port == 5000
    assert cfg.host == "127.0.0.1"
    assert cfg.disable_mouse
    assert not cfg.cors_origin


def test_config_override(monkeypatch):
    monkeypatch.setenv("PORT", "7001")
    monkeypatch.setenv("DISABLE_MOUSE", "1")
    cfg = AppConfig.from_env()
    assert cfg.port == 7001
    assert cfg.disable_mouse is True


def test_desktop_opt_in(monkeypatch):
    monkeypatch.setenv("DISABLE_MOUSE", "0")
    assert not AppConfig.from_env().disable_mouse
    monkeypatch.setenv("DISABLE_MOUSE", "typo")
    assert AppConfig.from_env().disable_mouse
