"""The road traffic-count join: of two lines equally near a road (the same line in two yearly files)
the newer year wins, then the higher count, whatever order the files are read in."""

from damsuite_core.screening.damsuite import suitegpkg
from damsuite_core.screening.science import aadt_join as aj, road_aadt as ra

ROAD = [[(0.0, 0.0), (400.0, 0.0)]]


def _line(aadt, year, y=3.0, name=""):
    return {"kind": "line", "parts": [[(-50.0, y), (450.0, y)]], "aadt": aadt, "year": year,
            "name": name, "source": "HPMS_ND_{}.gpkg (AADT)".format(year)}


def _both(monkeypatch, feats):
    """The count aadt_join.match and road_aadt.Join give, from either file order."""
    got = set()
    for order in (feats, feats[::-1]):
        got.add(aj.match(ROAD, order)["aadt"])
        monkeypatch.setattr(aj, "read_layers", lambda paths, *a, order=order: order)
        got.add(ra.Join(["counts.gpkg"]).match(ROAD, name="MAIN ST")["aadt"])
    return got


def test_equally_near_lines_take_the_newer_year(monkeypatch):
    assert _both(monkeypatch, [_line(1900.0, 2023), _line(2100.0, 2024)]) == {2100.0}
    assert _both(monkeypatch, [_line(2100.0, 2023), _line(1900.0, 2024)]) == {1900.0}
    # named as the road: the older count of the same line is still superseded
    assert _both(monkeypatch, [_line(2100.0, 2023, name="MAINST"), _line(1900.0, 2024, name="MAINST")]) == {1900.0}
    # digitized the other way round or off by rounding: still the same line
    back = _line(2100.0, 2024, y=3.0000001)
    back["parts"] = [back["parts"][0][::-1]]
    assert _both(monkeypatch, [_line(1900.0, 2023), back]) == {2100.0}


def test_equally_near_lines_of_one_year_take_the_higher_count(monkeypatch):
    assert _both(monkeypatch, [_line(1900.0, 2024), _line(2100.0, 2024)]) == {2100.0}
    assert _both(monkeypatch, [_line(300.0, None), _line(400.0, None)]) == {400.0}


def test_the_year_is_read_from_every_hpms_file(tmp_path):
    """FHWA names the year year_record (2020, 2022), datayear (2023) or data_year (2024)."""
    paths = []
    for field, year, aadt in (("year_record", 2022, 2534.0), ("datayear", 2023, 1415.0), ("data_year", 2024, 1300.0)):
        paths.append(str(tmp_path / "HPMS_ND_{}.gpkg".format(year)))
        w = suitegpkg.GpkgWriter(paths[-1])
        w.layer("hpms", "LINESTRING", [("aadt", "real"), (field, "int")], 5070).add(
            {"type": "LineString", "coordinates": [[-50.0, 3.0], [450.0, 3.0]]}, {"aadt": aadt, field: year})
        w.close()
    assert [t["year"] for t in aj.read_layers(paths)] == [2022, 2023, 2024]
    for some, want in ((paths[:2], 1415.0), (paths, 1300.0)):
        assert ra.Join(some).match(ROAD)["aadt"] == want


def test_a_nearer_line_still_wins_over_a_newer_one():
    assert aj.match(ROAD, [_line(300.0, 2023, y=2.0), _line(400.0, 2024)])["aadt"] == 300.0


def test_a_station_on_a_line_of_two_yearly_files_is_on_the_road(monkeypatch):
    """The line nearest the station is the one the road takes, not its older twin."""
    station = {"kind": "point", "parts": [(200.0, 1.0)], "aadt": 5000.0, "year": 2025, "name": "", "source": "nddot"}
    for order in ([_line(300.0, 2023), _line(400.0, 2024), station], [_line(400.0, 2024), _line(300.0, 2023), station]):
        monkeypatch.setattr(aj, "read_layers", lambda paths, *a, order=order: order)
        assert ra.Join(["counts.gpkg"]).match(ROAD)["aadt"] == 5000.0


def test_a_named_line_farther_off_still_counts(monkeypatch):
    """A line named as the road that is not the nearest still raises it (9TH ST E)."""
    feats = [_line(1394.0, 2024, y=1.0), _line(22966.0, 2024, y=5.0, name="MAINST")]
    monkeypatch.setattr(aj, "read_layers", lambda paths, *a: feats)
    assert ra.Join(["counts.gpkg"]).match(ROAD, name="MAIN ST")["aadt"] == 22966.0
