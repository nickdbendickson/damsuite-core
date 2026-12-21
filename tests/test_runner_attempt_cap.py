"""runner.simulate when every attempt ends while the clip is still being enlarged (#45).

No GDAL, no QGIS: a synthetic sloping DEM and the built-in engines.
"""
import numpy as np

from damsuite_core.screening import runner as rn


def _load_dem(center, half, cell):
    n = max(int(2 * half / cell), 10)
    dem = np.full((n, n), 100.0) - np.linspace(0.0, 2.0, n)[:, None]
    gt = (center[0] - half, float(cell), 0.0, center[1] + half, 0.0, -float(cell))
    return dem, gt


def _case():
    return {
        "dam_id": "GROW", "breach_xy": (0.0, 0.0), "flow_az": 180.0,
        "t": np.array([0.0, 60.0, 61.0]), "q": np.array([0.0, 5.0, 0.0]),
        "hb_m": 2.0, "bb_m": 6.0, "bavg_m": 6.0, "tf_s": 600.0,
        "dam_line_xy": np.array([[-20.0, 0.0], [20.0, 0.0]]), "start_elev": 101.0, "invert": 99.0,
    }


def _check_failed_with_the_reason(res, attempts, reason):
    assert res["status"] == "FAILED", res["notes"]
    assert res["attempts"] == attempts
    note = " ".join(res["notes"])
    assert "no flood was run in {} attempt(s)".format(attempts) in note, note
    assert reason in note, note
    # not the Python error text the unbound name used to give
    assert "local variable" not in note and "'out'" not in note and "referenced before" not in note
    assert "depth" not in res and "gt" not in res


def test_a_reservoir_that_keeps_reaching_the_edge_fails_with_the_reason(monkeypatch):
    monkeypatch.setattr(rn, "_reservoir_setup", lambda dem, gt, cell, case, notes: "grow")
    opts = dict(engine="builtin-reservoir", cell=10.0, radius_m=150.0, radius_max_m=10000.0,
                corridor=False, sim_s=30.0, timeout_s=30, max_attempts=2)
    res = rn.simulate(_case(), _load_dem, opts=opts)
    _check_failed_with_the_reason(res, 2, "reservoir reaches the terrain edge")
    assert "clip enlarged to 600 m" in " ".join(res["notes"])


def test_a_pregrow_trace_that_keeps_leaving_the_clip_fails_with_the_reason(monkeypatch):
    monkeypatch.setattr(rn.tg, "trace_path", lambda dem, start: ([start, (start[0] + 1, start[1])], "edge"))
    opts = dict(engine="builtin", cell=10.0, radius_m=150.0, radius_max_m=10000.0, pregrow=True,
                corridor=False, sim_s=30.0, timeout_s=30, max_attempts=1)
    res = rn.simulate(_case(), _load_dem, opts=opts)
    _check_failed_with_the_reason(res, 1, "downstream trace leaves the clip")


def test_a_run_that_grows_once_and_then_floods_still_succeeds(monkeypatch):
    calls = {"n": 0}

    def grow_once(dem, gt, cell, case, notes):
        calls["n"] += 1
        return "grow" if calls["n"] == 1 else None      # second attempt: set-up fails, injection is used

    monkeypatch.setattr(rn, "_reservoir_setup", grow_once)
    opts = dict(engine="builtin-reservoir", cell=10.0, radius_m=150.0, radius_max_m=10000.0,
                corridor=False, sim_s=30.0, timeout_s=60, max_attempts=3)
    res = rn.simulate(_case(), _load_dem, opts=opts)
    assert res["status"] == "ok", res["notes"]
    assert res["attempts"] == 2 and res["radius_m"] == 300.0
    assert res["depth"].shape[0] == int(600.0 / 10.0) and res["gt"][0] == -300.0
