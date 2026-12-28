"""Package src/ into dist/<package>.ankiaddon.

The zip holds the add-on files at its root, not inside a wrapping folder, and
names entries with forward slashes so it extracts correctly on every platform.

    python tools/build.py
"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"

# Byte caches, and the two things Anki writes into an installed add-on's folder
# (the user's config and their data). None of them belong in a release.
EXCLUDED_PARTS = {"__pycache__", "meta.json", "user_files"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}


def release_files() -> list[Path]:
    return sorted(
        path
        for path in SRC.rglob("*")
        if path.is_file()
        and not EXCLUDED_PARTS.intersection(path.relative_to(SRC).parts)
        and path.suffix not in EXCLUDED_SUFFIXES
    )


def build() -> Path:
    manifest = json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))
    output = ROOT / "dist" / f"{manifest['package']}.ankiaddon"
    output.parent.mkdir(exist_ok=True)

    files = release_files()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(SRC).as_posix())

    print(f"Built {output.relative_to(ROOT)} ({len(files)} files, v{manifest['human_version']})")
    return output


if __name__ == "__main__":
    build()
    sys.exit(0)
