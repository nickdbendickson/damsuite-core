"""The hydrograph step's "these values for every dam" breach parameters (#46).

The pure checks always run; the step run needs GDAL (skipped without osgeo).
"""
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

from damsuite_core.screening.steps import hydrograph  # noqa: E402
from test_steps import _one, _osgeo, _write_vectors  # noqa: E402


def test_an_invert_of_zero_is_a_value_and_zero_is_not_given_for_the_rest():
    values = {"invert_m": 0.0, "bavg_m": 0.0, "tf_s": 0, "z": 2.0}
    assert hydrograph.asked_value(values, "invert_m", 2) == 0.0
    assert hydrograph.asked_value(values, "bavg_m", 2) is None
    assert hydrograph.asked_value(values, "tf_s", 2) is None
    assert hydrograph.asked_value(values, "z", 2) == 2.0
    assert hydrograph.asked_value({"invert_m": "0"}, "invert_m", 2) == 0.0
    assert hydrograph.asked_value({"invert_m": -12.5}, "invert_m", 2) == -12.5
    assert hydrograph.asked_value({"bavg_m": 40}, "bavg_m", 2) == 40.0
    # not given: the key is absent, None or "", or the source is not "values"
    assert hydrograph.asked_value({}, "invert_m", 2) is None
    assert hydrograph.asked_value({"invert_m": None}, "invert_m", 2) is None
    assert hydrograph.asked_value({"invert_m": ""}, "invert_m", 2) is None
    assert hydrograph.asked_value(values, "invert_m", 1) is None
    assert hydrograph.asked_value(values, "invert_m", 0) is None
    assert hydrograph.asked_value(None, "invert_m", 2) is None
    with pytest.raises(ValueError):
        hydrograph.asked_value({"invert_m": "sea level"}, "invert_m", 2)


def _dams(tmp_path):
    """One dam whose toe is at -3 m (pool 1, crest 5, height 8) and a 0-5 m storage curve."""
    dams = str(tmp_path / "3_dams_storage.gpkg")
    _write_vectors(dams, 5070, "point", [
        ("dam_id", "string"), ("est_pool_m", "real"), ("est_crest_m", "real"), ("height_m", "real"),
    ], [("POINT (100 100)", {"dam_id": "DWR-1", "est_pool_m": 1.0, "est_crest_m": 5.0, "height_m": 8.0})])
    curves = tmp_path / "curves"
    curves.mkdir()
    (curves / "curve_DWR-1.csv").write_text("elev_m,storage_m3\n1,0\n5,1000\n")
    return dams, str(curves)


def test_the_values_path_honours_a_breach_bottom_of_zero_like_the_fields_path(tmp_path):
    _osgeo()
    from damsuite_core.screening.steps import io
    dams, curves = _dams(tmp_path)
    base = {"dams": dams, "curves": curves}
    plain = hydrograph.run(dict(base), str(tmp_path / "plain"), 8)
    assert plain["n"] == 1
    toe = _one(io.read_layer(plain["out"]), "DWR-1")["base_m"]
    assert toe == pytest.approx(-3.0)
    # "these values for every dam": invert 0 ft = 0 m, 3 m above the toe
    values = hydrograph.run(dict(base, param_source=2, breach_values={"invert_m": 0.0}),
                            str(tmp_path / "values"), 8)
    row = _one(io.read_layer(values["out"]), "DWR-1")
    assert row["base_m"] == pytest.approx(0.0)
    assert "breach bottom from user: 0.00 m" in row["brch_notes"]
    assert any("values: value 0 ft" in line for line in values["log"])
    # the same 0 as a field of the dams layer gives the same breach bottom
    fields_dams = str(tmp_path / "fields.gpkg")
    _write_vectors(fields_dams, 5070, "point", [
        ("dam_id", "string"), ("est_pool_m", "real"), ("est_crest_m", "real"), ("height_m", "real"),
        ("inv_ft", "real"),
    ], [("POINT (100 100)", {"dam_id": "DWR-1", "est_pool_m": 1.0, "est_crest_m": 5.0, "height_m": 8.0,
                             "inv_ft": 0.0})])
    fields = hydrograph.run({"dams": fields_dams, "curves": curves, "param_source": 1,
                             "breach_fields": {"invert_m": "inv_ft"}}, str(tmp_path / "fields"), 8)
    assert _one(io.read_layer(fields["out"]), "DWR-1")["base_m"] == pytest.approx(0.0)
    # a value that is not a number is reported and ignored, not a crash
    bad = hydrograph.run(dict(base, param_source=2, breach_values={"invert_m": "sea level"}),
                         str(tmp_path / "bad"), 8)
    assert any("is not a number; ignored" in line for line in bad["log"])
    assert _one(io.read_layer(bad["out"]), "DWR-1")["base_m"] == pytest.approx(-3.0)
