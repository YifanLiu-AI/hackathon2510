"""Validate settings before applying them to a live session or writing a profile."""

from __future__ import annotations

import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path

from .gestures import normalize_profile

DEFAULT_SETTINGS = {
    "smoothing": 0.3,
    "power_factor": 2.0,
    "edge_boost": 1.5,
}
BOUNDS = {
    "smoothing": (0.1, 0.9),
    "power_factor": (1.0, 3.0),
    "edge_boost": (1.0, 3.0),
}


def normalize(values: dict, *, strict: bool = False) -> dict[str, float]:
    """Clamp live API values as before. Reject malformed or nonfinite input."""
    if not isinstance(values, dict):
        raise ValueError("配置需要 JSON 对象")
    parsed = {}
    for key, value in values.items():
        if key not in BOUNDS:
            raise ValueError(f"未知参数 {key}")
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise ValueError(f"{key} 需要数字")
        try:
            number = float(value)
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"{key} 需要有限数字") from exc
        if not math.isfinite(number):
            raise ValueError(f"{key} 需要有限数字")
        lower, upper = BOUNDS[key]
        if strict and (isinstance(value, str) or not lower <= number <= upper):
            raise ValueError(f"{key} 需要 {lower} 到 {upper} 之间的数字")
        parsed[key] = min(upper, max(lower, number))
    return parsed


class SettingsStore:
    def __init__(self, db_path: str = "data/waytoagi.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value REAL NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS gesture_profile ("
                "id INTEGER PRIMARY KEY CHECK(id = 1), profile TEXT NOT NULL)"
            )
            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)",
                    (key, value),
                )

    def load(self) -> dict[str, float]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
        saved = {key: value for key, value in rows if key in BOUNDS}
        return {**DEFAULT_SETTINGS, **normalize(saved)}

    def save(self, **values: float):
        if not values:
            return
        settings = normalize(values)
        with closing(self._connect()) as conn, conn:
            for key, value in settings.items():
                conn.execute(
                    "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (key, value),
                )

    def load_profile(self) -> dict:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT profile FROM gesture_profile WHERE id=1").fetchone()
        return normalize_profile(json.loads(row[0]) if row else {})

    def save_profile(self, values: dict):
        profile = json.dumps(normalize_profile(values), sort_keys=True)
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO gesture_profile(id, profile) VALUES(1, ?) "
                "ON CONFLICT(id) DO UPDATE SET profile=excluded.profile",
                (profile,),
            )
