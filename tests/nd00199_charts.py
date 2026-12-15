"""ND00199 stand-in for Hazard stage 2. No flood model and no PNG.

The points are stage 1's habitable chart points (``nd00199_hazard.build``).
Each plotted point gets the ACER TM-11 zone ``charts.zone`` returns for
its chart kind, depth and velocity. Published classes stay as published.
This stand-in does not reproduce them.
"""

import json
import os
import sys

_TESTS = os.path.dirname(os.path.abspath(__file__))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import nd00199_hazard as stage1  # noqa: E402

from damsuite_core.hazard.charts import (  # noqa: E402
    PLOTTING_LEFT_OUT, SAMPLING_PEAK, chart, zone_csv,
)

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE_DIR = os.path.join(HERE, "fixtures", "nd00199")
GOLDEN_PATH = os.path.join(FIXTURE_DIR, "hazard_charts.json")

# The commit these rules were copied from. The chart files are unchanged
# between this and the commit stage 1 cited.
DWR_COMMIT = "7e7a1cc0d270059fed43919092762d06028b4fb9"
STAGE1_COMMIT = stage1.DWR_COMMIT

# Title meta. The source string says this is not either published run.
META = {
    "dam_id": "ND00199",
    "dam_name": "Absaraka stand-in (not a flood result)",
    "source": "5 by 5 plugin receptor, not Mac Boann and not PC LISFLOOD-FP",
    "run_date": None,
    "sampling": SAMPLING_PEAK,
}


def _point_row(p):
    return {
        "id": p["id"],
        "acer_type": p.get("acer_type") or "",
        "chart": p["chart"],
        "role": p["role"],
        "depth_ft": p["depth_ft"],
        "velocity_fps": p["velocity_fps"],
        "zone": p["zone"],
        "zone_csv": zone_csv(p["zone"]),
        "trace_depth": bool(p["trace_depth"]),
    }


def _counts_plain(counts):
    """JSON-ready copy of the summary counts. Keys stay the plugin's."""
    by_chart = {}
    for kind, zones in counts["by_chart"].items():
        by_chart[kind] = {k: zones[k] for k in ("high", "judgment", "low")}
    return {
        "high": counts["high"],
        "judgment": counts["judgment"],
        "low": counts["low"],
        "total": counts["total"],
        "by_chart": by_chart,
        "911": counts["911"],
        "reviewed_habitable": counts["reviewed_habitable"],
        "trace": counts["trace"],
    }


def canonical_document(structs):
    got = chart(structs, meta=META)
    points = [_point_row(p) for p in got["points"]]
    plotted = {p["id"] for p in points}
    no_zone = []
    for rec in structs:
        sid = "" if rec.get("id") is None else str(rec.get("id"))
        if sid not in plotted:
            no_zone.append({"id": sid, "zone": None})
    ref = stage1.REFERENCE
    text = got["text"]
    return {
        "dam_id": "ND00199",
        "stand_in": True,
        "dwr_commit": DWR_COMMIT,
        "stage1_commit": STAGE1_COMMIT,
        "files_unchanged_since_stage1_commit": True,
        "plotting": PLOTTING_LEFT_OUT,
        "reference": ref,
        "second_dam": {
            "id": "FIND-3BCA9743",
            "published": "High by structures",
            "pinned_zones": None,
            "why": (
                "docs/reference-case.md names this dam from Step 3 on. Its "
                "structure layer is still not in this repo. Stage 2 does not "
                "invent per-structure zones for it. It stays High by structures, "
                "and it is still missing."
            ),
        },
        "side_by_side": [
            {
                "run": "Mac Boann, 1 m cells",
                "published_class": ref["mac_boann_class"],
                "published_habitable_wet": ref["mac_boann_habitable_wet"],
                "this_stage": "not reproduced",
                "absorbed": False,
            },
            {
                "run": "PC LISFLOOD-FP",
                "published_class": ref["pc_lisflood_class"],
                "published_lij": ref["pc_lisflood_lij"],
                "published_habitable_wet": ref["pc_lisflood_habitable_wet"],
                "this_stage": "not reproduced",
                "absorbed": False,
            },
            {
                "run": "FIND-3BCA9743",
                "published_class": "High by structures",
                "this_stage": "no per-structure zones; structure layer still missing",
                "absorbed": False,
            },
        ],
        "findings": {
            "published_class": {
                "absorbed": False,
                "stand_in_summary": text,
                "stand_in_high": got["counts"]["high"],
                "stand_in_judgment": got["counts"]["judgment"],
                "stand_in_low": got["counts"]["low"],
                "published_mac_boann_class": ref["mac_boann_class"],
                "published_mac_boann_habitable_wet": ref["mac_boann_habitable_wet"],
                "published_pc_lisflood_class": ref["pc_lisflood_class"],
                "published_pc_lisflood_lij": ref["pc_lisflood_lij"],
                "published_pc_lisflood_habitable_wet": ref["pc_lisflood_habitable_wet"],
                "why": (
                    "The stand-in is the plugin's 5 by 5 receptor, not the "
                    "Absaraka flood. Mac Boann stays Significant and PC "
                    "LISFLOOD-FP stays High. This summary is not a new baseline."
                ),
            },
            "habitable_wet_count": {
                "absorbed": False,
                "stand_in_chart_points": got["counts"]["total"],
                "published_mac_boann": ref["mac_boann_habitable_wet"],
                "published_pc_lisflood_fp": ref["pc_lisflood_habitable_wet"],
                "why": (
                    "The stand-in chart-point count is neither published wet "
                    "count. absorbed is false, as in the stage 1 golden."
                ),
            },
            "second_dam_zones": {
                "absorbed": False,
                "id": "FIND-3BCA9743",
                "published": "High by structures",
                "pinned_zones": None,
                "why": (
                    "No structure layer for this dam is in the repo. No "
                    "per-structure zone was assigned."
                ),
            },
        },
        "summary": {
            "text": text,
            "note": got["note"],
            "title": list(got["title"]),
            "counts": _counts_plain(got["counts"]),
            "left_out": got["left_out"],
        },
        "points": points,
        "no_zone": no_zone,
        "provenance": PROVENANCE,
    }


