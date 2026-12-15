"""The science files are the plugin's files, unedited (SOURCE.json pins them)."""

import hashlib
import json
import os

import damsuite_core.screening.science as sci

DEST = os.path.dirname(sci.__file__)


def _source():
    with open(os.path.join(DEST, "SOURCE.json"), encoding="utf-8") as fh:
        return json.load(fh)


def test_every_file_matches_its_pinned_hash():
    src = _source()
    assert len(src["commit"]) == 40
    for name, digest in src["files"].items():
        with open(os.path.join(DEST, name), "rb") as fh:
            assert hashlib.sha256(fh.read()).hexdigest() == digest, name
    for name, digest in (src.get("data") or {}).items():
        with open(os.path.join(DEST, name), "rb") as fh:
            assert hashlib.sha256(fh.read()).hexdigest() == digest, name


def test_no_unpinned_module():
    pinned = {name for name in _source()["files"] if name.endswith(".py")}
    here = {f for f in os.listdir(DEST) if f.endswith(".py") and f != "__init__.py"}
    assert here == pinned


def test_no_qgis_import():
    for name in _source()["files"]:
        with open(os.path.join(DEST, name), encoding="utf-8") as fh:
            text = fh.read()
        assert "import qgis" not in text and "from qgis" not in text, name


def test_paths_name_files_that_live_outside_screening_core():
    """SOURCE.json path is the Screening core. A file from elsewhere names its own path."""
    src = _source()
    paths = src["paths"]
    assert src["path"] == "DamSafety_Screening/core"
    for name, rel in paths.items():
        assert name in src["files"], name
        assert rel.endswith("/" + name), rel
        assert not rel.startswith("DamSafety_Screening/core/"), rel
    for name in src["files"]:
        if name not in paths:
            assert name.endswith(".py") or name.endswith(".geojson")
