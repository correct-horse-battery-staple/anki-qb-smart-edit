"""Symlink src/ into Anki's add-ons folder for live development.

Run with Anki closed, then restart Anki after every code change (add-ons are
imported once, at startup). On Windows, creating a symlink needs Developer Mode
or an elevated shell.

    python tools/link.py               # default Anki profile location
    python tools/link.py <addons21>    # a custom base folder
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def default_addons_dir() -> Path:
    if sys.platform == "win32":
        return Path(os.environ["APPDATA"]) / "Anki2" / "addons21"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Anki2" / "addons21"
    data_home = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(data_home) / "Anki2" / "addons21"


def main(argv: list[str]) -> int:
    addons_dir = Path(argv[1]) if len(argv) > 1 else default_addons_dir()
    if not addons_dir.is_dir():
        print(f"Anki add-ons folder not found at {addons_dir}. Is Anki installed?")
        return 1

    package = json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))["package"]
    target = addons_dir / package

    if target.is_symlink() or (sys.platform == "win32" and target.is_junction()):
        target.unlink()
    elif target.exists():
        print(f"{target} already exists and is not a link. Remove it manually first.")
        return 1

    target.symlink_to(SRC, target_is_directory=True)
    print(f"Linked {target} -> {SRC}")
    print("Restart Anki to load the add-on.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
