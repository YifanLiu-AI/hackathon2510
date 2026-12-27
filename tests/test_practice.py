"""Pure geometry, profile storage, CLI and JavaScript parity. No camera imports."""

from __future__ import annotations

import io
import json
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from waytoagi_gesture.cli import run
from waytoagi_gesture.mapping import follow, target
from waytoagi_gesture.settings_store import DEFAULT_SETTINGS, SettingsStore, normalize

ROOT = Path(__file__).resolve().parents[1]


class Mapping(unittest.TestCase):
    def test_rest_zone(self):
        self.assertIsNone(target(0.5, 0.5, 1280, 720, 2, 1.5))
        self.assertIsNone(target(0.525, 0.51, 1280, 720, 2, 1.5))
        self.assertIsNotNone(target(0.56, 0.5, 1280, 720, 2, 1.5))

    def test_edge_and_center(self):
        self.assertEqual(target(0.88, 0.5, 1280, 720, 2, 1.5), (1184, 360))
        self.assertEqual(target(0.88, 0.5, 1280, 720, 2, 3), (1243, 360))
        self.assertEqual(target(0.0, 1.0, 1280, 720, 2, 1.5), (0, 720))
        self.assertGreater(
            target(0.72, 0.5, 1280, 720, 1, 1.5)[0],
            target(0.72, 0.5, 1280, 720, 3, 1.5)[0],
        )

    def test_first_sample_and_truncation(self):
        self.assertEqual(follow(None, (30, 50), 0.3), (30, 50))
        self.assertEqual(follow((30, 50), (33, 47), 0.3), (30, 49))

    @unittest.skipUnless(shutil.which("node"), "requires Node.js for cross-language replay")
    def test_browser_and_python_replay_the_same_frames(self):
        script = """
        const m = require('./src/waytoagi_gesture/practice/model.js');
        const cases = [];
        for (const smoothing of [0.1, 0.3, 0.7]) {
          for (const route of ['loops', 'stop', 'edges']) {
            const profile = {...m.defaults, smoothing};
            const points = m.samples(route);
            cases.push([profile, points, m.replay(points, profile).map(f => f.cursor)]);
          }
        }
        process.stdout.write(JSON.stringify({defaults: m.defaults, cases}));
        """
        data = subprocess.check_output(["node", "-e", script], cwd=ROOT, text=True)
        parsed = json.loads(data)
        self.assertEqual(parsed["defaults"], DEFAULT_SETTINGS)
        checked = 0
        for profile, points, expected in parsed["cases"]:
            x, y = None, None
            self.assertEqual(len(points), len(expected))
            for point, cursor in zip(points, expected):
                goal = target(*point, 1280, 720, profile["power_factor"], profile["edge_boost"])
                if goal:
                    before = None if x is None else (x, y)
                    x, y = follow(before, goal, profile["smoothing"])
                self.assertEqual(None if x is None else [x, y], cursor)
                checked += 1
        self.assertEqual(checked, 1491)


class Settings(unittest.TestCase):
    def setUp(self):
        # Files exist only within the test runner's own temporary area.
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.db = self.root / "example.db"

    def command(self, *args):
        output = io.StringIO()
        with redirect_stdout(output):
            code = run(["profile", *(str(a) for a in args)])
        return code, output.getvalue()

    def test_read_without_database(self):
        code, output = self.command(ROOT / "examples/steady.json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output), {**DEFAULT_SETTINGS, "smoothing": 0.1})
        self.assertFalse(self.db.exists())

    def test_file_to_sqlite(self):
        code, _ = self.command(ROOT / "examples/steady.json", "--save", self.db)
        self.assertEqual(code, 0)
        self.assertEqual(SettingsStore(str(self.db)).load()["smoothing"], 0.1)

    def test_no_partial_write_on_invalid_profile(self):
        store = SettingsStore(str(self.db))
        store.save(smoothing=0.6)
        path = self.root / "profile.json"
        for text in [
            "[]", "null", "{", '{"smoothing": 0.1}', "a" * 4097,
            json.dumps({**DEFAULT_SETTINGS, "smoothing": True}),
            json.dumps({**DEFAULT_SETTINGS, "smoothing": 1}),
            json.dumps({**DEFAULT_SETTINGS, "smoothing": "0.4"}),
            json.dumps({**DEFAULT_SETTINGS, "power_factor": float("nan")}),
            json.dumps({**DEFAULT_SETTINGS, "edge_boost": float("inf")}),
            json.dumps({**DEFAULT_SETTINGS, "other": 42}),
        ]:
            with self.subTest(payload=text[:70]):
                path.write_text(text, encoding="utf-8")
                self.assertEqual(self.command(path, "--save", self.db)[0], 1)
                self.assertEqual(store.load()["smoothing"], 0.6)

    def test_round_trip_clamped_legacy_values(self):
        store = SettingsStore(str(self.db))
        store.save(smoothing="1.2", power_factor=0)
        expected = {**DEFAULT_SETTINGS, "smoothing": 0.9, "power_factor": 1.0}
        self.assertEqual(store.load(), expected)
        with sqlite3.connect(self.db) as connection:
            persisted = dict(connection.execute("SELECT key, value FROM app_settings"))
        connection.close()
        self.assertEqual(persisted, expected)

    def test_bad_batch_does_not_change_saved_values(self):
        store = SettingsStore(str(self.db))
        with self.assertRaises(ValueError):
            store.save(smoothing=0.6, edge_boost=float("inf"))
        self.assertEqual(store.load(), DEFAULT_SETTINGS)
        for value in [None, [], False, {"unknown": 2}, {"smoothing": 10**500}]:
            with self.assertRaises(ValueError):
                normalize(value)

    def test_missing_input_creates_no_database(self):
        code, _ = self.command(self.root / "missing.json", "--save", self.db)
        self.assertEqual(code, 1)
        self.assertFalse(self.db.exists())
