"""Build the downloadable calibration page. Python standard library only."""

from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "waytoagi_gesture"
SOURCE = PACKAGE / "practice"
OUTPUT = PACKAGE / "static" / "gesture_config.html"


def render() -> str:
    page = (SOURCE / "index.html").read_text(encoding="utf-8")
    for key, filename in (("CSS", "styles.css"), ("MODEL", "model.js"), ("UI", "ui.js")):
        marker = "/* PRACTICE_" + key + " */"
        text = (SOURCE / filename).read_text(encoding="utf-8")
        if page.count(marker) != 1 or any(tag in text.lower() for tag in ("</script", "</style")):
            raise ValueError(f"Check {filename} and {marker}")
        page = page.replace(marker, "\n" + text)
    return page


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the committed page")
    args = parser.parse_args()
    page = render()
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf-8") != page:
            print("Rebuild the practice page with python scripts/build_practice.py")
            return 1
        print("OK: gesture_config.html matches its sources")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(page.encode("utf-8"))
    print(OUTPUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
