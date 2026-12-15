"""The classify step (ND 5.2 / 5.3) on small synthetic flood rasters. No QGIS.

Depth and velocity grids are written as the flood step writes them; the
classes come from science/hazard.py and the ACER TM 11 charts.
"""
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

from damsuite_core.screening import ChainError  # noqa: E402
from test_steps import _one, _osgeo, _write_vectors  # noqa: E402

GT = (0.0, 10.0, 0.0, 1000.0, 0.0, -10.0)   # 100 x 100 cells of 10 m, EPSG:5070


def _rasters(work, depth_m, vel_ms):
    """A flooded square (cells 40-59) of the given depth and velocity; dry elsewhere."""
    import numpy as np
    from damsuite_core.screening.steps import gis
    d = np.zeros((100, 100))
    v = np.zeros((100, 100))
    d[40:60, 40:60] = depth_m
    v[40:60, 40:60] = vel_ms
    out = {}
    for key, arr in (("depth", d), ("vel", v), ("dv", d * v)):
        out[key] = str(work / "7_simulations" / "D1_td_{}.tif".format(key))
        Path(out[key]).parent.mkdir(parents=True, exist_ok=True)
        gis.write_tif(out[key], arr, GT)
    return out


def _sim(work, rows):
    fields = [("dam_id", "string"), ("sim_status", "string"), ("depth_tif", "string"), ("vel_tif", "string"),
              ("dv_tif", "string"), ("edge_flag", "string"), ("haz_existing", "string"),
              ("tri_reason", "string"), ("sim_notes", "string")]
    _write_vectors(str(work / "7_simulations.gpkg"), 5070, "point", fields,
                   [("POINT ({} {})".format(x, y), attrs) for x, y, attrs in rows])


def _structures(path, points):
    _write_vectors(path, 5070, "point", [("OCC_CLS", "string"), ("PRIM_OCC", "string")],
                   [("POINT ({} {})".format(x, y), {"OCC_CLS": occ, "PRIM_OCC": prim}) for x, y, occ, prim in points])


def _case(tmp_path, depth_m, vel_ms, houses, status="ok", edge="no"):
    work = tmp_path / "work"
    work.mkdir()
    r = _rasters(work, depth_m, vel_ms)
    _sim(work, [(500.0, 900.0, {"dam_id": "D1", "sim_status": status, "depth_tif": r["depth"],
                                "vel_tif": r["vel"], "dv_tif": r["dv"], "edge_flag": edge,
                                "haz_existing": "Low", "tri_reason": "nothing inside the envelope"})])
    _structures(str(tmp_path / "structures.gpkg"), houses)
    return work, {"structures": str(tmp_path / "structures.gpkg")}


def test_a_house_in_deep_fast_water_is_high(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import classify, io
    work, record = _case(tmp_path, 3.0, 3.0, [(505.0, 505.0, "Residential", "Single Family"),
                                              (105.0, 105.0, "Residential", "Single Family")])
    out = classify.run(record, str(work), 8.0)
    row = _one(io.read_layer(out["out"]), "D1")
    assert row["hz_class"] == "High", row["hz_reason"]
    assert row["n_bldg_wet"] == 1 and row["n_bldg_lethal"] == 1
    assert row["hz_criterion"] == "acer_tm11" and row["hz_chart"].startswith("digitized")
    assert row["hz_vs_existing"] and row["hz_conf"] == "medium"
    imp = io.read_layer(out["impacted"])
    assert [(f["dam_id"], f["kind"], f["lethal"]) for f in imp.features] == [("D1", "structure", "YES")]
    assert out["classes"] == {"High": 1}


def test_shallow_slow_water_at_a_house_is_not_high_and_an_edge_flood_needs_review(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import classify, io
    work, record = _case(tmp_path, 0.3, 0.2, [(505.0, 505.0, "Residential", "Single Family")], edge="YES")
    row = _one(io.read_layer(classify.run(record, str(work), 8.0)["out"]), "D1")
    assert row["hz_class"] in ("Low", "Medium")
    assert row["n_bldg_wet"] == 1 and row["n_bldg_lethal"] == 0
    assert row["hz_conf"] == "review" and "terrain edge" in row["hz_notes"]


def test_an_uninhabited_building_is_not_counted(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import classify, io
    work, record = _case(tmp_path, 3.0, 3.0, [(505.0, 505.0, "Agriculture", "Barn")])
    row = _one(io.read_layer(classify.run(record, str(work), 8.0)["out"]), "D1")
    assert row["n_bldg_lethal"] == 0 and row["hz_class"] != "High"


def test_a_triage_clear_is_low_and_a_failed_run_is_nodata(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import classify, io
    work, record = _case(tmp_path, 3.0, 3.0, [(505.0, 505.0, "Residential", "Single Family")], status="triage")
    row = _one(io.read_layer(classify.run(record, str(work), 8.0)["out"]), "D1")
    assert (row["hz_class"], row["hz_conf"]) == ("Low", "triage")
    assert row["hz_reason"] == "triage: nothing inside the envelope"
    _sim(work, [(500.0, 900.0, {"dam_id": "D1", "sim_status": "FAILED", "sim_notes": "solver stopped"})])
    row = _one(io.read_layer(classify.run(record, str(work), 8.0)["out"]), "D1")
    assert (row["hz_class"], row["hz_conf"]) == ("NoData", "none")
    assert "solver stopped" in row["hz_notes"]


def test_an_overtopped_road_without_aadt_is_a_data_gap(tmp_path):
    _osgeo()
    from damsuite_core.screening.science import nd_hazard as nh
    from damsuite_core.screening.steps import classify, io
    work, record = _case(tmp_path, 1.0, 1.0, [(105.0, 105.0, "Residential", "Single Family")])
    roads = str(tmp_path / "roads.gpkg")
    _write_vectors(roads, 5070, "line", [("name", "string")],
                   [("LINESTRING (300 500, 700 500)", {"name": "COUNTY ROAD 5"})])
    out = classify.run(dict(record, roads=roads, aadt_join=False), str(work), 8.0)
    row = _one(io.read_layer(out["out"]), "D1")
    assert row["n_road_wet"] == 1
    assert row["hz_class"] == nh.Settings().unknown_aadt
    assert "AADT" in (row["hz_gaps"] or "")
    imp = _one(io.read_layer(out["impacted"]), "D1")
    assert imp["kind"] == "road" and imp["aadt_src"] == "no AADT; no traffic layer"


def test_classify_needs_structures_and_a_known_criterion(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import classify
    work, record = _case(tmp_path, 1.0, 1.0, [])
    with pytest.raises(ChainError, match="needs a structures layer"):
        classify.run({}, str(work), 8.0)
    with pytest.raises(ChainError, match="crit must be one of"):
        classify.run(dict(record, crit="guess"), str(work), 8.0)
    with pytest.raises(ChainError, match="no simulation results"):
        classify.run(record, str(tmp_path / "empty"), 8.0)
