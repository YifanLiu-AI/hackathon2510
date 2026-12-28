"""MediaPipe landmark geometry and edge-triggered actions. No device or GUI imports."""

from __future__ import annotations

import math
import string

MOUSE_ACTIONS = frozenset({"left_click", "right_click", "double_click", "scroll_up", "scroll_down"})
MODIFIERS = frozenset({"ctrl", "shift", "alt", "command", "win"})
KEYS = {
    *string.ascii_lowercase,
    *string.digits,
    *(f"f{n}" for n in range(1, 13)),
    "left",
    "right",
    "up",
    "down",
    "pageup",
    "pagedown",
    "home",
    "end",
    "insert",
    "delete",
    "space",
    "enter",
    "esc",
    "tab",
    "backspace",
    "printscreen",
    "playpause",
    "nexttrack",
    "prevtrack",
    "volumeup",
    "volumedown",
    "volumemute",
}
DEFAULT_PROFILE = {
    "fist": "left_click",
    "double_fist": "double_click",
    "peace": "right_click",
    "thumb_up": "scroll_up",
    "pinch": "ctrl+c",
    "middle_tip": "left_click",
    "middle_mid": "right_click",
    "three": "none",
    "palm": "none",
    "thumb_down": "none",
    "pinky": "none",
    "pinch_threshold": 0.05,
    "left_threshold": 0.05,
    "right_threshold": 0.05,
    "cooldown": 0.3,
    "double_click_window": 0.4,
    "scroll_amount": 3,
}
RANGES = {
    "pinch_threshold": (0.01, 0.15),
    "left_threshold": (0.01, 0.15),
    "right_threshold": (0.01, 0.15),
    "cooldown": (0, 2),
    "double_click_window": (0.2, 1.0),
    "scroll_amount": (1, 10),
}


def parse_shortcut(value: str) -> tuple[str, ...]:
    """One main key, optionally preceded by up to three different modifiers."""
    if isinstance(value, str) and len(value) <= 48:
        parts = tuple(part.strip().lower() for part in value.split("+"))
        modifiers = parts[:-1]
        if (
            len(modifiers) <= 3
            and len(set(modifiers)) == len(modifiers)
            and set(modifiers) <= MODIFIERS
            and parts[-1] in KEYS
        ):
            return parts
    raise ValueError("请填写单个按键或组合键，如 space、ctrl+c、ctrl+shift+s")


def normalize_profile(profile: dict) -> dict:
    """Validate a complete or partial local profile and return all fields."""
    if not isinstance(profile, dict) or profile.keys() - DEFAULT_PROFILE.keys():
        raise ValueError("手势配置存在未知字段或格式错误")
    result = dict(DEFAULT_PROFILE)
    for name, value in profile.items():
        if name in RANGES:
            low, high = RANGES[name]
            if type(value) not in (float, int) or not low <= value <= high:
                raise ValueError(f"{name} 需要 {low} 到 {high} 之间的数字")
            if name == "scroll_amount" and not isinstance(value, int):
                raise ValueError("滚动量需要是整数")
            result[name] = value
        else:
            if not isinstance(value, str):
                raise ValueError(f"{name} 需要一个动作名称或快捷键")
            action = value.strip().lower()
            if action not in MOUSE_ACTIONS and action != "none":
                action = "+".join(parse_shortcut(value))
            result[name] = action
    return result


def distance(a, b) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def _extended(points, tip: int) -> bool | None:
    """Compare the tip and proximal joint to the wrist, independent of hand side."""
    wrist, knuckle, pip, end = points[0], points[tip - 3], points[tip - 2], points[tip]
    length = distance(knuckle, pip)
    if length < 1e-6:
        return None
    reach = distance(knuckle, end) / length
    advance = (distance(wrist, end) - distance(wrist, pip)) / length
    if reach > 1.4 and advance > 0.25:
        return True
    if reach < 0.95 or advance <= 0:
        return False
    return None


