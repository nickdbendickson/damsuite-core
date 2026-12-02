"""Review files that disagree. The compare does not write."""

import json
import os

from damsuite_core.review.compare import conflicts, read_csv, read_json
from damsuite_core.review.record import record_format


def test_yes_and_no_for_the_same_structure_is_a_conflict(tmp_path):
    csv_path = tmp_path / "Structure_Review_Decisions.csv"
    csv_path.write_text(
        "Struct_ID,Category,Note\nS1,habitable,house\nS2,not habitable,\n",
        encoding="utf-8",
    )
    json_path = tmp_path / "habitable_review.json"
    json_path.write_text(json.dumps({
        "schema": "dwr-habitable-review-v1",
        "reviews": {
            "S1": {"reviewed_habitable": "no"},
            "S2": {"reviewed_habitable": "no"},
        },
    }), encoding="utf-8")
    before = {p: os.path.getmtime(p) for p in (csv_path, json_path)}
    found = conflicts(read_csv(str(csv_path)), read_json(str(json_path)))
    assert found == [{"id": "S1", "csv": "yes", "json": "no"}]
    after = {p: os.path.getmtime(p) for p in (csv_path, json_path)}
    assert before == after


def test_record_layouts_stay_distinct(tmp_path):
    (tmp_path / "dam.json").write_text(
        json.dumps({"format": "nd_dam_suite/dam_record"}), encoding="utf-8")
    assert record_format(str(tmp_path)) == "nd"
    (tmp_path / "dam.json").write_text(
        json.dumps({"format": "damit/dam_record"}), encoding="utf-8")
    assert record_format(str(tmp_path)) == "damit"
