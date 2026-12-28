import os
import secrets
from dataclasses import dataclass, field


@dataclass(frozen=True)
class AppConfig:
    host: str = "127.0.0.1"
    port: int = 5000
    secret_key: str = field(default_factory=lambda: secrets.token_hex(32), repr=False)
    camera_index: int = 0
    frame_width: int = 1280
    frame_height: int = 720
    frame_fps: int = 30
    cors_origin: str = ""
    disable_mouse: bool = False
    settings_db_path: str = "data/waytoagi.db"
    disable_keyboard: bool = False

    def __post_init__(self):
        if not self.local:
            object.__setattr__(self, "disable_mouse", True)
            object.__setattr__(self, "disable_keyboard", True)

    @property
    def local(self) -> bool:
        return self.host.lower() in {"127.0.0.1", "localhost", "::1"}

    @classmethod
    def from_env(cls) -> "AppConfig":
        return cls(
            host=os.getenv("HOST", "127.0.0.1"),
            port=int(os.getenv("PORT", "5000")),
            secret_key=os.getenv("SECRET_KEY") or secrets.token_hex(32),
            camera_index=int(os.getenv("CAMERA_INDEX", "0")),
            frame_width=int(os.getenv("FRAME_WIDTH", "1280")),
            frame_height=int(os.getenv("FRAME_HEIGHT", "720")),
            frame_fps=int(os.getenv("FRAME_FPS", "30")),
            cors_origin=os.getenv("CORS_ORIGIN", ""),
            disable_mouse=os.getenv("DISABLE_MOUSE", "0").lower() not in {"0", "false"},
            disable_keyboard=os.getenv("DISABLE_KEYBOARD", "0").lower() not in {"0", "false"},
            settings_db_path=os.getenv("SETTINGS_DB_PATH", "data/waytoagi.db"),
        )