def classify(points, profile: dict) -> str | None:
    """Return one pose for the 21 ordered landmarks supplied by MediaPipe Hands."""
    if len(points) != 21:
        return None
    thumb = points[4]
    fingers = tuple(_extended(points, tip) for tip in (8, 12, 16, 20))
    if fingers == (False, False, False, False):
        # A closed hand can bring several fingertips into contact with the thumb.
        dx, dy = thumb.x - points[2].x, thumb.y - points[2].y
        if abs(dy) > max(abs(dx), 0.4 * distance(points[0], points[9])):
            return "thumb_up" if dy < 0 else "thumb_down"
        return "fist"

    # Retain the original contact points, thresholds and left-before-right priority.
    if distance(thumb, points[12]) < profile["left_threshold"]:
        return "middle_tip"
    if distance(thumb, points[10]) < profile["right_threshold"]:
        return "middle_mid"
    if distance(thumb, points[8]) < profile["pinch_threshold"]:
        return "pinch"

    if fingers == (True, True, False, False):
        # Parallel fingers are not a V sign.
        if distance(points[8], points[12]) > 1.2 * distance(points[5], points[9]):
            return "peace"
    if fingers == (True, True, True, False):
        return "three"
    if fingers == (True, True, True, True):
        return "palm"
    if fingers == (False, False, False, True):
        return "pinky"
    return None


class GestureRecognizer:
    """Convert poses to discrete actions, using a caller-supplied monotonic clock."""

    def __init__(self, profile: dict | None = None):
        self.profile = normalize_profile({} if profile is None else profile)
        self.reset()

    def reset(self, *, require_release: bool = False) -> None:
        self._locked = require_release
        self._candidate: str | None = None
        self._since = 0.0
        self._last = -math.inf
        self._direct: str | None = None
        self._needs_stable_release = False
        self._release_time: float | None = None
        self._pending_fist: float | None = None

    @property
    def pending_fist(self) -> bool:
        return self._pending_fist is not None

    def _emit(self, pose: str, now: float) -> tuple[str, str] | None:
        action = self.profile[pose]
        if action == "none" or now - self._last < self.profile["cooldown"]:
            return None
        self._last = now
        return pose, action

    def update(self, pose: str | None, now: float) -> tuple[str, str] | None:
        """Consume one tracked frame. Losing tracking should call reset instead."""
        double = self.profile["double_fist"] != "none"
        if pose and self.profile[pose] == "none" and not (pose == "fist" and double):
            pose = None
        # A single missed frame must not rearm a held shortcut or turn one
        # fist into two. Original middle-finger clicks still release immediately.
        if self._locked and self._needs_stable_release:
            if pose is None and self._release_time is None:
                self._release_time = now
            if self._release_time is not None and now - self._release_time >= 0.05:
                self._locked = self._needs_stable_release = False
            if pose is not None:
                self._release_time = None
        if pose != self._candidate:
            self._candidate = pose
            self._since = now

        # Delay a single fist until a second fist is ruled out. Never synthesize
        # a left click in addition to the two clicks in a double-click.
        if self._pending_fist is not None:
            deadline = self._pending_fist + self.profile["double_click_window"]
            second = pose == "fist" and not self._locked and self._since <= deadline
            if now >= deadline and not second:
                self._pending_fist = None
                return self._emit("fist", now)

        if pose is None:
            if not self._needs_stable_release:
                self._locked = False
                self._direct = None
            return None

        # The original contact may slide from a fingertip to the joint.
        # Keep waiting for the cooldown while that second contact is held.
        direct = pose in {"middle_tip", "middle_mid"} and self.profile[pose] in MOUSE_ACTIONS
        if self._locked and not (direct and self._direct and pose != self._direct):
            return None
        if direct:
            event = self._emit(pose, now)
            if event:
                self._locked = True
                self._needs_stable_release = False
                self._direct = pose
                self._pending_fist = None
            return event

        # Additional gestures must settle first, especially for shortcuts.
        if now - self._since < 0.06:
            return None
        self._locked = self._needs_stable_release = True
        self._release_time = self._direct = None
        if pose == "fist" and double:
            if self._pending_fist is None:
                self._pending_fist = now
                return None
            pose = "double_fist"
        self._pending_fist = None
        return self._emit(pose, now)
