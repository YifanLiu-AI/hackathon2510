from waytoagi_gesture.config import AppConfig


def test_config_defaults(monkeypatch):
    for key in ("HOST", "PORT", "CORS_ORIGIN", "DISABLE_MOUSE", "DISABLE_KEYBOARD"):
        monkeypatch.delenv(key, raising=False)
    cfg = AppConfig.from_env()
    assert cfg.port == 5000
    assert cfg.host == "127.0.0.1"
    assert not cfg.disable_mouse and not cfg.disable_keyboard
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


def test_output_switches_and_loopback(monkeypatch):
    monkeypatch.setenv("HOST", "localhost")
    monkeypatch.setenv("DISABLE_KEYBOARD", "true")
    monkeypatch.setenv("DISABLE_MOUSE", "false")
    cfg = AppConfig.from_env()
    assert cfg.disable_keyboard and not cfg.disable_mouse
    for host in ("0.0.0.0", "::", "192.168.0.1"):
        cfg = AppConfig(host=host)
        assert cfg.disable_mouse and cfg.disable_keyboard
