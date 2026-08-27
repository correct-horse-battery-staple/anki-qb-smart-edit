"""Make `core` importable without importing the add-on package itself.

`src/__init__.py` is the Anki entry point and imports `aqt`, which does not exist
outside Anki. Tests therefore put `src/` on the path and import `core.*` directly,
which is the whole point of `core` having no Anki imports.
"""

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
