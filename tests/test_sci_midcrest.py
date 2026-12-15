"""Mid-crest elevation. DamSafety_Screening/tests/test_storage_midcrest.py.

The crest the storage step passes is this value. The 98th percentile near the
dam point is what the tool uses when the line has no DEM.
"""
import numpy as np
import pytest

pytest.importorskip("scipy", reason="below-pool volume")
from damsuite_core.screening.science import midcrest as mc  # noqa: E402
from damsuite_core.screening.science import storage  # noqa: E402

cell, n = 5.0, 200
yy, xx = np.mgrid[0:n, 0:n]
r = np.hypot(xx - n / 2, yy - n / 2) * cell
bed = 100.0 + 0.002 * r ** 2
pool = 105.0
water = bed < pool
dem = np.where(water, pool, bed)


def test_a_midcrest_elevation_replaces_the_percentile_and_the_height_cap_stays():
    import scipy.ndimage as ndi
    previous = storage.ndi
    storage.ndi = ndi
    try:
        _midcrest_crest_and_cap()
    finally:
        storage.ndi = previous


def _midcrest_crest_and_cap():
    base = storage.estimate_storage(dem, water, cell, dam_xy_idx=(100, 160), max_depth_m=5.0)
    got = storage.estimate_storage(
        dem, water, cell, dam_xy_idx=(100, 160), max_depth_m=5.0, crest_z_m=107.5)
    assert abs(got.crest_elev - 107.5) < 1e-9
    assert any("mid-crest" in note for note in got.notes)
    assert abs(base.crest_elev - 107.5) > 0.1
    assert not any("mid-crest" in note for note in base.notes)
    for bad in (None, float("nan"), -9999.0):
        other = storage.estimate_storage(
            dem, water, cell, dam_xy_idx=(100, 160), max_depth_m=5.0, crest_z_m=bad)
        assert abs(other.crest_elev - base.crest_elev) < 1e-9
    capped = storage.estimate_storage(
        dem, water, cell, dam_xy_idx=(100, 160), max_depth_m=5.0,
        crest_z_m=120.0, known_height_m=3.0)
    assert abs(capped.crest_elev - (pool + 3.0)) < 1e-9


def test_midcrest_on_a_ridge():
    gt = (0.0, 1.0, 0.0, 40.0, 0.0, -1.0)
    ys = 40.0 - (np.arange(80) + 0.5)
    z = np.tile((10.0 - 0.2 * np.abs(ys - 22.5))[:, None], (1, 60))
    rec = mc.midcrest([(10.0, 20.0), (50.0, 20.0)], mc.bilinear(z, gt), original_xy=(30.0, 20.0))
    assert abs(rec["xy"][0] - 30.0) < 1e-6 and abs(rec["xy"][1] - 22.5) <= 0.05
    assert abs(rec["moved_m"] - 2.5) <= 0.06 and abs(rec["z_m"] - 10.0) < 0.02
