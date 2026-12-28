"""Deterministic MediaPipe-shaped points. No camera, OS input or network."""

import unittest
from types import SimpleNamespace

from waytoagi_gesture.gestures import (
    DEFAULT_PROFILE,
    GestureRecognizer,
    classify,
    normalize_profile,
    parse_shortcut,
)


def hand(pose, *, mirror=False):
    def point(x, y):
        return SimpleNamespace(x=1 - x if mirror else x, y=y)

    p = [point(0.50, 0.82) for _ in range(21)]
    p[1:5] = [point(0.38, 0.74), point(0.31, 0.67), point(0.27, 0.63), point(0.25, 0.62)]
    extended = {
        "point": (8,),
        "middle_tip": (8, 12),
        "middle_mid": (8, 12),
        "pinch": (8, 12, 16, 20),
        "peace": (8, 12),
        "three": (8, 12, 16),
        "palm": (8, 12, 16, 20),
        "pinky": (20,),
    }.get(pose, ())
    for i, x in zip((8, 12, 16, 20), (0.40, 0.48, 0.56, 0.64)):
        finger_x = x - 0.04 if i == 8 else x
        p[i - 3], p[i - 2] = point(x, 0.61), point(x, 0.46)
        if i in extended:
            p[i - 1], p[i] = point(finger_x, 0.35), point(finger_x, 0.26)
        else:
            p[i - 1], p[i] = point(x, 0.52), point(x, 0.59)
    if pose == "thumb_up":
        p[4] = point(0.26, 0.32)
    if pose == "thumb_down":
        p[4] = point(0.34, 0.95)
    for name, offset in (("middle_mid", 10), ("middle_tip", 12), ("pinch", 8)):
        if pose == name:
            p[4] = p[offset]
    return p


class Geometry(unittest.TestCase):
    def test_every_pose_and_its_horizontal_mirror(self):
        for pose in (
            "point",
            "fist",
            "thumb_up",
            "thumb_down",
            "peace",
            "pinch",
            "middle_tip",
            "middle_mid",
            "three",
            "palm",
            "pinky",
        ):
            for mirror in (False, True):
                with self.subTest(pose=pose, mirror=mirror):
                    expected = None if pose == "point" else pose
                    self.assertEqual(classify(hand(pose, mirror=mirror), DEFAULT_PROFILE), expected)

    def test_no_v_sign_for_parallel_fingers_or_incomplete_detection(self):
        points = hand("peace")
        points[8].x = points[5].x
        self.assertIsNone(classify(points, DEFAULT_PROFILE))
        self.assertIsNone(classify(points[:17], DEFAULT_PROFILE))

    def test_original_middle_contacts_have_precedence_over_index_pinch(self):
        points = hand("pinch")
        points[10] = points[12] = points[4]
        self.assertEqual(classify(points, DEFAULT_PROFILE), "middle_tip")
        points[12] = hand("palm")[20]
        self.assertEqual(classify(points, DEFAULT_PROFILE), "middle_mid")

    def test_thresholds_are_independent(self):
        for pose, field in (
            ("middle_tip", "left_threshold"),
            ("middle_mid", "right_threshold"),
            ("pinch", "pinch_threshold"),
        ):
            points = hand(pose)
            points[4] = SimpleNamespace(x=points[4].x - 0.06, y=points[4].y)
            self.assertNotEqual(classify(points, DEFAULT_PROFILE), pose)
            self.assertEqual(classify(points, {**DEFAULT_PROFILE, field: 0.07}), pose)


