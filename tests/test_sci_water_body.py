"""pick_water_body: the pond at the foot of a dam is not its reservoir, and a real one is kept."""
import numpy as np
import pytest

pytest.importorskip("scipy", reason="connected pools")
from damsuite_core.screening.science import storage as st  # noqa: E402

CELL, N, H = 5.0, 300, 10.0
xy = CELL * (np.arange(N) + 0.5) - 750.0
X, Y = np.meshgrid(xy, -xy)                         # the dam point is (0, 0); upstream is north
RC = (N // 2, N // 2)


def valley(slope=0.01, pool=None):
    """A 10 m dam (crest 510) across a valley; water behind it to `pool`."""
    ground = 500.0 + slope * Y + 0.05 * np.abs(X)
    dem = np.where(np.abs(Y) <= 10, np.maximum(ground, 510.0), ground)
    return dem if pool is None else np.where(Y > 10, np.maximum(dem, pool), dem)


def box(x0, x1, y0, y1):
    return (X > x0) & (X < x1) & (Y > y0) & (Y < y1)


def put(dem, mask, level):
    dem[mask] = level
    return mask


NOTHING = np.zeros((N, N), bool)


def test_a_pond_below_the_dam_does_not_replace_the_reservoir():
    dem = valley(pool=507.0)
    lake = (Y > 25) & (dem == 507.0)
    pond = put(dem, box(-15, 15, -50, -20), 499.5)
    mask, note = st.pick_water_body(dem, [pond, lake], CELL, RC, H)
    assert mask is lake and note.startswith("passed over a nearer water body at the foot of the dam"), note
    alone, _n = st.pick_water_body(dem, [lake], CELL, RC, H)
    assert st.estimate_storage(dem, mask, CELL, RC, known_height_m=H).total_m3 == \
        st.estimate_storage(dem, alone, CELL, RC, known_height_m=H).total_m3 > 500000


def test_a_nearly_full_lake_on_a_steeper_valley_is_taken():
    dem = valley(0.02, pool=509.0)                  # the foot + 10 m is below this pool
    lake = (Y > 25) & (dem == 509.0)
    pond = put(dem, box(-15, 15, -50, -20), 499.0)
    mask, note = st.pick_water_body(dem, [pond, lake], CELL, RC, H)
    assert mask is lake and note.startswith("passed over"), note


@pytest.mark.parametrize("slope", [0.0, 0.002])
@pytest.mark.parametrize("below", [0.3, 3.0])       # 3.0: a pool dug deeper than the ground below the dam
def test_a_dry_dam_pool_is_not_swapped_for_a_pond_downstream(slope, below):
    dem = valley(slope)
    pool = put(dem, box(-20, 20, 15, 55), 500.0 - below)
    pond = put(dem, box(85, 115, -75, -45), 504.0)
    mask, note = st.pick_water_body(dem, [pool, pond], CELL, RC, H)
    assert mask is pool and note.startswith("check the reservoir") and "pool 1653.5 ft" in note, note


def test_a_water_body_without_a_terrain_cell_is_passed_over():
    dem = valley(pool=507.0)
    lake = (Y > 25) & (dem == 507.0)
    mask, note = st.pick_water_body(dem, iter([NOTHING, lake]), CELL, RC, H)
    assert mask is lake and note == "passed over 1 nearer water body that covers no terrain cell"
    with pytest.raises(LookupError, match="no waterbody covers"):
        st.pick_water_body(dem, [NOTHING], CELL, RC, H)


def test_a_full_reservoir_is_kept_without_a_note():
    dem = valley(pool=507.0)
    lake = (Y > 10) & (dem == 507.0)
    above = put(dem, box(160, 190, 40, 70), 509.0)
    mask, note = st.pick_water_body(dem, [lake, above], CELL, RC, H)
    assert mask is lake and note == "", note


@pytest.mark.parametrize("slope", [0.01, 0.0])      # 0.0: a flat basin that reaches the terrain edge
def test_a_small_pool_behind_a_dry_or_nearly_empty_dam_is_kept(slope):
    dem = valley(slope)
    pool = put(dem, box(-15, 15, 15, 45), 500.2)
    hillside = put(dem, box(115, 135, 30, 60), 506.0)
    mask, note = st.pick_water_body(dem, [pool, hillside], CELL, RC, H)
    assert mask is pool and note.startswith("check the reservoir") and "others near the dam: pool 1660.1 ft" in note, note


def test_a_nearly_empty_reservoir_is_kept_against_a_pond_over_the_ridge():
    dem = valley()
    pool = put(dem, box(-15, 15, 15, 45), 500.4)
    dem[box(100, 120, 12, 200)] = 511.0             # a ridge, and a pond behind it
    pond = put(dem, box(120, 150, 30, 60), 506.0)
    mask, note = st.pick_water_body(dem, [pool, pond], CELL, RC, H)
    assert mask is pool and "others near the dam: pool 1660.1 ft" in note, note


def test_the_only_pond_is_kept_with_a_note():
    dem = valley()
    pond = put(dem, box(-15, 15, -50, -20), 499.5)
    mask, note = st.pick_water_body(dem, [pond], CELL, RC, H)
    assert mask is pond and "may be below it; it is the only one found" in note, note
    nodata = put(dem, box(-60, 60, 25, 300), np.nan)
    mask, note = st.pick_water_body(dem, [pond, nodata], CELL, RC, H)
    assert mask is pond and "others near the dam: no terrain level" in note, note


def test_no_height_keeps_the_nearest():
    dem = valley(pool=507.0)
    lake = (Y > 25) & (dem == 507.0)
    pond = put(dem, box(-15, 15, -50, -20), 499.5)
    for height in (None, 0.0, float("nan")):
        mask, note = st.pick_water_body(dem, [pond, lake], CELL, RC, height)
        assert mask is pond and note.startswith("no dam height"), note
        assert st.pick_water_body(dem, [lake], CELL, RC, height)[1] == ""


@pytest.mark.parametrize("fill", [np.nan, -9999.0])
def test_a_no_data_reservoir_is_not_swapped_for_the_next_pond(fill):
    dem = valley(pool=507.0)
    lake = put(dem, box(-60, 60, 25, 300), fill)
    pond = put(dem, box(-15, 15, -50, -20), 499.5)
    with pytest.raises(LookupError, match="^the terrain under the nearest water body is no-data"):
        st.pick_water_body(dem, [lake, pond], CELL, RC, H)
