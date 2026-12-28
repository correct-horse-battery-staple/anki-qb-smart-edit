"""Checks on the files Anki reads, and on the modules pytest cannot import.

`src/__init__.py`, `anki_io.py` and `ui/*` import aqt, so they cannot be
imported here. Compiling them at least catches a syntax error before Anki does,
which matters because an add-on that fails to import is silently disabled.
"""

import ast
import json
import py_compile
from pathlib import Path

from core.config import DEFAULTS

SRC = Path(__file__).resolve().parent.parent / "src"


def test_config_json_matches_the_defaults_in_code():
    on_disk = json.loads((SRC / "config.json").read_text(encoding="utf-8"))

    assert on_disk == DEFAULTS


def test_every_configurable_key_is_documented():
    documented = (SRC / "config.md").read_text(encoding="utf-8")

    for key in DEFAULTS:
        assert key in documented, key


def test_the_manifest_is_valid():
    manifest = json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))

    assert manifest["package"].isidentifier()
    assert manifest["name"]
    # YYMMPP. The add-on uses APIs that only exist in Anki 26, so the floor must
    # not drift back below it.
    assert manifest["min_point_version"] >= 260100


def test_every_web_asset_referenced_by_the_code_exists():
    """Guards the `/_addons/<package>/web/...` paths, which nothing else checks.

    A typo there fails silently in Anki: the media server returns 404 and the
    badge just never appears.
    """
    referenced = set()
    for path in sorted(SRC.rglob("*.py")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if "/web/" in line and "_addons" in line:
                referenced.add(line.split("/web/")[1].split('"')[0])

    assert referenced, "expected at least one web asset reference"
    for asset in referenced:
        assert (SRC / "web" / asset).exists(), asset


def test_every_module_compiles():
    for path in sorted(SRC.rglob("*.py")):
        py_compile.compile(str(path), doraise=True)


def test_core_imports_nothing_from_anki():
    """The rule the whole design rests on, checked rather than trusted."""
    for path in sorted((SRC / "core").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                assert not name.split(".")[0] in {"anki", "aqt"}, f"{path}: {name}"


def test_the_release_zip_holds_only_add_on_files_at_its_root(tmp_path, monkeypatch):
    import importlib.util
    import zipfile

    spec = importlib.util.spec_from_file_location("build", SRC.parent / "tools" / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    monkeypatch.setattr(build, "ROOT", tmp_path)

    names = zipfile.ZipFile(build.build()).namelist()

    assert "__init__.py" in names and "manifest.json" in names
    assert "core/cloze.py" in names  # forward slashes, no wrapping folder
    for name in names:
        assert "\\" not in name, name
        assert "__pycache__" not in name and not name.endswith(".pyc"), name
        assert name.split("/")[0] not in {"meta.json", "user_files"}, name