class Profiles(unittest.TestCase):
    def test_normalization_preserves_defaults(self):
        profile = normalize_profile({"pinch": " Ctrl + SHIFT + S ", "three": "volumeup"})
        self.assertEqual(profile["pinch"], "ctrl+shift+s")
        self.assertEqual(profile["fist"], "left_click")
        self.assertEqual(DEFAULT_PROFILE["pinch"], "ctrl+c")
        self.assertEqual(parse_shortcut("command+C"), ("command", "c"))
        for action in (
            "playpause",
            "nexttrack",
            "prevtrack",
            "volumedown",
            "printscreen",
            "win+tab",
            "ctrl+alt+left",
            "space",
            "scroll_down",
            "none",
        ):
            self.assertEqual(normalize_profile({"pinch": action})["pinch"], action)

    def test_rejects_invalid_keys_chords_and_ranges(self):
        for value in (
            "ctrl++c",
            "alt+alt+c",
            "cmd+n",
            "ctrl",
            "ctrl+c+v",
            "text to type",
            "ctrl+alt+shift+win+a",
            "ctrl+<value>",
            "",
            7,
            True,
            [],
            None,
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_profile({"fist": value})
        for values in (
            {"unknown": True},
            {"cooldown": -0.1},
            {"cooldown": float("nan")},
            {"cooldown": True},
            {"scroll_amount": 1.5},
            {"scroll_amount": 0},
            {"double_click_window": 0},
            {"left_threshold": 0.2},
            {"pinch_threshold": "0.1"},
            {"right_threshold": float("inf")},
            [],
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                normalize_profile(values)


class Sequences(unittest.TestCase):
    def setUp(self):
        self.r = GestureRecognizer()

    def test_one_held_fist_produces_one_single_click(self):
        self.assertIsNone(self.r.update("fist", 0))
        self.assertIsNone(self.r.update("fist", 0.1))
        self.assertIsNone(self.r.update("fist", 0.49))
        self.assertEqual(self.r.update("fist", 0.5), ("fist", "left_click"))
        self.assertIsNone(self.r.update("fist", 1.1))

    def test_double_fist_replaces_pending_click(self):
        sequence = [
            ("fist", 0),
            ("fist", 0.1),
            (None, 0.2),
            (None, 0.26),
            ("fist", 0.3),
            ("fist", 0.4),
            ("fist", 0.5),
            (None, 0.6),
            (None, 1.5),
        ]
        actual = [self.r.update(p, t) for p, t in sequence]
        self.assertEqual([event for event in actual if event], [("double_fist", "double_click")])

    def test_release_before_single_fist_deadline(self):
        self.r.update("fist", 0)
        self.r.update("fist", 0.1)
        self.assertIsNone(self.r.update(None, 0.2))
        self.assertEqual(self.r.update(None, 0.51), ("fist", "left_click"))

    def test_cancel_pending_action_on_tracking_loss(self):
        self.r.update("fist", 0)
        self.r.update("fist", 0.1)
        self.r.reset(require_release=True)
        self.assertIsNone(self.r.update("fist", 0.7))
        self.assertIsNone(self.r.update("fist", 1.1))
        self.assertIsNone(self.r.update(None, 1.3))

    def test_short_or_held_pinch_never_repeats(self):
        sequence = [
            ("pinch", 0),
            (None, 0.02),
            ("pinch", 0.1),
            ("pinch", 0.2),
            ("pinch", 0.7),
            ("pinch", 1.1),
            ("palm", 1.2),
            ("palm", 1.26),
            ("pinch", 1.3),
            ("pinch", 1.4),
        ]
        events = [self.r.update(p, t) for p, t in sequence]
        self.assertEqual([r for r in events if r], [("pinch", "ctrl+c")] * 2)

    def test_competing_middle_contacts_obey_cooldown(self):
        self.assertEqual(self.r.update("middle_tip", 0), ("middle_tip", "left_click"))
        self.r.update(None, 0.1)
        self.assertIsNone(self.r.update("middle_mid", 0.2))
        self.r.update(None, 0.25)
        self.assertEqual(self.r.update("middle_mid", 0.31), ("middle_mid", "right_click"))

    def test_moving_from_middle_tip_to_joint_without_a_gap(self):
        self.assertEqual(self.r.update("middle_tip", 0), ("middle_tip", "left_click"))
        self.assertIsNone(self.r.update("middle_mid", 0.1))
        self.assertEqual(self.r.update("middle_mid", 0.31), ("middle_mid", "right_click"))
        self.assertIsNone(self.r.update("middle_mid", 0.9))

    def test_one_flaky_frame_does_not_release_a_pinch_or_fist(self):
        for pose, action in (("pinch", "ctrl+c"), ("fist", "left_click")):
            for fps in (15, 30):
                # Frame 3 falls within the double-click window at either rate.
                # Also simulate a stalled camera immediately after a missed frame.
                scenarios = [((9, 19, 29), 0), ((3,), 0), ((3, 9), 0.45)]
                if fps == 30:
                    scenarios.append(((9, 10), 0))  # Only 33 ms of neutral evidence.
                for gaps, stall in scenarios:
                    with self.subTest(pose=pose, fps=fps, gaps=gaps, stall=stall):
                        recognizer = GestureRecognizer()
                        events = []
                        elapsed = 0
                        for i in range(60):
                            sample = None if i in gaps else pose
                            if event := recognizer.update(sample, i / fps + elapsed):
                                events.append(event)
                            if i in gaps:
                                elapsed += stall
                        self.assertEqual(events, [(pose, action)])

    def test_one_neutral_frame_is_not_a_second_fist_even_at_ten_fps(self):
        poses = ["fist", "fist", None, "fist", "fist", "fist", None]
        actual = [self.r.update(pose, i / 10) for i, pose in enumerate(poses)]
        self.assertEqual([event for event in actual if event], [("fist", "left_click")])

    def test_explicit_release_rearms_pinch_and_distinguishes_two_fist_sequences(self):
        for fps in (15, 30):
            neutral = [None] * (2 if fps == 15 else 3)
            for pose, hold, expected in (
                ("pinch", fps, [("pinch", "ctrl+c")] * 2),
                ("fist", fps, [("fist", "left_click")] * 2),
                ("fist", 3, [("double_fist", "double_click")]),
            ):
                with self.subTest(pose=pose, fps=fps, hold=hold):
                    recognizer = GestureRecognizer()
                    poses = [pose] * hold + neutral + [pose] * fps
                    actual = [recognizer.update(p, i / fps) for i, p in enumerate(poses)]
                    self.assertEqual([event for event in actual if event], expected)

    def test_immediate_middle_clicks_can_be_repeated_after_one_neutral_frame(self):
        for fps in (15, 30):
            for pose, action in (("middle_tip", "left_click"), ("middle_mid", "right_click")):
                with self.subTest(pose=pose, fps=fps):
                    recognizer = GestureRecognizer()
                    self.assertEqual(recognizer.update(pose, 0), (pose, action))
                    self.assertIsNone(recognizer.update(pose, 1.0))
                    self.assertIsNone(recognizer.update(None, 1 + 1 / fps))
                    self.assertEqual(recognizer.update(pose, 1 + 2 / fps), (pose, action))

    def test_disabling_the_double_mapping_removes_the_wait(self):
        recognizer = GestureRecognizer({"double_fist": "none"})
        self.assertIsNone(recognizer.update("fist", 0))
        self.assertEqual(recognizer.update("fist", 0.07), ("fist", "left_click"))
        self.assertFalse(recognizer.pending_fist)

    def test_custom_double_action_works_with_disabled_single(self):
        r = GestureRecognizer({"fist": "none", "double_fist": "space"})
        for i, pose in enumerate(["fist", "fist", "point", "point", "fist", "fist"]):
            result = r.update(None if pose == "point" else pose, i / 10)
        self.assertEqual(result, ("double_fist", "space"))
