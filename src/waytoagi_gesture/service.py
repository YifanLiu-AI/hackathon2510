"""Camera lifecycle and dispatch for the MediaPipe desktop controller."""

from __future__ import annotations

import base64
import logging
import math
import threading
import time
from typing import Any

from .config import AppConfig
from .gestures import MOUSE_ACTIONS, GestureRecognizer, classify, distance, parse_shortcut
from .mapping import follow, target
from .settings_store import DEFAULT_SETTINGS, normalize

logger = logging.getLogger(__name__)


class _UnsupportedShortcut(ValueError):
    """The current desktop backend cannot send one or more of the requested keys."""


class _PyAutoGuiBackend:
    """Real input is isolated here. Keep PyAutoGUI's corner fail-safe active."""

    def __init__(self):
        import pyautogui

        self._api = pyautogui

    def size(self):
        return self._api.size()

    def move_to(self, x: int, y: int):
        self._api.moveTo(x, y, duration=0)

    def click(self):
        self._api.click()

    def right_click(self):
        self._api.rightClick()

    def double_click(self):
        self._api.doubleClick(interval=0.08)

    def scroll(self, amount: int):
        self._api.scroll(amount)

    def shortcut(self, *keys: str):
        # PyAutoGUI silently ignores unmapped keys. Check the entire chord
        # before pressing even its first modifier.
        missing = [key for key in keys if not self._api.isValidKey(key)]
        if missing:
            raise _UnsupportedShortcut(
                f"本机不支持 {'、'.join(missing)}，已暂停键鼠。请在「手势配置」中更换快捷键。"
            )
        if len(keys) == 1:
            self._api.press(keys[0])
        else:
            self._api.hotkey(*keys)


def open_camera(config: AppConfig):
    import cv2

    camera = cv2.VideoCapture(config.camera_index)
    try:
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, config.frame_width)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, config.frame_height)
        camera.set(cv2.CAP_PROP_FPS, config.frame_fps)
        if not camera.isOpened():
            raise RuntimeError("无法打开摄像头")
        return camera
    except Exception:
        camera.release()
        raise


def open_tracker():
    import mediapipe as mp

    return mp.solutions.hands.Hands(
        model_complexity=1,
        max_num_hands=2,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )


