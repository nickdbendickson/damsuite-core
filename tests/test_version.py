"""The package version is one string, in two places that must agree."""
import json
import os
import re

import damsuite_core

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _pyproject_version():
    with open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8") as fh:
        text = fh.read()
    project = text.split("[project]", 1)[1].split("\n[", 1)[0]
    found = re.search(r'^version\s*=\s*"([^"]+)"', project, re.M)
    assert found, "no version in [project]"
    return found.group(1)


def test_package_version_matches_pyproject():
    assert damsuite_core.__version__ == _pyproject_version()


def test_version_is_semver():
    assert re.fullmatch(r"\d+\.\d+\.\d+", damsuite_core.__version__)


def test_the_chain_records_the_core_version(tmp_path):
    from damsuite_core.screening import STEPS, run_chain
    from damsuite_core.screening.chain import MANIFEST, VERSION_KEY

    steps = {name: (lambda dam, work, reach: {"ok": True}) for name in STEPS}
    results = run_chain({"dem": None}, str(tmp_path), 1.0, steps)
    assert all(r["core_version"] == damsuite_core.__version__ for r in results.values())
    with open(os.path.join(str(tmp_path), MANIFEST), encoding="utf-8") as fh:
        manifest = json.load(fh)
    assert manifest[VERSION_KEY] == damsuite_core.__version__
    # A second run with the same core skips every step.
    again = run_chain({"dem": None}, str(tmp_path), 1.0, steps)
    assert all(r == {"skipped": True} for r in again.values())
