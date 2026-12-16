"""Flood step: buildings mode with every dam a triage clear. No QGIS, no network.

With a buildings mode and a structure layer, and every dam skipped as a triage
clear, no dam is left to test. The structures gate used to fail the whole run
as an "extent mismatch". It now passes, because there is no study extent.
"""
import os
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

from test_steps import _osgeo, _write_vectors  # noqa: E402
from test_steps_rest import DAM_X, DAM_Y, _flood_inputs  # noqa: E402


def _structures(path):
    _write_vectors(path, 5070, "polygon", [("OCC_CLS", "string")], [(
        "POLYGON (({0} {1}, {2} {1}, {2} {3}, {0} {3}, {0} {1}))".format(DAM_X + 300, DAM_Y - 400, DAM_X + 320, DAM_Y - 380),
        {"OCC_CLS": "RES1"},
    )])


def _clear(work):
    _write_vectors(str(work / "6_triage.gpkg"), 5070, "point", [
        ("dam_id", "string"), ("tri_result", "string"), ("tri_audit", "string"),
    ], [("POINT ({} {})".format(DAM_X, DAM_Y), {"dam_id": "DWR-9", "tri_result": "clear", "tri_audit": "no"})])


def test_gate_passes_when_every_dam_is_skipped(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import flood, io
    p = str(tmp_path / "structures.gpkg")
    _structures(p)
    bld = io.read_layer(p)
    cases = [{"dam_id": "DWR-9", "skip": "triage"}]
    assert flood._structures_gate(bld, cases, 1500.0)["status"] == "ok"
    # a simulated dam whose extent misses the structures is still a mismatch
    cases = [{"dam_id": "DWR-9", "skip": None, "breach_xy": (DAM_X + 50000, DAM_Y)}]
    assert flood._structures_gate(bld, cases, 1500.0)["status"] == "fail"


def test_flood_buildings_mode_with_every_dam_a_triage_clear(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import flood, io
    work = tmp_path / "work"
    (work / "2_terrain").mkdir(parents=True)
    _flood_inputs(tmp_path, work)
    _clear(work)
    st = str(tmp_path / "structures.gpkg")
    _structures(st)
    out = flood.run({"buildings": "raise", "structures": st, "larger_clips": "cache"}, str(work), 1.0)
    assert out["counts"] == {"triage": 1}, out
