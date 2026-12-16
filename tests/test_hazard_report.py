"""Hazard stage 7. Report text only. No map and no PDF."""

from damsuite_core.hazard.report import class_page, listed_structures, structure_lines
from damsuite_core.screening.science.nd_hazard import Settings, Structure, classify


def _record(**kwargs):
    base = {"id": 1, "habitable": "Yes", "outcome": "Wet", "zone": "low", "max_depth": 1.0}
    base.update(kwargs)
    return base


def test_who_is_listed_and_in_what_order():
    rows = listed_structures([
        _record(id=1, outcome="Not inundated", zone="high", max_depth=9),
        _record(id=2, habitable="No", zone="high", max_depth=8),
        _record(id=3, habitable="Unverified", zone="low", max_depth=7),
        _record(id=4, habitable="Unverified", zone="judgment", max_depth=2),
        _record(id=5, zone="high", max_depth=1),
        _record(id=6, zone="high", max_depth=4),
    ])
    assert [row["id"] for row in rows] == [6, 5, 4]
    assert structure_lines(rows)[0].startswith("6  high  4.0 ft")


def test_the_class_page_names_the_class():
    result = classify(
        [Structure("house", 3.0)],
        settings=Settings(lethality="depth_2ft"),
    )
    page = class_page(result, "ND00199")
    assert "ND00199" in page
    assert "HIGH" in page
    assert "PDF" not in page
