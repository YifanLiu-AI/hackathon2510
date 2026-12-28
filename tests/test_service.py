"""Exercise the real controller with generated landmarks and recording-only backends."""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from test_gestures import hand

from waytoagi_gesture.service import GestureControlService, _PyAutoGuiBackend


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.time = 0.0
        self.device = Mock()
        self.device.size.return_value = (1280, 720)
        self.config = SimpleNamespace(disable_mouse=False, disable_keyboard=False)
        self.service = GestureControlService(
            self.config, backend=self.device, clock=lambda: self.time
        )
        self.service.running = True
        self.device.reset_mock()

    def send(self, pose: str, when: float):
        self.time = when
        return self.service.process_hand_gesture(SimpleNamespace(landmark=hand(pose)))

    def test_preview_does_not_send_desktop_input(self):
        info = self.send("middle_tip", 0)
        self.assertEqual(info["click"], "left")
        self.assertFalse(info["fired"])
        self.send("point", 0.1)
        self.send("pinch", 0.4)
        key = self.send("pinch", 0.5)
        self.assertEqual(key["shortcut"], "ctrl+c")
        self.assertFalse(key["fired"])
        self.assertEqual(self.device.method_calls, [])

    def test_keyboard_only_and_independent_of_the_mouse(self):
        self.assertTrue(self.service.toggle_control("keyboard")["enabled"])
        self.send("point", 0)
        self.send("pinch", 0.2)
        key = self.send("pinch", 0.3)
        self.assertEqual(key["type"], "shortcut")
        self.assertTrue(key["fired"])
        self.send("pinch", 1.0)
        self.send("point", 1.1)
        self.assertFalse(self.send("middle_tip", 1.4)["fired"])
        self.assertEqual(self.device.method_calls, [call.shortcut("ctrl", "c")])

    def test_original_pointer_and_clicks(self):
        self.service.set_control("mouse", True)
        self.assertEqual(self.send("point", 0)["mouse_pos"], (486, 211))
        self.send("middle_tip", 0.05)
        self.send("point", 0.2)
        self.send("middle_mid", 0.5)
        self.device.click.assert_called_once_with()
        self.device.right_click.assert_called_once_with()
        self.device.move_to.assert_called()
        self.device.shortcut.assert_not_called()

    def test_fists_scroll_and_peace(self):
        self.service.set_control("mouse", True)
        self.send("point", 0)
        for t, pose in enumerate(["fist", "fist", "point", "point", "fist", "fist"]):
            event = self.send(pose, 0.1 + t / 10)
        self.assertEqual((event["pose"], event["click"]), ("double_fist", "double"))
        self.device.double_click.assert_called_once_with()
        self.device.click.assert_not_called()
        for t, pose in [(1.0, "peace"), (2.0, "thumb_up")]:
            self.send("point", t - 0.2)
            self.send("point", t - 0.1)
            self.send(pose, t)
            self.assertTrue(self.send(pose, t + 0.1)["fired"])
        self.device.right_click.assert_called_once_with()
        self.device.scroll.assert_called_once_with(3)

    def test_all_extended_poses_are_remappable(self):
        self.service.apply_profile(
            three="alt+left",
            palm="playpause",
            thumb_down="scroll_down",
            pinky="ctrl+shift+s",
            scroll_amount=6,
        )
        self.service.set_control("mouse", True)
        self.service.set_control("keyboard", True)
        for t, pose in enumerate(("three", "palm", "thumb_down", "pinky"), start=1):
            self.send("point", t - 0.2)
            self.send("point", t - 0.1)
            self.send(pose, t)
            self.assertTrue(self.send(pose, t + 0.15)["fired"])
        self.assertEqual(
            self.device.shortcut.call_args_list,
            [call("alt", "left"), call("playpause"), call("ctrl", "shift", "s")],
        )
        self.device.scroll.assert_called_once_with(-6)

    def test_mappings_do_not_bypass_disabled_devices(self):
        disabled = SimpleNamespace(disable_mouse=True, disable_keyboard=True)
        service = GestureControlService(disabled, backend=self.device)
        service.running = True
        service.apply_profile(middle_tip="ctrl+s", pinch="right_click")
        for kind in ("keyboard", "mouse"):
            self.assertFalse(service.toggle_control(kind)["success"])
        self.assertFalse(service._dispatch("ctrl+s"))
        self.assertFalse(service._dispatch("right_click"))
        self.assertEqual(self.device.method_calls, [])

    def test_stop_cancels_pending_actions_and_disarms(self):
        self.service.set_control("keyboard", True)
        self.service.set_control("mouse", True)
        self.send("point", 0)
        self.send("fist", 0.1)
        self.send("fist", 0.2)
        self.device.reset_mock()
        self.assertTrue(self.service.stop()["success"])
        self.assertFalse(self.service.control_status()["mouse_enabled"])
        self.assertFalse(self.service.control_status()["keyboard_enabled"])
        self.assertFalse(self.service.toggle_control("keyboard")["success"])
        self.send("point", 0.9)
        self.assertEqual(self.device.method_calls, [])

    def test_change_requires_a_fresh_gesture(self):
        self.service.toggle_control("keyboard")
        self.send("point", 0)
        self.send("pinch", 0.1)
        self.service.apply_profile(pinch="volumeup")
        self.send("pinch", 0.5)
        self.send("pinch", 0.8)
        self.device.shortcut.assert_not_called()
        self.send("point", 1.0)
        self.send("pinch", 1.1)
        self.send("pinch", 1.2)
        self.device.shortcut.assert_called_once_with("volumeup")
        old = self.service.get_profile()
        with self.assertRaises(ValueError):
            self.service.apply_profile(pinch="esc", cooldown=-1)
        self.assertEqual(old, self.service.get_profile())

    def test_backend_failure_disarms_both_inputs(self):
        self.service.toggle_control("keyboard")
        self.service.toggle_control("mouse")
        self.device.move_to.side_effect = RuntimeError("input stopped")
        self.service.on_status = Mock()
        with self.assertLogs("waytoagi_gesture.service", level="ERROR"):
            self.send("point", 0.1)
        self.assertFalse(self.service.mouse_enabled)
        self.assertFalse(self.service.keyboard_enabled)
        self.service.on_status.assert_called_once()

    def test_real_adapter_calls_are_tested_against_a_fake_module(self):
        api = Mock()
        api.isValidKey.return_value = True
        with patch.dict(sys.modules, pyautogui=api):
            device = _PyAutoGuiBackend()
            device.shortcut("space")
            device.shortcut("alt", "right")
            device.double_click()
            device.scroll(-2)
        self.assertEqual(
            api.method_calls,
            [
                call.isValidKey("space"),
                call.press("space"),
                call.isValidKey("alt"),
                call.isValidKey("right"),
                call.hotkey("alt", "right"),
                call.doubleClick(interval=0.08),
                call.scroll(-2),
            ],
        )

    def test_unsupported_media_keys_and_modifiers_do_not_send_partial_shortcuts(self):
        for shortcut, missing in (
            ("playpause", {"playpause"}),
            ("ctrl+nexttrack", {"nexttrack"}),
            ("command+shift+s", {"command"}),
            ("command+shift+nexttrack", {"command", "nexttrack"}),
        ):
            with self.subTest(shortcut=shortcut):
                api = Mock()
                api.isValidKey.side_effect = lambda key: key not in missing
                with patch.dict(sys.modules, pyautogui=api):
                    self.service.mouse = _PyAutoGuiBackend()
                self.service.apply_profile(pinch=shortcut)
                self.service.on_status = Mock()
                self.service.set_control("keyboard", True)
                self.send("point", 0)
                self.send("pinch", 0.1)
                info = self.send("pinch", 0.2)
                self.assertFalse(info["fired"])
                self.assertEqual(info["shortcut"], shortcut)
                self.assertEqual(self.service.get_profile()["pinch"], shortcut)
                self.assertIn("手势配置", info["message"])
                for key in missing:
                    self.assertIn(key, info["message"])
                self.service.on_status.assert_called_once_with(
                    {**self.service.control_status(), "message": info["message"]}
                )
                self.assertFalse(self.service.keyboard_enabled)
                self.assertEqual(api.method_calls, [call.isValidKey(k) for k in shortcut.split("+")])
                # Only an explicit edit and re-enable may send an alternative.
                self.service.apply_profile(pinch="space")
                self.send("point", 0.3)
                self.send("pinch", 0.4)
                self.assertFalse(self.send("pinch", 0.5)["fired"])
                api.press.assert_not_called()
                self.service.set_control("keyboard", True)
                self.send("point", 0.6)
                self.send("pinch", 0.7)
                self.assertTrue(self.send("pinch", 0.8)["fired"])
                api.press.assert_called_once_with("space")
                api.hotkey.assert_not_called()

    @patch("waytoagi_gesture.service.open_tracker")
    @patch("waytoagi_gesture.service.open_camera")
    def test_first_hand_drives_preview_then_camera_disconnect(self, open_camera, open_tracker):
        camera = open_camera.return_value
        camera.read.side_effect = [(True, "frame"), (False, None)]
        tracker = open_tracker.return_value
        tracker.process.return_value.multi_hand_landmarks = [
            SimpleNamespace(landmark=hand("middle_tip")),
            SimpleNamespace(landmark=hand("middle_mid")),
        ]
        fake_cv = Mock()
        fake_cv.imencode.return_value = True, b"jpeg"
        self.service.draw_hand_skeleton = Mock()
        self.service.draw_overlay_info = Mock()
        self.service.on_status = Mock()
        self.service.on_frame = Mock()
        self.service.running = False
        with patch.dict(sys.modules, cv2=fake_cv):
            self.assertTrue(self.service.start()["success"])
            self.service.thread.join(timeout=2)
        self.assertFalse(self.service.thread.is_alive())
        self.assertFalse(self.service.running)
        camera.release.assert_called_once()
        tracker.close.assert_called_once()
        self.assertEqual(self.service.draw_hand_skeleton.call_count, 2)
        frame = self.service.on_frame.call_args.args[0]
        self.assertEqual(frame["gesture"]["click"], "left")
        self.assertEqual(frame["image"], "anBlZw==")
        self.assertFalse(frame["controls"]["mouse_enabled"])
        self.assertEqual(self.device.method_calls, [])
        self.assertIn("中断", self.service.on_status.call_args.args[0]["message"])

    @patch("waytoagi_gesture.service.open_tracker", side_effect=RuntimeError("no model"))
    @patch("waytoagi_gesture.service.open_camera")
    def test_model_failure_releases_camera(self, open_camera, open_tracker):
        self.service.running = False
        with self.assertLogs("waytoagi_gesture.service", level="ERROR"):
            self.assertFalse(self.service.start()["success"])
        self.assertFalse(self.service.running)
        open_camera.return_value.release.assert_called_once()

    def test_pending_fist_click_stays_on_the_original_target(self):
        self.service.set_control("mouse", True)
        self.send("point", 0)
        self.device.reset_mock()
        self.send("fist", 0.1)
        self.send("fist", 0.2)
        self.send("palm", 0.32)
        self.send("palm", 0.61)
        self.assertEqual(self.device.method_calls, [call.click()])

    def test_missing_landmarks_cancel_an_unconfirmed_action(self):
        self.service.set_control("keyboard", True)
        self.send("point", 0)
        self.send("pinch", 0.1)
        for invalid in ([], hand("pinch")):
            if invalid:
                invalid[8].x = float("nan")
            self.service.process_hand_gesture(SimpleNamespace(landmark=invalid))
            self.send("pinch", 0.25)
            self.send("pinch", 0.50)
            self.device.shortcut.assert_not_called()

    def test_permission_changes_never_replay_a_pending_gesture(self):
        self.send("fist", 0.1)
        self.send("fist", 0.2)
        self.service.set_control("mouse", True)
        self.send("fist", 0.7)
        self.send("fist", 1.0)
        self.device.click.assert_not_called()
        self.service.disarm()
        self.send("point", 2.0)
        self.assertTrue(self.service.running)
        self.assertEqual(self.device.method_calls, [])

    @patch("waytoagi_gesture.service._PyAutoGuiBackend", side_effect=RuntimeError("no display"))
    def test_fallback_to_preview_without_desktop(self, backend):
        with self.assertLogs("waytoagi_gesture.service", level="WARNING"):
            service = GestureControlService(self.config)
        self.assertFalse(service.keyboard_available)
        self.assertFalse(service.mouse_available)
        service.running = True
        info = service.process_hand_gesture(SimpleNamespace(landmark=hand("middle_tip")))
        self.assertEqual(info["click"], "left")
        self.assertFalse(info["fired"])
