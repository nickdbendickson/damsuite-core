"""terrain, triage and flood as chain steps, and all eight through default_steps.

Synthetic EPSG:5070 DEMs and GeoPackages, as tests/test_steps.py. GDAL cases
skip without osgeo. Nothing here downloads: a 3DEP request goes to a fake
fetch, and a test fails if the real one is reached. The flood runs are the
built-in engine on small grids for a short simulated time.
"""
import json
import os
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

from damsuite_core import __version__  # noqa: E402
from damsuite_core.screening import STEPS, ChainError, default_steps, run_chain  # noqa: E402
from test_steps import _one, _osgeo, _write_dem, _write_vectors  # noqa: E402


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """The real 3DEP request must never run in these tests."""
    from damsuite_core.screening.science import terrain as sci_terrain

    def refuse(*args, **kwargs):
        raise AssertionError("terrain.fetch_3dep was called")

    monkeypatch.setattr(sci_terrain, "fetch_3dep", refuse)
    monkeypatch.setattr(sci_terrain, "fetch_3dep_tile", refuse)


# ------------------------------------------------------------------ a dam in a valley
DAM_X, DAM_Y = 600.0, 2000.0
CELL = 10.0
X0, Y_TOP = -1000.0, 3600.0
NX, NY = 320, 330


def _valley():
    """A south-draining V valley, an embankment at y = 2000 and a flat pool behind it."""
    import numpy as np
    xs = X0 + (np.arange(NX) + 0.5) * CELL
    ys = Y_TOP - (np.arange(NY) + 0.5) * CELL
    xx, yy = np.meshgrid(xs, ys)
    z = 100.0 + 0.004 * (yy - 2000.0) + 0.03 * np.abs(xx - DAM_X)
    crest = (np.abs(yy - DAM_Y) <= 15.0) & (np.abs(xx - DAM_X) <= 300.0)
    z = np.where(crest, np.maximum(z, 108.0), z)
    pool = (yy > DAM_Y + 15.0) & (yy <= 2300.0) & (np.abs(xx - DAM_X) <= 150.0)
    z = np.where(pool & (z < 104.0), 104.0, z)
    return z, (X0, CELL, 0.0, Y_TOP, 0.0, -CELL)


def _inputs(tmp_path):
    """DEM, DWR point, water body and dam line for one dam."""
    dem, gt = _valley()
    dem_path = str(tmp_path / "dem" / "valley.tif")
    _write_dem(dem_path, dem, gt)
    dwr = str(tmp_path / "dwr.gpkg")
    _write_vectors(dwr, 5070, "point", [
        ("structure_", "real"), ("dam_name", "string"), ("max_dam_he", "real"),
        ("normal_vol", "real"), ("max_pool_v", "real"), ("normal_are", "real"),
        ("hazard_cla", "string"), ("status", "string"), ("national_i", "string"),
        ("dam_length", "real"),
    ], [(
        "POINT ({} {})".format(DAM_X, DAM_Y),
        {"structure_": 9, "dam_name": "Valley", "max_dam_he": 20, "normal_vol": 40,
         "max_pool_v": 60, "normal_are": 10, "hazard_cla": "Low", "status": "Intact",
         "national_i": "", "dam_length": 600},
    )])
    water = str(tmp_path / "water.gpkg")
    _write_vectors(water, 5070, "polygon", [("name", "string")], [(
        "POLYGON ((460 2020, 740 2020, 740 2290, 460 2290, 460 2020))", {"name": "pool"},
    )])
    lines = str(tmp_path / "lines.gpkg")
    _write_vectors(lines, 5070, "line", [("structure_id", "int")], [(
        "LINESTRING (310 2000, 890 2000)", {"structure_id": 9},
    )])
    return {"dem": dem_path, "dwr": dwr, "dwr_units": 1, "waterbodies": water, "dam_lines": lines}


def _dams_layer(path, dam_id="DWR-9", x=DAM_X, y=DAM_Y):
    _write_vectors(path, 5070, "point", [("dam_id", "string"), ("name", "string")], [(
        "POINT ({} {})".format(x, y), {"dam_id": dam_id, "name": "Valley"},
    )])