class GestureControlService:
    """Start in preview mode and opt in to each desktop device separately."""

    def __init__(self, config: AppConfig, *, backend=None, clock=time.monotonic):
        self.config = config
        self._clock = clock
        self.state_lock = threading.RLock()
        self.running = False
        self.thread: threading.Thread | None = None
        self.flip_horizontal = True
        self.recognizer = GestureRecognizer()
        self.mouse_enabled = self.keyboard_enabled = False
        self.mouse = backend
        self.screen_w, self.screen_h = 1920, 1080
        if not (config.disable_mouse and config.disable_keyboard):
            try:
                if self.mouse is None:
                    self.mouse = _PyAutoGuiBackend()
                self.screen_w, self.screen_h = self.mouse.size()
            except Exception as exc:
                logger.warning("无法连接桌面，继续预览手势: %s", exc)
                self.mouse = None
        self.mouse_available = self.mouse is not None and not config.disable_mouse
        self.keyboard_available = self.mouse is not None and not config.disable_keyboard

        self.power_factor = DEFAULT_SETTINGS["power_factor"]
        self.edge_boost = DEFAULT_SETTINGS["edge_boost"]
        self.smoothing_alpha = DEFAULT_SETTINGS["smoothing"]
        self.dead_zone = 0.05
        self.cursor_x = self.cursor_y = None
        self.fps = 0

    def get_runtime_settings(self) -> dict[str, float]:
        with self.state_lock:
            return {
                "smoothing": self.smoothing_alpha,
                "power_factor": self.power_factor,
                "edge_boost": self.edge_boost,
            }

    def apply_settings(
        self,
        smoothing: float | None = None,
        power_factor: float | None = None,
        edge_boost: float | None = None,
    ):
        request = {"smoothing": smoothing, "power_factor": power_factor, "edge_boost": edge_boost}
        values = normalize({key: value for key, value in request.items() if value is not None})
        with self.state_lock:
            self.smoothing_alpha = values.get("smoothing", self.smoothing_alpha)
            self.power_factor = values.get("power_factor", self.power_factor)
            self.edge_boost = values.get("edge_boost", self.edge_boost)

    def get_profile(self) -> dict:
        with self.state_lock:
            return dict(self.recognizer.profile)

    def apply_profile(self, **values):
        with self.state_lock:
            updated = GestureRecognizer({**self.get_profile(), **values})
            if updated.profile != self.recognizer.profile:
                updated.reset(require_release=self.running)
                self.recognizer = updated

    def control_status(self) -> dict:
        with self.state_lock:
            return {
                "running": self.running,
                "flipped": self.flip_horizontal,
                "mouse_available": self.mouse_available,
                "keyboard_available": self.keyboard_available,
                "mouse_enabled": self.mouse_enabled,
                "keyboard_enabled": self.keyboard_enabled,
                "profile": self.get_profile(),
            }

    def _result(self, success: bool, message: str) -> dict:
        return {**self.control_status(), "success": success, "message": message}

    def disarm(self) -> dict:
        """Drop pending gestures as well as both permissions, even during tracking."""
        with self.state_lock:
            self.mouse_enabled = self.keyboard_enabled = False
            self.cursor_x = self.cursor_y = None
            self.recognizer.reset(require_release=True)
            return self.control_status()

    def set_control(self, kind: str, enabled: bool) -> dict:
        with self.state_lock:
            if kind not in ("mouse", "keyboard") or type(enabled) is not bool:
                raise ValueError("控制类型或状态错误")
            label = "鼠标" if kind == "mouse" else "键盘"
            if enabled and not self.running:
                return {**self._result(False, "请先启动摄像头"), "enabled": False}
            if enabled and not getattr(self, kind + "_available"):
                return {**self._result(False, f"当前环境无法控制{label}"), "enabled": False}
            if getattr(self, kind + "_enabled") != enabled:
                setattr(self, kind + "_enabled", enabled)
                self.recognizer.reset(require_release=True)
                self.cursor_x = self.cursor_y = None
            msg = f"已{'启用' if enabled else '停用'}{label}控制"
            return {**self._result(True, msg), "enabled": enabled}

    def toggle_control(self, kind: str) -> dict:
        with self.state_lock:
            if kind not in ("mouse", "keyboard"):
                raise ValueError("控制类型错误")
            return self.set_control(kind, not getattr(self, kind + "_enabled"))

    def start(self) -> dict:
        with self.state_lock:
            if self.running:
                return self._result(False, "已在运行中")
            if self.thread and self.thread.is_alive():
                return self._result(False, "正在关闭上次采集，请稍候")
            self.disarm()
            self.recognizer.reset()
            self.fps = 0
            camera = tracker = None
            try:
                camera = open_camera(self.config)
                tracker = open_tracker()
                self.running = True
                self.thread = threading.Thread(
                    target=self.process_loop,
                    args=(camera, tracker),
                    daemon=True,
                    name="gesture-camera-loop",
                )
                self.thread.start()
            except Exception as exc:
                self.running = False
                self._release(camera, tracker)
                logger.exception("启动摄像头失败")
                return self._result(False, f"启动失败: {exc}")
            return self._result(True, "摄像头已启动")

    @staticmethod
    def _release(camera, tracker):
        for device, close in ((camera, "release"), (tracker, "close")):
            if device is not None:
                try:
                    getattr(device, close)()
                except Exception:
                    logger.exception("关闭采集设备失败")

    def stop(self) -> dict:
        with self.state_lock:
            self.running = False
            self.disarm()
            thread = self.thread
        # Only the reading thread releases its capture, even if a driver blocks.
        if thread and thread is not threading.current_thread() and thread.is_alive():
            thread.join(timeout=2)
        if thread and thread.is_alive():
            return self._result(True, "键鼠已停用，等待摄像头关闭")
        return self._result(True, "摄像头已停止")

    def process_loop(self, camera, tracker) -> None:
        message = "摄像头已停止"
        try:
            frame_count, last_fps_time = 0, self._clock()
            while self.running:
                ok, frame = camera.read()
                if not ok or frame is None:
                    message = "摄像头连接中断，键鼠已停用"
                    break
                if not self.running:
                    break
                payload = self._process_frame(tracker, frame)
                if payload and self.running:
                    self.on_frame(payload)
                frame_count += 1
                now = self._clock()
                if now - last_fps_time >= 1.0:
                    self.fps = round(frame_count / (now - last_fps_time))
                    frame_count, last_fps_time = 0, now
                time.sleep(0.01)
        except Exception:
            logger.exception("手势识别中断")
            message = "识别中断，键鼠已停用"
        finally:
            with self.state_lock:
                self.running = False
                self.disarm()
            self._release(camera, tracker)
            self.on_status({**self.control_status(), "message": message})

    def _process_frame(self, tracker, frame) -> dict | None:
        import cv2

        if self.flip_horizontal:
            frame = cv2.flip(frame, 1)
        results = tracker.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        hands = results.multi_hand_landmarks or ()
        gesture = None
        if hands:
            for hand in hands:
                self.draw_hand_skeleton(frame, hand)
            gesture = self.process_hand_gesture(hands[0])
        else:
            with self.state_lock:
                self.recognizer.reset(require_release=True)
        self.draw_overlay_info(frame, gesture)
        ok, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not ok:
            return None
        return {
            "image": base64.b64encode(buffer).decode("ascii"),
            "gesture": gesture,
            "fps": self.fps,
            "controls": self.control_status(),
        }

    def on_frame(self, payload: dict):
        """Set by the web adapter."""

    def on_status(self, payload: dict):
        """Notify the dashboard even when the camera has stopped producing frames."""

    def _dispatch(self, action: str) -> bool:
        if not self.running:
            return False
        if action not in MOUSE_ACTIONS:
            if not self.keyboard_enabled or not self.keyboard_available:
                return False
            self.mouse.shortcut(*parse_shortcut(action))
        elif not self.mouse_enabled or not self.mouse_available:
            return False
        elif action == "left_click":
            self.mouse.click()
        elif action == "right_click":
            self.mouse.right_click()
        elif action == "double_click":
            self.mouse.double_click()
        else:
            amount = self.recognizer.profile["scroll_amount"]
            self.mouse.scroll(amount if action == "scroll_up" else -amount)
        return True

    def process_hand_gesture(self, landmarks) -> dict[str, Any]:
        info = dict(type=None, pose=None, shortcut=None, mouse_pos=None, click=None, fired=False)
        with self.state_lock:
            if not self.running:
                return info
            points = landmarks.landmark
            if (
                len(points) != 21
                or not all(math.isfinite(p.x) and math.isfinite(p.y) for p in points)
                or distance(points[0], points[9]) < 1e-6
            ):
                self.recognizer.reset(require_release=True)
                return info
            pose = classify(points, self.recognizer.profile)
            info["pose"] = pose
            pending = self.recognizer.pending_fist
            event = self.recognizer.update(pose, self._clock())
            try:
                # Curling the index finger to click should not shift the target.
                if not pending and pose not in {"fist", "thumb_up", "thumb_down", "pinky"}:
                    self.update_mouse_position_advanced(points[8])
                if self.cursor_x is not None:
                    info["mouse_pos"] = (self.cursor_x, self.cursor_y)
                if event:
                    pose, action = event
                    info["pose"] = pose
                    info["type"] = action if action in MOUSE_ACTIONS else "shortcut"
                    if action.endswith("_click"):
                        info["click"] = action.removesuffix("_click")
                    if action not in MOUSE_ACTIONS:
                        info["shortcut"] = action
                    info["fired"] = self._dispatch(action)
            except _UnsupportedShortcut as exc:
                self.disarm()
                info["message"] = str(exc)
            except Exception:
                logger.exception("桌面输入失败，已停用键鼠")
                self.disarm()
                info["message"] = "桌面输入失败，已停用键鼠"
        if "message" in info:
            self.on_status({**self.control_status(), "message": info["message"]})
        return info

    calculate_distance = staticmethod(distance)

    def update_mouse_position_advanced(self, finger_tip):
        goal = target(
            finger_tip.x,
            finger_tip.y,
            self.screen_w,
            self.screen_h,
            self.power_factor,
            self.edge_boost,
            self.dead_zone,
        )
        if goal is None:
            return
        last = None if self.cursor_x is None else (self.cursor_x, self.cursor_y)
        self.cursor_x, self.cursor_y = follow(last, goal, self.smoothing_alpha)
        if self.running and self.mouse_enabled and self.mouse_available:
            self.mouse.move_to(self.cursor_x, self.cursor_y)

    @staticmethod
    def draw_hand_skeleton(frame, landmarks):
        import cv2

        h, w, _ = frame.shape
        connections = [
            [0, 1],
            [1, 2],
            [2, 3],
            [3, 4],
            [0, 5],
            [5, 6],
            [6, 7],
            [7, 8],
            [0, 9],
            [9, 10],
            [10, 11],
            [11, 12],
            [0, 13],
            [13, 14],
            [14, 15],
            [15, 16],
            [0, 17],
            [17, 18],
            [18, 19],
            [19, 20],
            [5, 9],
            [9, 13],
            [13, 17],
        ]

        for start_idx, end_idx in connections:
            start = landmarks.landmark[start_idx]
            end = landmarks.landmark[end_idx]
            start_point = (int(start.x * w), int(start.y * h))
            end_point = (int(end.x * w), int(end.y * h))
            cv2.line(frame, start_point, end_point, (220, 100, 50), 3, cv2.LINE_AA)

        for idx, landmark in enumerate(landmarks.landmark):
            x, y = int(landmark.x * w), int(landmark.y * h)
            if idx == 0:
                cv2.circle(frame, (x, y), 8, (50, 50, 255), -1, cv2.LINE_AA)
                cv2.circle(frame, (x, y), 8, (220, 100, 50), 2, cv2.LINE_AA)
            else:
                cv2.circle(frame, (x, y), 5, (255, 255, 255), -1, cv2.LINE_AA)
                cv2.circle(frame, (x, y), 5, (220, 100, 50), 2, cv2.LINE_AA)

    def draw_overlay_info(self, frame, gesture_info: dict | None):
        import cv2

        cv2.putText(
            frame,
            f"FPS: {self.fps}",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )
        for row, (label, active) in enumerate(
            (("Mouse", self.mouse_enabled), ("Keyboard", self.keyboard_enabled))
        ):
            color = (0, 255, 0) if active else (150, 150, 150)
            cv2.putText(
                frame,
                f"{label}: {'ON' if active else 'OFF'}",
                (20, 75 + row * 35),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                color,
                2,
                cv2.LINE_AA,
            )

        if gesture_info and gesture_info["type"]:
            self.draw_glass_card(frame, gesture_info)

    @staticmethod
    def draw_glass_card(frame, gesture_info):
        import cv2

        action = gesture_info.get("shortcut") or gesture_info["type"].replace("_", " ")
        message = action.upper()
        font = cv2.FONT_HERSHEY_SIMPLEX
        width, height = cv2.getTextSize(message, font, 0.75, 2)[0]
        x, y = max(10, frame.shape[1] - width - 36), 55
        overlay = frame.copy()
        cv2.rectangle(overlay, (x - 10, y - height - 10), (x + width + 10, y + 10), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)
        cv2.putText(frame, message, (x, y), font, 0.75, (255, 255, 255), 2, cv2.LINE_AA)
