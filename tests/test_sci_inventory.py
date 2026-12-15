"""Inventory standardisation. The synthetic half of DamSafety_Screening/tests/test_inventory.py.

The real DWR dBase file is not in this repo, so that half is not ported.
"""
from damsuite_core.screening.science import inventory as inv


def test_standardize_status_size_and_shared_volume():
    fld = dict(inv.DWR_DEFAULTS)
    rec = {
        "structure_": 12345.0, "dam_name": " Test Dam ", "max_dam_he": 20.0, "normal_vol": 100.0,
        "max_pool_v": 0.0, "normal_are": 10.0, "hazard_cla": "Significant", "status": "Intact",
        "national_i": "nd00123", "dam_length": 0.0,
    }
    got = inv.standardize(rec.get, fld)
    assert got["id"] == "12345" and got["name"] == "Test Dam" and got["nidref"] == "ND00123"
    assert abs(got["h"] - 6.096) < 1e-9 and abs(got["ns"] - 123348.18375) < 1e-6
    assert got["ms"] is None and got["len"] is None
    assert inv.standardize(rec.get, fld, metric=True)["h"] == 20.0
    assert inv.status_ok("Intact", inv.parse_status_list("Intact"))
    assert not inv.status_ok("Breached", inv.parse_status_list("intact, Under Construction"))
    assert inv.status_ok("anything", inv.parse_status_list(""))
    ft, af = inv.FT_M, inv.AF_M3
    assert inv.size_skip(5 * ft, 10 * af, 15, 15)
    assert not inv.size_skip(5 * ft, None, 15, 15)
    assert not inv.size_skip(30 * ft, 10 * af, 15, 15)
    assert not inv.size_skip(5 * ft, 10 * af, 0, 0)
    assert inv.shared_volume_flags([1e6, 1e6, 5e5, None, 100.0, 100.0]) == [
        True, True, False, False, False, False]


def test_resolve_fields_falls_back_to_an_alias_the_layer_has():
    names = ["structure_id", "dam_name", "max_dam_height", "normal_area", "max_pool_area"]
    chosen, notes = inv.resolve_fields(
        {"ID": "structure_", "NAME": "dam_name", "SA": "normal_are", "MA": None},
        names, inv.DWR_ALIASES, "DWR")
    assert chosen["ID"] == "structure_id"
    assert chosen["SA"] == "normal_area"
    assert chosen["MA"] == "max_pool_area"
    assert "ID" in notes and "SA" in notes
    assert inv.is_max_pool_area("max_pool_area")
    assert not inv.is_max_pool_area("normal_area")