# ------------------------------------------------------------------ terrain
def test_terrain_clips_a_given_dem_and_reuses_the_clip(tmp_path):
    gdal, _ogr, _osr = _osgeo()
    from damsuite_core.screening.steps import common as cm
    from damsuite_core.screening.steps import terrain
    record = _inputs(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    _dams_layer(str(work / "1_dams.gpkg"))
    out = terrain.run(dict(record, radius_ft=1000.0), str(work), 20)
    clip = work / "2_terrain" / "dam_DWR-9.tif"
    assert out["n"] == 1 and out["failed"] == 0 and out["dam_ids"] == ["DWR-9"]
    ds = gdal.Open(str(clip))
    gt = ds.GetGeoTransform()
    assert gt[1] == pytest.approx(10.0) and ds.RasterXSize == 61
    assert "5070" in ds.GetProjection() or "Albers" in ds.GetProjection()
    ds = None
    array, _gt = cm.read_dem(str(clip))
    assert array[30, 30] == pytest.approx(108.0, abs=0.5)
    stamp = os.path.getmtime(clip)
    again = terrain.run(dict(record, radius_ft=1000.0), str(work), 20)
    assert again["skipped"] == 1 and os.path.getmtime(clip) == stamp


def test_terrain_reclips_when_the_dem_or_half_width_changes(tmp_path):
    gdal, _ogr, _osr = _osgeo()
    from damsuite_core.screening.steps import common as cm
    from damsuite_core.screening.steps import terrain
    record = _inputs(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    _dams_layer(str(work / "1_dams.gpkg"))
    terrain.run(dict(record, radius_ft=1000.0), str(work), 20)
    clip = work / "2_terrain" / "dam_DWR-9.tif"
    wider = terrain.run(dict(record, radius_ft=1500.0), str(work), 20)
    assert wider["skipped"] == 0 and gdal.Open(str(clip)).RasterXSize == 91
    dem, gt = _valley()
    _write_dem(record["dem"], dem + 1.0, gt)
    os.utime(record["dem"], ns=(1, 1))
    moved = terrain.run(dict(record, radius_ft=1500.0), str(work), 20)
    assert moved["skipped"] == 0
    array, _gt = cm.read_dem(str(clip))
    assert array[45, 45] == pytest.approx(109.0, abs=0.5)
    # A clip without a sidecar (the plugin's) is reused as the tool does.
    (work / "2_terrain" / "dam_DWR-9.source.json").unlink()
    assert terrain.run(dict(record, radius_ft=1000.0), str(work), 20)["skipped"] == 1


def test_terrain_refuses_to_download_unless_asked(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import terrain
    work = tmp_path / "work"
    work.mkdir()
    _dams_layer(str(work / "1_dams.gpkg"))
    with pytest.raises(ChainError, match="terrain_source = '3dep'"):
        terrain.run({}, str(work), 20)
    with pytest.raises(ChainError, match="600 ft minimum"):
        terrain.run({"dem": "x.tif", "radius_ft": 100}, str(work), 20)


def test_terrain_3dep_uses_the_injected_fetch(tmp_path):
    _osgeo()
    import numpy as np
    from damsuite_core.screening.steps import terrain
    work = tmp_path / "work"
    work.mkdir()
    _dams_layer(str(work / "1_dams.gpkg"))
    calls = []

    def fetch(ext, cell, out_dir, stem, log=None, cancel=None):
        calls.append((tuple(ext), cell, stem))
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, stem + "_t0.tif")
        nx = int(round((ext[2] - ext[0]) / cell))
        ny = int(round((ext[3] - ext[1]) / cell))
        _write_dem(path, np.full((ny, nx), 250.0), (ext[0], cell, 0.0, ext[3], 0.0, -cell))
        return [path]

    steps = default_steps(terrain=terrain.make(fetch))
    out = steps["terrain"]({"terrain_source": "3dep", "radius_ft": 1000.0}, str(work), 20)
    assert out["n"] == 1 and len(calls) == 1
    ext, cell, stem = calls[0]
    assert stem == "dDWR-9" and cell == 10.0
    assert ext[2] - ext[0] == pytest.approx(2 * 1000.0 * 0.3048)
    assert not os.path.exists(os.path.join(str(work), "2_terrain", "_tmp", "dDWR-9_t0.tif"))


def test_terrain_without_ground_at_the_dam_fails_without_downloading(tmp_path):
    _osgeo()
    import numpy as np
    from damsuite_core.screening.steps import terrain
    dem = np.full((50, 50), 300.0)
    path = str(tmp_path / "far.tif")
    _write_dem(path, dem, (100000.0, 10.0, 0.0, 100500.0, 0.0, -10.0))
    work = tmp_path / "work"
    work.mkdir()
    _dams_layer(str(work / "1_dams.gpkg"))
    with pytest.raises(ChainError, match="no terrain for any of the 1 dam"):
        terrain.run({"dem": path, "radius_ft": 1000.0}, str(work), 20)
    assert not os.path.exists(work / "2_terrain" / "dam_DWR-9.tif")


def test_terrain_local_folder_converts_feet_tiles(tmp_path):
    gdal, _ogr, _osr = _osgeo()
    import numpy as np
    from damsuite_core.screening.steps import common as cm
    from damsuite_core.screening.steps import terrain
    assert terrain.z_unit_scale("US survey foot")[1] == "us-ft"
    assert terrain.z_unit_scale("ft") == (0.3048, "ft")
    assert terrain.z_unit_scale("") == (1.0, "")
    folder = tmp_path / "tiles"
    path = str(folder / "feet.tif")
    _write_dem(path, np.full((100, 100), 1000.0), (100.0, 10.0, 0.0, 2500.0, 0.0, -10.0))
    ds = gdal.Open(path, gdal.GA_Update)
    ds.GetRasterBand(1).SetUnitType("ft")
    ds = None
    work = tmp_path / "work"
    work.mkdir()
    _dams_layer(str(work / "1_dams.gpkg"), x=600.0, y=2000.0)
    out = terrain.run({"local_dem": str(folder), "radius_ft": 1000.0}, str(work), 20)
    assert out["n"] == 1
    assert any("tagged in feet" in line for line in out["log"])
    array, _gt = cm.read_dem(str(work / "2_terrain" / "dam_DWR-9.tif"))
    assert array[30, 30] == pytest.approx(304.8, abs=0.01)


# ------------------------------------------------------------------ triage
def _triage_inputs(tmp_path, work, haz="Low"):
    """5_dams_breach-like and 4_breach_points-like layers beside a cached clip."""
    import numpy as np
    dem, gt = _valley()
    _write_dem(str(work / "2_terrain" / "dam_DWR-9.tif"), dem, gt)
    _write_vectors(str(work / "5_dams_breach.gpkg"), 5070, "point", [
        ("dam_id", "string"), ("haz_existing", "string"), ("td_vw_m3", "real"), ("td_qp_m3s", "real"),
        ("td_rel_m3", "real"), ("td_bb_m", "real"), ("td_hb_m", "real"),
    ], [(
        "POINT ({} {})".format(DAM_X, DAM_Y),
        {"dam_id": "DWR-9", "haz_existing": haz, "td_vw_m3": 3000.0, "td_qp_m3s": 4.0,
         "td_rel_m3": 3000.0, "td_bb_m": 5.0, "td_hb_m": 3.0},
    )])
    _write_vectors(str(work / "4_breach_points.gpkg"), 5070, "point", [
        ("dam_id", "string"), ("flow_az", "real"),
    ], [("POINT ({} {})".format(DAM_X, DAM_Y - 20.0), {"dam_id": "DWR-9", "flow_az": 180.0})])
    del np


def test_triage_clears_an_empty_valley_and_writes_the_envelope(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import io, triage
    work = tmp_path / "work"
    (work / "2_terrain").mkdir(parents=True)
    _triage_inputs(tmp_path, work)
    out = triage.run({"corridor": False, "audit_pct": 0}, str(work), 20)
    row = _one(io.read_layer(out["out"]), "DWR-9")
    assert row["tri_result"] == "clear", row["tri_reason"]
    assert row["tri_reach_m"] > 0 and row["tri_hits"] == 0 and row["tri_corr"] == "off"
    assert os.path.isfile(row["tri_tif"])


def test_triage_sends_a_house_in_the_envelope_to_2d(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import io, triage
    work = tmp_path / "work"
    (work / "2_terrain").mkdir(parents=True)
    _triage_inputs(tmp_path, work)
    first = triage.run({"corridor": False}, str(work), 20)
    tif = _one(io.read_layer(first["out"]), "DWR-9")["tri_tif"]
    from damsuite_core.screening.steps import gis
    import numpy as np
    depth, gt = gis.read_tif(tif)
    r, c = np.argwhere(depth > 0)[len(np.argwhere(depth > 0)) // 2]
    x, y = gt[0] + (c + 0.5) * gt[1], gt[3] + (r + 0.5) * gt[5]
    bld = str(tmp_path / "bld.gpkg")
    _write_vectors(bld, 5070, "point", [("OCC_CLS", "string")], [
        ("POINT ({} {})".format(x, y), {"OCC_CLS": "Residential"}),
        ("POINT ({} {})".format(x + 1.0, y), {"OCC_CLS": "Agriculture shed"}),
    ])
    out = triage.run({"corridor": False, "structures": bld}, str(work), 20)
    row = _one(io.read_layer(out["out"]), "DWR-9")
    assert row["tri_result"] == "needs 2D"
    assert row["tri_reason"].startswith("1 structure(s) inside the envelope"), row["tri_reason"]


def test_triage_never_clears_a_dam_rated_above_low(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import io, triage
    work = tmp_path / "work"
    (work / "2_terrain").mkdir(parents=True)
    _triage_inputs(tmp_path, work, haz="High")
    out = triage.run({"corridor": False}, str(work), 20)
    row = _one(io.read_layer(out["out"]), "DWR-9")
    assert row["tri_result"] == "needs 2D" and "never clears a dam rated above Low" in row["tri_reason"]


def test_triage_corridor_without_streams_sends_the_clear_to_2d(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import io, triage
    work = tmp_path / "work"
    (work / "2_terrain").mkdir(parents=True)
    _triage_inputs(tmp_path, work)
    out = triage.run({}, str(work), 20)
    row = _one(io.read_layer(out["out"]), "DWR-9")
    assert row["tri_result"] == "needs 2D" and row["tri_corr"] == "incomplete"
    assert "needs the stream lines" in row["tri_corr_hit"]


def test_triage_over_the_size_limit_needs_2d_without_an_envelope(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import io, triage
    work = tmp_path / "work"
    (work / "2_terrain").mkdir(parents=True)
    _triage_inputs(tmp_path, work)
    out = triage.run({"big_af": 1.0}, str(work), 20)
    row = _one(io.read_layer(out["out"]), "DWR-9")
    assert row["tri_result"] == "needs 2D" and "above the triage limit" in row["tri_reason"]
    assert row["tri_tif"] is None


# ------------------------------------------------------------------ flood
def _hydrograph_csv(path, peak=4.0, t_end=1800.0):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("time_s,q_m3s\n")
        for t, q in ((0.0, 0.0), (t_end / 3.0, peak), (t_end, 0.0)):
            fh.write("{},{}\n".format(t, q))


def _flood_inputs(tmp_path, work):
    dem, gt = _valley()
    _write_dem(str(work / "2_terrain" / "dam_DWR-9.tif"), dem, gt)
    csv = str(work / "hydro.csv")
    _hydrograph_csv(csv)
    _write_vectors(str(work / "6_triage.gpkg"), 5070, "point", [
        ("dam_id", "string"), ("td_csv", "string"), ("td_vw_m3", "real"), ("td_hb_m", "real"),
        ("td_bb_m", "real"), ("tri_result", "string"),
    ], [(
        "POINT ({} {})".format(DAM_X, DAM_Y),
        {"dam_id": "DWR-9", "td_csv": csv, "td_vw_m3": 3000.0, "td_hb_m": 3.0, "td_bb_m": 5.0,
         "tri_result": "needs 2D"},
    )])
    _write_vectors(str(work / "4_breach_points.gpkg"), 5070, "point", [
        ("dam_id", "string"), ("flow_az", "real"),
    ], [("POINT ({} {})".format(DAM_X, DAM_Y - 20.0), {"dam_id": "DWR-9", "flow_az": 180.0})])


def test_flood_runs_the_builtin_engine_and_a_rerun_is_cached(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import flood, io
    work = tmp_path / "work"
    (work / "2_terrain").mkdir(parents=True)
    _flood_inputs(tmp_path, work)
    record = {"simh": 0.25, "simmax": 0.5}
    out = flood.run(record, str(work), 1.0)
    assert out["counts"] == {"ok": 1}, out["log"][-5:]
    row = _one(io.read_layer(out["out"]), "DWR-9")
    assert row["sim_status"] == "ok" and row["sim_engine"] == "builtin"
    assert row["max_depth_m"] > 0 and row["area_ha"] > 0 and row["sim_cell_m"] == 10.0
    for key in ("depth_tif", "vel_tif", "dv_tif", "arrive_tif"):
        assert os.path.isfile(row[key])
    sims = work / "7_simulations"
    assert (sims / "DWR-9" / "Depth (Max).tif").is_file()
    assert (sims / "DWR-9_td_extent.geojson").is_file()
    meta = json.loads((sims / "DWR-9_td_sim.json").read_text())
    assert meta["core_version"] == __version__
    again = flood.run(record, str(work), 1.0)
    assert again["counts"] == {"cached": 1}
    cached = _one(io.read_layer(again["out"]), "DWR-9")
    assert cached["max_depth_m"] == pytest.approx(row["max_depth_m"], rel=1e-6)


def test_flood_skips_a_triage_clear_and_refuses_lisflood_without_the_program(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import flood, io
    work = tmp_path / "work"
    (work / "2_terrain").mkdir(parents=True)
    _flood_inputs(tmp_path, work)
    with pytest.raises(ChainError, match="LISFLOOD-FP executable"):
        flood.run({"engine": "lisflood-acc"}, str(work), 1.0)
    with pytest.raises(ChainError, match="engine must be one of"):
        flood.run({"engine": "hec-ras"}, str(work), 1.0)
    _write_vectors(str(work / "6_triage.gpkg"), 5070, "point", [
        ("dam_id", "string"), ("tri_result", "string"), ("tri_audit", "string"),
    ], [("POINT ({} {})".format(DAM_X, DAM_Y), {"dam_id": "DWR-9", "tri_result": "clear", "tri_audit": "no"})])
    out = flood.run({}, str(work), 1.0)
    assert out["counts"] == {"triage": 1}
    assert _one(io.read_layer(out["out"]), "DWR-9")["sim_status"] == "triage"


# ------------------------------------------------------------------ the chain
def test_run_chain_with_the_built_in_steps(tmp_path):
    """All eight steps through default_steps(), nothing injected."""
    pytest.importorskip("scipy", reason="below-pool volume")
    _osgeo()
    from damsuite_core.screening.steps import io
    from test_steps_classify import _structures
    houses = str(tmp_path / "houses.gpkg")
    # Far down the valley side, above any flood. The flood step does not read it
    # (no buildings mode), so its structures gate does not see it.
    _structures(houses, [(2000.0, 500.0, "Residential", "Single Family")])
    record = dict(_inputs(tmp_path), radius_ft=2000.0, simh=0.25, simmax=0.5,
                  corridor=False, audit_pct=0, big_af=0, structures=houses)
    work = tmp_path / "work"
    from osgeo import gdal

    def opens(path):
        return gdal.Open(path) is not None

    results = run_chain(record, str(work), 1.0, default_steps(), dem_ok=opens)
    assert list(results) == list(STEPS)
    assert all(r["core_version"] == __version__ for r in results.values())
    assert results["terrain"]["n"] == 1
    assert (work / "2_terrain" / "dam_DWR-9.tif").is_file()
    assert results["triage"]["n"] == 1
    tri = _one(io.read_layer(str(work / "6_triage.gpkg")), "DWR-9")
    assert tri["tri_result"] in ("clear", "needs 2D")
    sim = _one(io.read_layer(str(work / "7_simulations.gpkg")), "DWR-9")
    if tri["tri_result"] == "needs 2D":
        assert sim["sim_status"] == "ok", sim["sim_notes"]
    else:
        assert sim["sim_status"] == "triage"
    hz = _one(io.read_layer(str(work / "8_hazard.gpkg")), "DWR-9")
    assert results["classify"]["n"] == 1 and (work / "8_impacted.gpkg").is_file()
    assert hz["hz_class"] == "Low" and hz["n_bldg_wet"] == 0, hz["hz_reason"]
    manifest = json.loads((work / "chain-manifest.json").read_text())
    assert manifest["core_version"] == __version__
    again = run_chain(record, str(work), 1.0, default_steps(), dem_ok=opens)
    assert [again[name] for name in STEPS] == [{"skipped": True}] * len(STEPS)


def test_default_steps_has_no_injected_step():
    from damsuite_core.screening.steps import INJECTED_ONLY, classify
    assert INJECTED_ONLY == ()
    assert default_steps()["classify"] is classify.run


# ------------------------------------------------------------------ larger clips from 3DEP
def _fake_fetch(calls, fail=False):
    import numpy as np

    def fetch(ext, cell, out_dir, stem, log=None, cancel=None):
        calls.append((tuple(ext), cell))
        if fail:
            raise OSError("3DEP unreachable (mocked)")
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, stem + "_t0.tif")
        nx = int(round((ext[2] - ext[0]) / cell))
        ny = int(round((ext[3] - ext[1]) / cell))
        _write_dem(path, np.full((ny, nx), 250.0), (ext[0], cell, 0.0, ext[3], 0.0, -cell))
        return [path]

    return fetch


def _small_clip(demdir, half=100.0, cell=3.0):
    import numpy as np
    os.makedirs(demdir, exist_ok=True)
    n = int(round(2 * half / cell))
    _write_dem(os.path.join(demdir, "dam_DWR-9.tif"), np.full((n, n), 100.0),
               (DAM_X - half, cell, 0.0, DAM_Y + half, 0.0, -cell))


def test_larger_clip_asks_3dep_at_the_runs_terrain_resolution(tmp_path):
    """Nick, 2026-12-16: a larger clip downloads 3DEP at the run's terrain resolution (the
    tool-2 clip's 3 m cell), then averages it onto the 10 m run grid."""
    _osgeo()
    from damsuite_core.screening.steps import gis
    demdir = str(tmp_path / "2_terrain")
    _small_clip(demdir, half=100.0, cell=3.0)
    calls = []
    loader = gis.TerrainLoader(demdir, "3dep", None, str(tmp_path), fetch=_fake_fetch(calls))
    dem, gt = loader.load("DWR-9", (DAM_X, DAM_Y), 400.0, 10.0, condition=False, source_cell=3.0)
    assert len(calls) == 1 and calls[0][1] == 3.0
    assert gt[1] == pytest.approx(10.0)
    assert dem.shape == (80, 80)
    assert float(dem[40, 79]) == pytest.approx(250.0)      # outside the cached clip: 3DEP


def test_larger_clip_falls_back_to_the_cached_clip_when_3dep_fails(tmp_path):
    _osgeo()
    import numpy as np
    from damsuite_core.screening.steps import gis
    demdir = str(tmp_path / "2_terrain")
    _small_clip(demdir, half=100.0, cell=3.0)
    calls, lines = [], []
    loader = gis.TerrainLoader(demdir, "3dep", None, str(tmp_path), fetch=_fake_fetch(calls, fail=True))
    dem, gt = loader.load("DWR-9", (DAM_X, DAM_Y), 400.0, 10.0, condition=False, source_cell=3.0,
                          log=lines.append)
    assert len(calls) == 1
    assert any("using the cached clip" in ln for ln in lines)
    assert float(dem[40, 40]) == pytest.approx(100.0)


def test_larger_clip_without_a_cache_and_without_3dep_fails(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import gis
    calls = []
    loader = gis.TerrainLoader(str(tmp_path / "none"), "3dep", None, str(tmp_path), fetch=_fake_fetch(calls, fail=True))
    with pytest.raises(OSError):
        loader.load("DWR-9", (DAM_X, DAM_Y), 400.0, 10.0, condition=False)


def test_flood_larger_clips_default_is_3dep_and_cache_stays_offline(tmp_path, monkeypatch):
    """The flood step's default for larger clips is 3DEP (Nick, 2026-12-16); larger_clips =
    'cache' keeps cached clips only and never asks."""
    _osgeo()
    from damsuite_core.screening.steps import flood, gis
    seen = []
    orig = gis.TerrainLoader.__init__

    def spy(self, demdir, source="cache", *a, **k):
        seen.append(source)
        return orig(self, demdir, source, *a, **k)

    monkeypatch.setattr(gis.TerrainLoader, "__init__", spy)
    for name, record, want in (("a", {"larger_clips": "cache"}, "cache"), ("b", {}, "3dep")):
        work = tmp_path / name
        (work / "2_terrain").mkdir(parents=True)
        _flood_inputs(tmp_path, work)
        flood.run(dict({"simh": 0.25, "simmax": 0.5}, **record), str(work), 1.0)
        assert seen[-1] == want, (name, seen)


def test_terrain_single_feet_dem_is_converted_to_metres(tmp_path):
    """A one-file dem tagged in feet is converted like a tile in a folder (#47)."""
    gdal, _ogr, _osr = _osgeo()
    import numpy as np
    from damsuite_core.screening.steps import common as cm
    from damsuite_core.screening.steps import terrain
    path = str(tmp_path / "feet.tif")
    _write_dem(path, np.full((100, 100), 1000.0), (100.0, 10.0, 0.0, 2500.0, 0.0, -10.0))
    ds = gdal.Open(path, gdal.GA_Update)
    ds.GetRasterBand(1).SetUnitType("ft")
    ds = None
    work = tmp_path / "work"
    work.mkdir()
    _dams_layer(str(work / "1_dams.gpkg"), x=600.0, y=2000.0)
    record = {"dem": path, "radius_ft": 1000.0}
    out = terrain.run(record, str(work), 20)
    assert out["n"] == 1
    assert any("tagged in feet" in line for line in out["log"])
    clip = work / "2_terrain" / "dam_DWR-9.tif"
    array, _gt = cm.read_dem(str(clip))
    assert array[30, 30] == pytest.approx(304.8, abs=0.01)
    assert terrain.run(record, str(work), 20)["skipped"] == 1
    # a clip cut from this DEM before the single-file path converted (no z_scale in its sidecar) is cut again
    sidecar = work / "2_terrain" / "dam_DWR-9.source.json"
    key = json.loads(sidecar.read_text())
    assert key["z_scale"] == pytest.approx(0.3048)
    del key["z_scale"]
    sidecar.write_text(json.dumps(key))
    assert terrain.run(record, str(work), 20)["skipped"] == 0
    # an untagged single file is assumed metres, with the folder path's warning
    plain = str(tmp_path / "plain.tif")
    _write_dem(plain, np.full((100, 100), 1000.0), (100.0, 10.0, 0.0, 2500.0, 0.0, -10.0))
    work2 = tmp_path / "work2"
    work2.mkdir()
    _dams_layer(str(work2 / "1_dams.gpkg"), x=600.0, y=2000.0)
    out2 = terrain.run({"dem": plain, "radius_ft": 1000.0}, str(work2), 20)
    assert any("no elevation unit tag" in line for line in out2["log"])
    array2, _gt2 = cm.read_dem(str(work2 / "2_terrain" / "dam_DWR-9.tif"))
    assert array2[30, 30] == pytest.approx(1000.0, abs=0.01)
    assert "z_scale" not in json.loads((work2 / "2_terrain" / "dam_DWR-9.source.json").read_text())


@pytest.mark.parametrize("given", ["file", "folder"])
def test_terrain_mosaic_vrt_stays_out_of_the_clip_folder_so_the_flood_gate_passes(tmp_path, monkeypatch, given):
    """A DEM in UTM 14N (feet) is clipped to EPSG:5070 and flood.run's "One CRS" gate passes.

    The mosaic VRT behind a single file or a folder of tiles is in the DEM's own
    CRS; step 7 lists every raster under 2_terrain as its terrain, so that VRT must
    not be written there (review of #47; the folder path had the same exposure).
    """
    gdal, _ogr, osr = _osgeo()
    import tempfile
    from damsuite_core.screening.steps import flood, terrain
    (tmp_path / "tmp").mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    e0, n0 = 300000.0, 5200000.0
    dem, gt = _valley()
    folder = tmp_path / "dem"
    path = str(folder / "valley_utm.tif")
    _write_dem(path, dem, (e0 + gt[0], gt[1], 0.0, n0 + gt[3], 0.0, gt[5]), epsg=26914)
    ds = gdal.Open(path, gdal.GA_Update)
    ds.GetRasterBand(1).SetUnitType("ft")
    ds = None
    src = osr.SpatialReference()
    src.ImportFromEPSG(26914)
    src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    dst = osr.SpatialReference()
    dst.ImportFromEPSG(5070)
    dst.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    ct = osr.CoordinateTransformation(src, dst)
    x, y, _z = ct.TransformPoint(e0 + DAM_X, n0 + DAM_Y)
    bx, by, _z = ct.TransformPoint(e0 + DAM_X, n0 + DAM_Y - 20.0)
    work = tmp_path / "work"
    work.mkdir()
    _dams_layer(str(work / "1_dams.gpkg"), x=x, y=y)
    record = {"dem": path if given == "file" else str(folder), "radius_ft": 1000.0}
    out = terrain.run(record, str(work), 20)
    assert out["n"] == 1 and out["failed"] == 0
    assert any("tagged in feet" in line for line in out["log"])
    csv = str(work / "hydro.csv")
    _hydrograph_csv(csv)
    _write_vectors(str(work / "6_triage.gpkg"), 5070, "point", [
        ("dam_id", "string"), ("td_csv", "string"), ("td_vw_m3", "real"), ("td_hb_m", "real"),
        ("td_bb_m", "real"), ("tri_result", "string"),
    ], [("POINT ({} {})".format(x, y), {"dam_id": "DWR-9", "td_csv": csv, "td_vw_m3": 3000.0, "td_hb_m": 3.0,
                                         "td_bb_m": 5.0, "tri_result": "needs 2D"})])
    _write_vectors(str(work / "4_breach_points.gpkg"), 5070, "point", [
        ("dam_id", "string"), ("flow_az", "real"),
    ], [("POINT ({} {})".format(bx, by), {"dam_id": "DWR-9", "flow_az": 180.0})])
    result = flood.run({"simh": 0.25, "simmax": 0.5, "larger_clips": "cache"}, str(work), 1.0)
    assert result["counts"] == {"ok": 1}
    assert any(line == "OK One CRS: EPSG:5070" for line in result["log"])
    assert sorted(os.listdir(work / "2_terrain")) == ["dam_DWR-9.source.json", "dam_DWR-9.tif"]
    assert os.listdir(tmp_path / "tmp") == []          # the scratch folder is gone with the step


def test_flood_reruns_when_the_hydrograph_or_an_option_changes(tmp_path):
    """Cached rasters are reused only while the inputs they were made from match (#48)."""
    _osgeo()
    from damsuite_core.screening.steps import flood, io
    work = tmp_path / "work"
    (work / "2_terrain").mkdir(parents=True)
    _flood_inputs(tmp_path, work)
    record = {"simh": 0.25, "simmax": 0.5}
    first = flood.run(record, str(work), 1.0)
    assert first["counts"] == {"ok": 1}, first["log"][-5:]
    depth1 = _one(io.read_layer(first["out"]), "DWR-9")["max_depth_m"]
    meta_path = work / "7_simulations" / "DWR-9_td_sim.json"
    meta = json.loads(meta_path.read_text())
    assert len(meta["inputs"]) == 64
    # step 5 rewrote the hydrograph with a bigger peak: the flood is simulated again
    _hydrograph_csv(str(work / "hydro.csv"), peak=16.0)
    second = flood.run(record, str(work), 1.0)
    assert second["counts"] == {"ok": 1}, second["log"][-5:]
    assert any("made from other inputs" in line for line in second["log"])
    depth2 = _one(io.read_layer(second["out"]), "DWR-9")["max_depth_m"]
    assert depth2 > depth1
    assert json.loads(meta_path.read_text())["inputs"] != meta["inputs"]
    # unchanged inputs: cached; a changed option: simulated again
    assert flood.run(record, str(work), 1.0)["counts"] == {"cached": 1}
    assert flood.run(dict(record, manning_n=0.08), str(work), 1.0)["counts"] == {"ok": 1}
    # rasters from a run that recorded no inputs (an older core, the plugin) are reused, and say so
    legacy = json.loads(meta_path.read_text())
    del legacy["inputs"]
    meta_path.write_text(json.dumps(legacy))
    old = flood.run(record, str(work), 1.0)
    assert old["counts"] == {"cached": 1}
    assert "did not record its inputs" in _one(io.read_layer(old["out"]), "DWR-9")["sim_notes"]
