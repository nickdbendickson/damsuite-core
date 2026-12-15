"""Proposed embankment. DamSafety_Screening/tests/test_proposed.py.

The hydrograph step carries PHRASE onto a dam whose notes already say it.
The rest of this module is the same file, so the pin stays covered.
"""
import numpy as np
import pytest

pytest.importorskip("scipy", reason="reservoir fill / storage")
from damsuite_core.screening.science import proposed as pr  # noqa: E402

FT = pr.FT


def bowl(x0=20.0, y_top=200.0, cell=2.0, n=90):
    """Ground in metres. A bowl centred at (100, 100); y decreases down the rows."""
    gt = (x0, cell, 0.0, y_top, 0.0, -cell)
    xs = x0 + (np.arange(n) + 0.5) * cell
    ys = y_top - (np.arange(n) + 0.5) * cell
    x, y = np.meshgrid(xs, ys)
    z = 100.0 + ((y - 100.0) / 30.0) ** 2 * 8.0 + ((x - 100.0) / 40.0) ** 2 * 6.0
    return z, gt, x, y


def test_contained():
    z, gt, x, y = bowl()
    raw = z.copy()
    line = np.array([[100.0, 40.0], [100.0, 160.0]])
    emb, stor, text, conf = pr.build(
        z, gt, line, crest_m=104.0, crest_width_m=12 * FT, us_h=3.0, ds_h=3.0,
        upstream="left", upstream_given=True, steps=24)
    assert np.array_equal(z, raw, equal_nan=True)
    assert abs(emb["bed_m"] - 100.0) < 0.15, emb["bed_m"]
    assert abs(emb["height_m"] - 4.0) < 0.2, emb["height_m"]
    assert abs(emb["breach_xy"][0] - 100.0) < 2.0
    assert abs(emb["breach_xy"][1] - 100.0) < 4.0, emb["breach_xy"]
    assert emb["crest_len_m"] > 30.0
    assert stor["rim_kind"] == "contained", (stor["rim_kind"], stor["rim_m"])
    assert stor["storage_crest_m3"] > 1000.0
    assert stor["pool_m"] > emb["bed_m"] and stor["pool_m"] < emb["bed_m"] + 0.2
    assert text.startswith(pr.PHRASE)
    assert conf == "high"
    on = emb["raised"] & (np.abs(emb["d_up"]) <= 0.5 * emb["crest_width_m"] + 1e-6)
    assert on.any() and np.allclose(emb["dem"][on], 104.0)
    assert np.all(emb["dem"][emb["raised"]] >= raw[emb["raised"]] - 1e-6)
    again = pr.insert_embankment(emb["dem"], gt, line, 104.0, 12 * FT, 3.0, 3.0, "left", measure=False)
    assert np.nanmax(np.abs(again["dem"] - emb["dem"])) < 1e-6
    spiked = emb["dem"].copy()
    spiked[0, 0] = 140.0
    crest_ft, err = pr.crest_check(spiked, x, y, emb["breach_xy"], 104.0, 12 * FT)
    assert err is None and abs(crest_ft - 104.0 / FT) < 0.01, (crest_ft, err)
    _ft, err2 = pr.crest_check(raw, x, y, emb["breach_xy"], 104.0, 12 * FT)
    assert err2 and "not in the grid" in err2
    spec = pr.json_safe_spec(emb, stor, line, [[-100.5, 47.0], [-100.4, 47.1]], "PROP-1")
    assert spec["phrase"] == pr.PHRASE and spec["crs"] == "EPSG:5070"
    assert spec["rim_kind"] == "contained" and spec["line_xy"][0][0] == 100.0


def test_saddle():
    z, gt, _x, _y = bowl()
    line = np.array([[100.0, 90.0], [100.0, 110.0]])
    emb, stor, text, conf = pr.build(
        z, gt, line, 104.0, 12 * FT, 3.0, 3.0, upstream="left", upstream_given=False)
    assert stor["rim_kind"] == "saddle", (stor["rim_kind"], stor["rim_m"])
    assert stor["rim_m"] < 104.0 - 0.5, stor["rim_m"]
    assert stor["holdable_m3"] < stor["storage_crest_m3"]
    assert conf == "low"
    assert "pool leaves the basin" in text
    assert "left of the drawn direction" in text
    del emb


def test_off_grid_does_not_raise_when_unmeasured():
    z, gt, _x, _y = bowl()
    line = np.array([[10000.0, 0.0], [10000.0, 50.0]])
    emb = pr.insert_embankment(z, gt, line, 104.0, 4.0, 3.0, 3.0, "left", measure=False)
    assert not emb["raised"].any()
