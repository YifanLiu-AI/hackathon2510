#!/usr/bin/env python3
"""Package only public sources, the built practice page and example settings."""

from __future__ import annotations

import gzip
import hashlib
import io
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Keep exports explicit. An operator may have set SETTINGS_DB_PATH to any location.
FILES = (
    ".github/workflows/ci.yml", "docs/badges/portable.svg", "docs/badges/python.svg",
    "docs/badges/license.svg",
    "LICENSE", "README.md", "Dockerfile", "Makefile", "docker-compose.yml", "app.py",
    "pyproject.toml", "uv.lock", "examples/steady.json", "docs/PRD.md", "docs/REPRODUCE.md",
    "docs/demos/practice.svg", "scripts/build_practice.py", "scripts/preview.cjs",
    "scripts/release_bundle.py", "scripts/test.py",
    "tests/test_config.py", "tests/test_settings_store.py", "tests/test_doctor.py",
    "tests/test_practice.py", "tests/test_bundle.py", "tests/test_web_settings.py",
    "tests/practice.test.cjs", "tests/test_gestures.py", "tests/test_service.py",
    "tests/test_controller.py", "tests/controller.test.cjs", "docs/demos/controls.svg",
) + tuple(
    "src/waytoagi_gesture/" + item
    for item in (
        "__init__.py", "__main__.py", "config.py", "doctor.py", "service.py", "settings_store.py",
        "cli.py", "web.py", "mapping.py", "practice/index.html", "practice/model.js",
        "practice/styles.css", "practice/ui.js", "static/index.html", "static/app.js",
        "gestures.py", "static/controller.js", "static/controller.css",
        "static/vendor/socket.io.min.js", "static/vendor/LICENSE",
        "static/settings_writer.js", "static/gesture_config.html",
    )
)


def build(root: Path = ROOT) -> tuple[str, dict[str, bytes]]:
    entries = {}
    for name in sorted(FILES):
        path = root / name
        if not path.is_file() or path.resolve() != path.absolute():
            raise ValueError(f"Missing or invalid source file: {name}")
        entries[name] = path.read_bytes()
    # The bundle script also runs on Python 3.10 where tomllib is unavailable.
    lines = entries["pyproject.toml"].decode("utf-8").splitlines()
    project = {}
    inside = False
    for line in lines:
        if line.startswith("["):
            inside = line == "[project]"
        if inside and line.startswith(("name =", "version =")):
            key, value = line.split("=", 1)
            project[key.strip()] = value.strip().strip('"')
    base = f"{project['name']}-{project['version']}"
    if any(not (char.isalnum() or char in ".-_") for char in base):
        raise ValueError("Invalid project name or version")

    zip_data, tar_data = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(zip_data, "w") as archive:
        for path, data in entries.items():
            info = zipfile.ZipInfo(f"{base}/{path}")
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
    with gzip.GzipFile(fileobj=tar_data, mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            for path, data in entries.items():
                info = tarfile.TarInfo(f"{base}/{path}")
                info.size = len(data)
                info.mode = 0o644
                archive.addfile(info, io.BytesIO(data))

    outputs = {
        f"{base}.tar.gz": tar_data.getvalue(),
        f"{base}.zip": zip_data.getvalue(),
        "gesture_config.html": entries["src/waytoagi_gesture/static/gesture_config.html"],
    }
    checks = "".join(f"{hashlib.sha256(data).hexdigest()}  {key}\n" for key, data in outputs.items())
    outputs[f"{base}.sha256"] = checks.encode("utf-8")
    return base, outputs


def main() -> None:
    _, outputs = build()
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    for name, payload in outputs.items():
        output = dist / name
        if output.resolve() != output.absolute():
            raise ValueError(f"Expected a local output file: {output}")
        output.write_bytes(payload)
        print(f"Created {output}")


if __name__ == "__main__":
    main()
