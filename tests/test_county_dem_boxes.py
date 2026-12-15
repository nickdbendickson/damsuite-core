"""H12: county DEM download extents come from nd_counties.geojson.

Ported from DamSafety_Screening/tests/test_county_dem_boxes.py. No network
and no QGIS. The old hand-typed McLean numbers stay the plugin's.
"""
import os

from damsuite_core.screening import dem_download as dd
from damsuite_core.screening.science import nd_counties

# The old hand-typed McLean box (west, south, east, north). It ended ~0.74 deg (~34 mi) east of
# the real western county line, leaving the whole western strip of the county without terrain.
OLD_HANDTYPED_MCLEAN = (-101.65, 47.25, -100.35, 48.05)


def _area(box):
    w, s, e, n = box
    return (e - w) * (n - s)


def test_every_county_box_contains_its_outline():
    names = nd_counties.names()
    assert len(names) == 53, names
    bad = []
    for name in names:
        box = dd.COUNTIES.get(name)
        assert box is not None and len(box) == 4, (name, box)
        w, s, e, n = box
        ow, os_, oe, on = nd_counties.box([name], 0.0)
        if not (w <= ow and s <= os_ and e >= oe and n >= on):
            bad.append((name, box, (ow, os_, oe, on)))
    assert not bad, "download box does not cover the county outline: {}".format(bad)


def test_mclean_covers_previously_missing_west_strip():
    box = dd.COUNTIES["McLean"]
    w, s, e, n = box
    ow, os_, oe, on = nd_counties.box(["McLean"], 0.0)
    assert w <= ow and s <= os_ and e >= oe and n >= on, (box, (ow, os_, oe, on))
    assert w < OLD_HANDTYPED_MCLEAN[0], (w, OLD_HANDTYPED_MCLEAN[0])
    assert _area(box) >= _area(OLD_HANDTYPED_MCLEAN), (_area(box), _area(OLD_HANDTYPED_MCLEAN))


def test_state_covers_every_county():
    w, s, e, n = dd.STATE
    for name in nd_counties.names():
        ow, os_, oe, on = nd_counties.box([name], 0.0)
        assert w <= ow and s <= os_ and e >= oe and n >= on, (name, dd.STATE, (ow, os_, oe, on))


def test_public_shapes_unchanged():
    assert dd.county_names() == sorted(dd.COUNTIES)
    for name, box in dd.COUNTIES.items():
        assert len(box) == 4, (name, box)
        w, s, e, n = box
        assert w < e and s < n, (name, box)
    assert len(dd.STATE) == 4
    feats = dd.county_features()
    assert len(feats) == 53 and all(len(ring) == 5 for _name, ring in feats)


def test_county_outline_ships_beside_the_module():
    here = os.path.dirname(nd_counties.__file__)
    assert os.path.isfile(os.path.join(here, "nd_counties.geojson"))
    assert os.path.isfile(os.path.join(here, "nd_outline_5070.json"))
