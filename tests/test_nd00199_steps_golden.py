"""ND00199 through the built-in terrain, triage and flood steps. No QGIS.

The stand-in grid of tests/nd00199_case.py is written as an EPSG:5070
GeoTIFF and run through the chain steps with the pinned hydrograph
(golden.json "hydrograph") and breach (golden.json "breach_direction").

* terrain: the clip of the stand-in is the stand-in, cell for cell.
* triage: the step's envelope on the stand-in, with the pin's envelope
  settings (n 0.05, margin 0.15 m, volume factor 2), against golden.json
  "triage". The step starts from the breach toe the flood engine uses and
  caps the half-width at the clip's half-width, so reach and wet cells are
  compared with the pins and the difference is reported, not pinned over.
* flood: the built-in engine for a short simulated time on the stand-in.
* classify: the ACER TM 11 charts on that flood with an empty structures
  layer (the stand-in has no receptors): Low, confidence "review" because
  the flood reaches the stand-in's edge.

Pins in golden.json are not edited here. Numbers this port produces that
golden.json does not pin are in tests/fixtures/nd00199/steps.json, a
regression record of this port (provenance in the file), not a published
value.
"""
import json
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

import nd00199_case as case  # noqa: E402
from test_steps import _one, _osgeo, _write_dem, _write_vectors  # noqa: E402

pytest.importorskip("scipy.ndimage")

# The stand-in's origin, moved into EPSG:5070 near the record's dam point
# (multiples of the 10 m cell, so a clip centred on a cell corner is exact).
OX, OY = -106740.0, 2666070.0
STEPS_PATH = Path(case.FIXTURE_DIR) / "steps.json"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    from damsuite_core.screening.science import terrain as sci_terrain

    def refuse(*args, **kwargs):
        raise AssertionError("terrain.fetch_3dep was called")

    monkeypatch.setattr(sci_terrain, "fetch_3dep", refuse)
    monkeypatch.setattr(sci_terrain, "fetch_3dep_tile", refuse)


