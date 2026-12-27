"""Build both formats in memory and verify public files and checksums."""

import hashlib
import io
import runpy
import tarfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
bundle = runpy.run_path(str(ROOT / "scripts/release_bundle.py"))


class Bundle(unittest.TestCase):
    def test_bundles_match_and_include_demo(self):
        base, built = bundle["build"]()
        self.assertEqual(built, bundle["build"]()[1])
        with zipfile.ZipFile(io.BytesIO(built[base + ".zip"])) as zf:
            self.assertIsNone(zf.testzip())
            with tarfile.open(fileobj=io.BytesIO(built[base + ".tar.gz"])) as tf:
                self.assertEqual(sorted(zf.namelist()), sorted(tf.getnames()))
                for name in zf.namelist():
                    self.assertNotIn("..", Path(name).parts)
                    self.assertTrue(name.startswith(base + "/"))
                    self.assertFalse(name.endswith((".db", ".env", ".sqlite", ".pyc")))
                    self.assertEqual(zf.read(name), tf.extractfile(name).read())
                self.assertEqual(
                    zf.read(base + "/src/waytoagi_gesture/static/gesture_config.html"),
                    built["gesture_config.html"],
                )
        lines = built[base + ".sha256"].decode().splitlines()
        self.assertEqual(len(lines), 3)
        for line in lines:
            digest, filename = line.split("  ")
            self.assertEqual(hashlib.sha256(built[filename]).hexdigest(), digest)

    def test_incomplete_source(self):
        with self.assertRaises(ValueError):
            bundle["build"](ROOT / "examples")
