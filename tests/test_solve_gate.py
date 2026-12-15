"""Preflight checks and 3DEP tile splits.

Ported from DamSafety_Screening/tests/test_solve_gate.py. The culvert and
structure cases in that file belong to the Runner and are not here. No
network and no QGIS. Expected numbers are the plugin's.
"""
import os

from damsuite_core.screening.science import solve_gate as sg
from damsuite_core.screening.science import terrain


def test_ten_mile_tile_splits():
    # 10 mile buffer is a 20 mile box. At 10 m that is about 3,219 pixels.
    side = 20 * 1609.344
    tiles = list(terrain.tile_extents(0, 0, side, side, 10))
    assert len(tiles) > 1, len(tiles)
    for ext in tiles:
        w = (ext[2] - ext[0]) / 10
        h = (ext[3] - ext[1]) / 10
        assert w <= sg.TILE_PX + 1e-6
        assert h <= sg.TILE_PX + 1e-6


def test_one_crs_and_hydrograph():
    assert sg.one_crs(["EPSG:26914", "EPSG:26914"])["status"] == "ok"
    assert sg.one_crs(["EPSG:26914", "EPSG:5070"])["status"] == "fail"
    bad = sg.hydro_stats([0, 100], [0, 0])
    assert bad["status"] == "fail"
    line = sg.hydro_stats([0, 3600], [0, 10])
    assert line["status"] == "warn" and "straight line" in line["detail"]
    curve = sg.hydro_stats([0, 1800, 3600], [0, 20, 1])
    assert curve["status"] == "ok" and "cfs" in curve["detail"]


def test_structures_extent_is_not_called_a_crs_problem():
    hit = sg.structures_in_extent([(0, 0), (10, 10)], (100, 100, 200, 200))
    assert hit["status"] == "fail"
    assert "extent mismatch" in hit["detail"]
    assert "missing CRS" in hit["detail"]


def test_storage_check_keeps_the_dem_curve():
    note = sg.storage_check(1000 * sg.ACFT, 100 * sg.ACFT)
    assert "differs" in note and "not a line" in note
    agree = sg.storage_check(100 * sg.ACFT, 110 * sg.ACFT)
    assert "agrees" in agree


def test_lisflood_skip_and_quarters(tmp_path):
    os.environ["ND_DAM_PRE_RUN_SMOKE"] = "0"
    try:
        hit = sg.lisflood_smoke("/no/such/lisflood")
        assert hit["status"] == "ok" and "skipped" in hit["detail"]
    finally:
        os.environ.pop("ND_DAM_PRE_RUN_SMOKE", None)
    qs = terrain._quarters((0, 0, 1000, 800))
    assert len(qs) == 4 and qs[0] == (0, 0, 500, 400)


def test_3dep_retries_are_the_plugin_waits():
    """PLAN: 3DEP downloads retry. The waits are the plugin's, not a new schedule."""
    assert terrain.RETRY_WAITS == (5, 15, 45, 90)
    assert terrain.QUARTER_WAITS == (5, 15, 45)