def _golden():
    with open(case.GOLDEN_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def _standin(tmp_path):
    dem, _water, gt, cell, _pool, _crest, _elev = case._dem_arrays()
    gt5070 = (OX + gt[0], gt[1], 0.0, OY + gt[3], 0.0, gt[5])
    path = str(tmp_path / "dem" / "nd00199_standin.tif")
    _write_dem(path, dem, gt5070)
    return path, dem, gt5070


def _layers(work, g):
    bd, hy = g["computed"]["breach_direction"], g["computed"]["hydrograph"]
    bx, by = OX + bd["breach_x_m"], OY + bd["breach_y_m"]
    attrs = {"dam_id": "ND00199", "haz_existing": "Low", "td_vw_m3": hy["vw_m3"],
             "td_qp_m3s": hy["qp_m3s"], "td_rel_m3": hy["released_m3"], "td_bb_m": hy["bavg_m"],
             "td_hb_m": hy["hb_m"], "td_csv": case.HYDROGRAPH_PATH}
    fields = [("dam_id", "string"), ("haz_existing", "string"), ("td_vw_m3", "real"),
              ("td_qp_m3s", "real"), ("td_rel_m3", "real"), ("td_bb_m", "real"), ("td_hb_m", "real"),
              ("td_csv", "string")]
    _write_vectors(str(work / "5_dams_breach.gpkg"), 5070, "point", fields,
                   [("POINT ({} {})".format(bx, by), attrs)])
    _write_vectors(str(work / "4_breach_points.gpkg"), 5070, "point",
                   [("dam_id", "string"), ("flow_az", "real")],
                   [("POINT ({} {})".format(bx, by), {"dam_id": "ND00199", "flow_az": bd["flow_az_deg"]})])


def test_nd00199_terrain_clip_is_the_standin(tmp_path):
    gdal, _ogr, _osr = _osgeo()
    import numpy as np
    from damsuite_core.screening.steps import terrain
    path, dem, gt = _standin(tmp_path)
    work = tmp_path / "work"
    cx, cy = OX + 400.0, OY + 520.0
    _write_vectors(str(tmp_path / "dams.gpkg"), 5070, "point", [("dam_id", "string")],
                   [("POINT ({} {})".format(cx, cy), {"dam_id": "ND00199"})])
    out = terrain.run({"dem": path, "dams": str(tmp_path / "dams.gpkg"), "radius_m": 200.0}, str(work), 16.0)
    assert out["n"] == 1 and out["failed"] == 0
    ds = gdal.Open(str(work / "2_terrain" / "dam_ND00199.tif"))
    clip = ds.GetRasterBand(1).ReadAsArray().astype(float)
    cgt = ds.GetGeoTransform()
    ds = None
    assert cgt == (cx - 200.0, 10.0, 0.0, cy + 200.0, 0.0, -10.0)
    r0, c0 = int(round((gt[3] - cgt[3]) / 10.0)), int(round((cgt[0] - gt[0]) / 10.0))
    want = dem[r0:r0 + 40, c0:c0 + 40]
    np.testing.assert_allclose(clip, want.astype(np.float32), rtol=0, atol=1e-4)


def _run_triage_flood(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import flood, io, triage
    g = _golden()
    path, dem, gt = _standin(tmp_path)
    work = tmp_path / "work"
    (work / "2_terrain").mkdir(parents=True)
    _write_dem(str(work / "2_terrain" / "dam_ND00199.tif"), dem, gt)
    _layers(work, g)
    inp = g["inputs"]
    record = {"triage_n": inp["envelope_n"], "margin_m": 0.15, "volume_factor": inp["envelope_volume_factor"],
              "big_af": 0, "audit_pct": 0, "corridor": False, "skip_triage": False,
              "simh": 1.0, "simmax": 1.0, "corridor_sim": False, "cascade": "off"}
    tri = triage.run(record, str(work), 16.0)
    trow = _one(io.read_layer(tri["out"]), "ND00199")
    # The record was made with cached clips only, and CI has no network: keep that choice here.
    sim = flood.run(dict(record, larger_clips="cache"), str(work), 16.0)
    srow = _one(io.read_layer(sim["out"]), "ND00199")
    # No structure data for the stand-in: an empty structures layer, so classify runs on roads-free,
    # receptor-free terrain and the class rests on the flood alone.
    _write_vectors(str(tmp_path / "structures.gpkg"), 5070, "point", [("OCC_CLS", "string")], [])
    from damsuite_core.screening.steps import classify
    hz = classify.run(dict(record, structures=str(tmp_path / "structures.gpkg")), str(work), 16.0)
    hrow = _one(io.read_layer(hz["out"]), "ND00199")
    return g, tri, trow, srow, hrow


def _recorded():
    with open(str(STEPS_PATH), encoding="utf-8") as fh:
        return json.load(fh)


def test_nd00199_triage_difference_from_the_pin_is_start_and_half_width():
    """The step's two choices alone move the golden envelope to the step's numbers."""
    import numpy as np
    from damsuite_core.screening import runner as rn
    from damsuite_core.screening.science import triage as tg
    g, rec = _golden(), _recorded()["triage"]
    pin, hy, bd = g["computed"]["triage"], g["computed"]["hydrograph"], g["computed"]["breach_direction"]
    dem, _w, gt, cell, _p, _c, _e = case._dem_arrays()
    inj = rn.injection_cells(gt, dem.shape, (bd["breach_x_m"], bd["breach_y_m"]), bd["flow_az_deg"],
                             hy["bavg_m"], hy["hb_m"], cell)
    start = (int(np.mean([c[0] for c in inj])), int(np.mean([c[1] for c in inj])))
    assert list(start) == rec["start_rc"]
    kw = dict(n=0.05, margin_m=0.15, margin_frac=0.3, volume_factor=2.0)
    pin_start = (g["computed"]["reservoir"]["breach_rc"][0] + g["inputs"]["triage_downstream_cells"],
                 g["computed"]["reservoir"]["breach_rc"][1])
    for st, half, reach, wet in ((pin_start, 1500.0, pin["reach_m"], pin["wet_cells"]),
                                 (start, rec["half_width_m"], rec["reach_m"], rec["wet_cells"])):
        env = tg.screen(dem, gt, st, hy["qp_m3s"], hy["released_m3"], half_width_m=half, **kw)
        assert (env["reach_m"], int(env["mask"].sum())) == (reach, wet)


# Nick accepted the triage difference on 2026-12-16 ("close enough"): on the ND00199 stand-in the
# step gives reach 480 m and 962 wet cells against the golden.json pins 490 m and 972. The step
# starts at the flood engine's breach toe (one 10 m cell lower than the pin's start) and caps the
# half-width at the clip's half-width (360 m here, 1,500 m in the pin). Both stay within one cell
# of reach and about 1 % of wet cells, so the test accepts up to these tolerances and no more.
TRIAGE_REACH_TOL_M = 10.0          # one stand-in cell
TRIAGE_WET_CELLS_TOL = 10          # 972 -> 962
TRIAGE_WET_CELLS_TOL_FRAC = 0.011  # about 1 % of the pin


def test_nd00199_triage_difference_is_within_the_accepted_tolerance(tmp_path):
    """Nick, 2026-12-16: 480 m vs 490 m and 962 vs 972 are close enough. Accepted within the
    tolerances above; a larger move still fails."""
    g, tri, trow, srow, hrow = _run_triage_flood(tmp_path)
    gdal = _osgeo()[0]
    pin = g["computed"]["triage"]
    assert abs(trow["tri_reach_m"] - pin["reach_m"]) <= TRIAGE_REACH_TOL_M
    ds = gdal.Open(str(Path(tri["envelopes"]) / "ND00199_triage_depth.tif"))
    wet = int((ds.GetRasterBand(1).ReadAsArray() > 0).sum())
    ds = None
    tol = max(TRIAGE_WET_CELLS_TOL, TRIAGE_WET_CELLS_TOL_FRAC * pin["wet_cells"])
    assert abs(wet - pin["wet_cells"]) <= tol, (wet, pin["wet_cells"], tol)


def test_nd00199_triage_and_flood_steps(tmp_path):
    g, tri, trow, srow, hrow = _run_triage_flood(tmp_path)
    gdal = _osgeo()[0]
    rec = _recorded()
    pin = g["computed"]["triage"]
    t = rec["triage"]
    assert (trow["tri_result"], trow["tri_reason"], trow["tri_reach_m"]) == (t["result"], t["reason"], t["reach_m"])
    assert abs(trow["tri_reach_m"] - pin["reach_m"]) <= 10.0
    ds = gdal.Open(str(Path(tri["envelopes"]) / "ND00199_triage_depth.tif"))
    wet = int((ds.GetRasterBand(1).ReadAsArray() > 0).sum())
    ds = None
    assert wet == t["wet_cells"]
    f = rec["flood"]
    assert (srow["sim_status"], srow["edge_flag"]) == (f["status"], f["edge_flag"]), srow["sim_notes"]
    assert "Cached clips only" in srow["sim_notes"]
    for key in ("sim_h", "radius_m", "sim_cell_m", "area_ha"):
        assert srow[key] == pytest.approx(f[key], rel=1e-9), key
    for key in ("max_depth_m", "max_vel_ms", "max_dv_m2s"):
        assert srow[key] == pytest.approx(f[key], rel=1e-3), key
    h = rec["classify"]
    assert (hrow["hz_class"], hrow["hz_conf"], hrow["n_bldg_wet"]) == (h["hz_class"], h["hz_conf"], h["n_bldg_wet"])
    assert "terrain edge" in hrow["hz_notes"]
