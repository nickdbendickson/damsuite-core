"""gridutil.xy_to_rc uses floor, so a point in the north/west fringe is outside (#42)."""

from damsuite_core.screening.science import gridutil as gu

# GDAL geotransform: origin at (0, 1000), 10 m cells, 100 x 100.
GT = (0.0, 10.0, 0.0, 1000.0, 0.0, -10.0)
SHAPE = (100, 100)


def test_xy_to_rc_cell_centres_and_top_left_corner():
    assert gu.xy_to_rc(GT, 5.0, 995.0) == (0, 0)
    assert gu.xy_to_rc(GT, 0.0, 1000.0) == (0, 0)
    assert gu.xy_to_rc(GT, 55.0, 945.0) == (5, 5)
    assert gu.inside(SHAPE, *gu.xy_to_rc(GT, 5.0, 995.0))


def test_xy_to_rc_fractional_offsets_inside_a_cell():
    # Just inside the north and west edges of cell (0, 0).
    assert gu.xy_to_rc(GT, 0.1, 999.9) == (0, 0)
    # Just inside the south and east edges of cell (0, 0): those edges belong
    # to the next row / column under floor.
    assert gu.xy_to_rc(GT, 9.9, 990.1) == (0, 0)
    assert gu.xy_to_rc(GT, 10.0, 990.0) == (1, 1)


def test_xy_to_rc_north_and_west_fringe_is_outside():
    # int() truncates toward zero, so a fractional index in (-1, 0) became 0
    # and inside() accepted the point as row 0 / col 0.
    north = gu.xy_to_rc(GT, 50.0, 1005.0)          # half a cell north of y_top
    west = gu.xy_to_rc(GT, -5.0, 500.0)            # half a cell west of x_left
    both = gu.xy_to_rc(GT, -5.0, 1005.0)
    assert north == (-1, 5)
    assert west == (50, -1)
    assert both == (-1, -1)
    assert not gu.inside(SHAPE, *north)
    assert not gu.inside(SHAPE, *west)
    assert not gu.inside(SHAPE, *both)


def test_xy_to_rc_more_than_one_cell_outside_stays_negative():
    assert gu.xy_to_rc(GT, 50.0, 1015.0) == (-2, 5)   # 1.5 cells north
    assert gu.xy_to_rc(GT, -15.0, 500.0) == (50, -2)  # 1.5 cells west
    assert not gu.inside(SHAPE, *gu.xy_to_rc(GT, 50.0, 1015.0))
    assert not gu.inside(SHAPE, *gu.xy_to_rc(GT, -15.0, 500.0))


def test_xy_to_rc_south_and_east_outside_unchanged():
    south = gu.xy_to_rc(GT, 50.0, -5.0)
    east = gu.xy_to_rc(GT, 1005.0, 50.0)
    assert south[0] >= SHAPE[0]
    assert east[1] >= SHAPE[1]
    assert not gu.inside(SHAPE, *south)
    assert not gu.inside(SHAPE, *east)


def test_polyline_cells_skips_the_north_west_fringe():
    # A segment that never enters the grid must not pin samples to row 0 / col 0.
    assert gu.polyline_cells([(50.0, 1009.0), (50.0, 1001.0)], GT, SHAPE) == []
    assert gu.polyline_cells([(-9.0, 500.0), (-1.0, 500.0)], GT, SHAPE) == []
    # Crossing in from the north: the first kept cell is on the grid, not a
    # fringe sample truncated onto row 0.
    cells = gu.polyline_cells([(50.0, 1005.0), (50.0, 980.0)], GT, SHAPE)
    assert cells
    assert all(gu.inside(SHAPE, r, c) for r, c in cells)
    assert cells[0][0] == 0
    assert all(r >= 0 for r, _ in cells)