PROVENANCE = {
    "where": (
        "DWR_Plugins {} DamSafety_Core/damsuite/tm11_curves.py lines 1-326 "
        "(zone table and zone()); DamSafety_Hazard/dvchart.py lines 53-57, "
        "60, 69-71, 296-305, 459-472, 504-555, 559-593 (chart kind, the zone "
        "on each point, the summary). constants.py lines 207-212 (REG_05 "
        "zone names). Unchanged since {} (empty diff). The PNG, dvchart.py "
        "draw() lines 652-727, is not copied. Stage 1 points: "
        "tests/nd00199_hazard.py, the 5 by 5 receptor in "
        "test_nodata_receptors.py plus the habitable-only cases in "
        "test_dvchart.py."
    ).format(DWR_COMMIT, STAGE1_COMMIT),
    "nd00199-30m-911": (
        "Stage 1 neighbourhood peaks: depth 3 ft (east cell) and velocity "
        "4 ft/s (north cell), option C. acer_type Habitable, so the house "
        "chart (Fig. 5.1). zone('house', 3, 4) is judgment: at 4 ft/s the "
        "low boundary is 2.568 ft and the high boundary is 5.616 ft, and a "
        "depth on a boundary would take the higher zone. CSV cell MEDIUM. "
        "Not a dam class."
    ),
    "nd00199-30m-east-911": (
        "East cell, finite depth 3 ft and velocity 1 ft/s. House chart. "
        "zone('house', 3, 1) is judgment (low boundary 2.916 ft, high "
        "boundary 5.968 ft at 1 ft/s). CSV cell MEDIUM."
    ),
    "nd00199-30m-lot12": (
        "Same east cell, depth 3 ft and velocity 1 ft/s, acer_type Mobile "
        "home, so Fig. 5.2. zone('mobile', 3, 1) is high: the high boundary "
        "at 1 ft/s is 2.499 ft, and 3 ft is on the mobile depth axis. CSV "
        "cell high. This is the one high point in the stand-in summary. It "
        "is not the published PC LISFLOOD-FP class."
    ),
    "nd00199-30m-reviewed": (
        "NSI RES1 reviewed habitable, east cell, depth 3 ft and velocity "
        "1 ft/s. House on foundation. zone is judgment, same boundaries as "
        "the east 911 house. Role reviewed_habitable. The review string is "
        "still not a zone. CSV cell MEDIUM."
    ),
    "nd00199-15x25-911": (
        "15 m by 25 m neighbourhood, depth 3 ft and velocity 4 ft/s. House "
        "chart. zone is judgment, the same call as nd00199-30m-911. CSV "
        "cell MEDIUM."
    ),
    "nd00199-30m-footprint": (
        "30 m footprint whose only cell centre is the NoData centre, so the "
        "neighbourhood peaks are depth 3 ft and velocity 4 ft/s. House "
        "chart. zone is judgment. CSV cell MEDIUM."
    ),
    "no_zone": (
        "Dry points, unreviewed non-911 points, and the not-plotted 911 "
        "tower are not chart points. They have no zone. The stage 1 flags "
        "still do not carry a zone key."
    ),
    "published_classes": (
        "docs/reference-case.md: Mac Boann Significant, about 8-10 habitable "
        "structures wet; PC LISFLOOD-FP High, LIJ 21.3, 124 habitable "
        "structures wet. The stand-in summary is 1 high, 5 MEDIUM "
        "(judgment), 0 low on 6 points. That summary does not replace "
        "either class. findings.published_class.absorbed is false. "
        "findings.habitable_wet_count.absorbed is false."
    ),
    "second_dam": (
        "FIND-3BCA9743 stays High by structures. pinned_zones is null. "
        "The structure layer is still missing. findings.second_dam_zones."
        "absorbed is false."
    ),
}


def main():
    structs, _flags, _chart = stage1.build()
    doc = canonical_document(structs)
    text = json.dumps(doc, indent=2, sort_keys=True) + "\n"
    os.makedirs(FIXTURE_DIR, exist_ok=True)
    with open(GOLDEN_PATH, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote", GOLDEN_PATH)
    print(doc["summary"]["text"])
    for p in doc["points"]:
        print("{:24} {} {} d={} v={} csv={}".format(
            p["id"], p["chart"], p["zone"], p["depth_ft"], p["velocity_fps"], p["zone_csv"]))


if __name__ == "__main__":
    main()
