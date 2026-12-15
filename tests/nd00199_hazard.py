"""ND00199 stand-in for Hazard stage 1. No flood model and no QGIS.

The 1 m depth and velocity grids for Absaraka are not in this repo, and this
test does not run one. The grids below are the synthetic 5 by 5 receptor in
``DamSafety_Hazard/tests/test_nodata_receptors.py`` (``_hole_arrays``,
``_xy``, ``_tif``), the case that pins the 20 m NoData rule. Structure
attributes are the same feature fields that test builds (9250 56TH,
Place_Type Residence) plus the habitable-only cases in
``DamSafety_Hazard/tests/test_dvchart.py``.

Published wet counts stay in ``REFERENCE``. They are not these flags.
"""

import json
import os

import numpy as np

from damsuite_core.hazard.structures import (
    evaluate_structures, habitable_only, make_structure, structure_flags,
)

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE_DIR = os.path.join(HERE, "fixtures", "nd00199")
GOLDEN_PATH = os.path.join(FIXTURE_DIR, "hazard_structures.json")

# test_nodata_receptors.py
X0, Y0 = 100000.0, 2600000.0
NODATA = -9999.0
# The plugin test calls evaluate_structures with these, not the 20 ft / 5 ft defaults.
POINT_RADIUS_FT = 1.0
EDGE_FT = 0.0

# docs/reference-case.md. Not computed by this stand-in.
REFERENCE = {
    "dam_id": "ND00199",
    "dwr_id": "DWR-2801",
    "name": "Absaraka",
    "mac_boann_class": "Significant",
    "mac_boann_habitable_wet": "about 8-10",
    "pc_lisflood_class": "High",
    "pc_lisflood_lij": 21.3,
    "pc_lisflood_habitable_wet": 124,
}

DWR_COMMIT = "105f50917f41e302b886ae041c239fd49ad04943"

RESIDENCE = {
    "Add_Number": 9250, "St_Name": "56TH", "Placement": "Unknown", "Place_Type": "Residence",
}
LOT = {
    "Add_Number": 12, "St_Name": "56TH", "Placement": "Unknown",
    "Place_Type": "Residence", "Unit": "Lot 12",
}
TOWER = {
    "Add_Number": 100, "St_Name": "MAIN", "Placement": "Unknown",
    "Place_Type": "unknown", "Notes": "cell tower",
}


def hole_arrays(dry_centre=False, all_nodata=False):
    """test_nodata_receptors.py ``_hole_arrays``."""
    dep = np.zeros((5, 5), np.float64)
    vel = np.full((5, 5), 0.5, np.float64)
    if all_nodata:
        dep[:] = NODATA
    else:
        if not dry_centre:
            dep[2, 2] = NODATA
        dep[2, 3], vel[2, 3] = 3.0, 1.0
        dep[1, 2], vel[1, 2] = 2.0, 4.0
    return dep, vel


def geotransform(cell_x, cell_y, rows=5):
    """test_nodata_receptors.py ``_tif`` geotransform. North-up."""
    return (X0, float(cell_x), 0.0, Y0 + rows * float(cell_y), 0.0, -float(cell_y))


def cell_centre(cell_x, cell_y, col, row, rows=5):
    """Centre of one cell. ``_xy`` is col=2, row=2."""
    ytop = Y0 + rows * float(cell_y)
    return X0 + (col + 0.5) * float(cell_x), ytop - (row + 0.5) * float(cell_y)


def footprint_ring(x, y, half):
    """Axis-aligned square. The plugin test uses half = 0.2 * cell."""
    return [(x - half, y - half), (x + half, y - half),
            (x + half, y + half), (x - half, y + half)]


def _residence(struct_id, x, y, **extra):
    return make_structure(struct_id, x, y, [("NDGISHUB", RESIDENCE)], **extra)


def build():
    """Every stand-in structure, sampled on its own copy of the plugin grid."""
    groups = []

    def add(name, cell_x, cell_y, structs, dry_centre=False, all_nodata=False):
        dep, vel = hole_arrays(dry_centre=dry_centre, all_nodata=all_nodata)
        gt = geotransform(cell_x, cell_y)
        evaluate_structures(structs, dep, vel, gt=gt, nodata=NODATA,
                            point_radius_ft=POINT_RADIUS_FT, edge_ft=EDGE_FT)
        groups.append({"scenario": name, "structs": structs})

    x, y = cell_centre(10, 10, 2, 2)
    add("10m", 10, 10, [_residence("nd00199-10m-911", x, y)])

    x, y = cell_centre(20, 20, 2, 2)
    add("20m", 20, 20, [_residence("nd00199-20m-911", x, y)])

    x, y = cell_centre(30, 30, 2, 2)
    xe, ye = cell_centre(30, 30, 3, 2)
    centre = [_residence("nd00199-30m-911", x, y)]
    east = [_residence("nd00199-30m-east-911", xe, ye)]
    east.append(make_structure("nd00199-30m-lot12", xe, ye, [("NDGISHUB", LOT)]))
    east.append(make_structure(
        "nd00199-30m-nsi", xe, ye, [("NSI", {"occtype": "RES1", "bldgtype": "W"})]))
    east.append(make_structure(
        "nd00199-30m-fema", xe, ye,
        [("FEMA_STRUCTURES", {"occ_cls": "Residential", "prim_occ": "Single Family Dwelling"})]))
    east.append(make_structure(
        "nd00199-30m-barn", xe, ye, [("OSM", {"building": "barn"})]))
    reviewed = make_structure(
        "nd00199-30m-reviewed", xe, ye, [("NSI", {"occtype": "RES1"})])
    # After interpret, as the Review column the chart reads
    # (test_dvchart.py: reviewed="pierred 2026-11-12 (category: Dwelling)").
    reviewed["reviewed"] = "pierred 2026-11-12 (category: Dwelling)"
    east.append(reviewed)
    tower = make_structure(
        "nd00199-30m-tower", xe, ye, [("NDGISHUB", TOWER)], lone_address=True)
    east.append(tower)
    add("30m", 30, 30, centre + east)

    x, y = cell_centre(30, 30, 2, 2)
    single = make_structure(
        "nd00199-30m-singlewide", x, y, [("OSM", {"building": "yes"})],
        footprint=True, dims_ft=(16.0, 70.0))
    add("30m-finite0", 30, 30, [
        _residence("nd00199-30m-finite0", x, y),
        single,
    ], dry_centre=True)

    x, y = cell_centre(30, 30, 2, 2)
    add("30m-nowet", 30, 30, [_residence("nd00199-30m-nowet", x, y)], all_nodata=True)

    x, y = cell_centre(15, 25, 2, 2)
    add("15x25", 15, 25, [_residence("nd00199-15x25-911", x, y)])

    x, y = cell_centre(15, 20, 2, 2)
    add("15x20", 15, 20, [_residence("nd00199-15x20-911", x, y)])

    x, y = cell_centre(30, 30, 2, 2)
    half = 0.2 * 30.0
    foot = _residence(
        "nd00199-30m-footprint", x, y, footprint=True, ring=footprint_ring(x, y, half))
    add("30m-footprint", 30, 30, [foot])

    structs = [s for g in groups for s in g["structs"]]
    flags = [structure_flags(s) for s in structs]
    chart = habitable_only(structs)
    return structs, flags, chart


def canonical_document(flags, chart):
    plotted = sorted(p["id"] for p in chart["points"])
    wet = sum(1 for f in flags if f["chart_role"] in ("911", "reviewed_habitable"))
    return {
        "dam_id": "ND00199",
        "stand_in": True,
        "dwr_commit": DWR_COMMIT,
        "call": {
            "point_radius_ft": POINT_RADIUS_FT,
            "edge_ft": EDGE_FT,
            "nodata": NODATA,
            "note": "test_nodata_receptors.py _run passes point_radius_ft=1 and edge_ft=0",
        },
        "reference": REFERENCE,
        "second_dam": {
            "id": "FIND-3BCA9743",
            "published": "High by structures",
            "pinned_flags": None,
            "why": (
                "docs/reference-case.md names this dam from Step 3 on. Its "
                "structure layer is not in this repo, and stage 1 does not "
                "assign a class. No flags were invented for it."
            ),
        },
        "findings": {
            "habitable_wet_count": {
                "stand_in_chart_points": wet,
                "published_mac_boann": REFERENCE["mac_boann_habitable_wet"],
                "published_pc_lisflood_fp": REFERENCE["pc_lisflood_habitable_wet"],
                "absorbed": False,
                "why": (
                    "The stand-in is the plugin's 5 by 5 receptor, not the Absaraka "
                    "flood. The published counts stay here. They are not a new baseline."
                ),
            }
        },
        "chart": {
            "plotted_ids": plotted,
            "left_out": chart["left_out"],
        },
        "structures": flags,
        "provenance": PROVENANCE,
    }


PROVENANCE = {
    "where": (
        "DWR_Plugins {} DamSafety_Core/damsuite/nodata_sample.py lines 1-237; "
        "DamSafety_Hazard/structures.py evaluate_structures lines 2946-3226, "
        "_interpret lines 1916-2299, structures_to_layer lines 3745-3751; "
        "DamSafety_Hazard/dvchart.py lines 127-338 and 436-501 (zone not copied); "
        "DamSafety_Hazard/tests/test_nodata_receptors.py; "
        "DamSafety_Hazard/tests/test_dvchart.py; "
        "DamSafety_Core/tests/test_nodata_sample.py."
    ).format(DWR_COMMIT),
    "grid": (
        "Each scenario is _hole_arrays / _xy / _tif from test_nodata_receptors.py: "
        "a 5 by 5 grid, NoData at the centre cell (row 2, col 2) unless noted, "
        "depth 3 ft and velocity 1 ft/s on the east cell, depth 2 ft and velocity "
        "4 ft/s on the north cell, 0.5 ft/s elsewhere. Depth values are already "
        "in feet, as that test's rasters are. This is not a breach simulation."
    ),
    "nd00199-10m-911": (
        "test_10m_and_20m_score_dry_and_are_flagged, cell 10 m. Centre NoData with "
        "a wet neighbour. sampling centre_nodata_dry, nodata_flag nodata_dry_review, "
        "max_depth left unset (the test allows None or 0; evaluate_structures does "
        "not copy resolve_nodata's depth 0 onto the record). 911 Place_Type "
        "Residence, the attributes _point_house sets. Habitable Yes. Chart role "
        "dry because max_depth is unset. Listed anyway: structures_to_layer keeps "
        "nodata_dry_review."
    ),
    "nd00199-20m-911": (
        "Same test, cell 20 m. neighbourhood_from_cell is strictly greater than "
        "20, so 20 m stays centre_nodata_dry / nodata_dry_review. cell_m 20."
    ),
    "nd00199-30m-911": (
        "test_30m_uses_neighbourhood_option_c. Cell 30 m. sampling neighbourhood, "
        "nodata_flag nodata_neighbourhood, max_depth 3 (east cell), max_vel 4 "
        "(north cell): option C, the peaks come from different cells. Chart role "
        "911. nodata_sample.py peak_wet_cells lines 133-156."
    ),
    "nd00199-30m-finite0": (
        "test_finite_zero_is_not_filled. Centre cell is 0, not NoData, on a 30 m "
        "grid. nodata_flag is null. max_depth stays unset. Not listed."
    ),
    "nd00199-30m-nowet": (
        "resolve_nodata with no wet neighbour (test_nodata_sample.py "
        "test_resolve_no_wet_neighbour_is_dry_and_unflagged). The whole grid is "
        "NoData. Flag stays null. sampling is the coarse-centre label because "
        "the record's sampling string was still empty. Not listed."
    ),
    "nd00199-15x25-911": (
        "test_nonsquare_uses_larger_side, 15 m by 25 m. Larger side 25 m is "
        "coarser than 20 m, so neighbourhood, depth 3, velocity 4."
    ),
    "nd00199-15x20-911": (
        "Same test, 15 m by 20 m. Larger side is 20 m, which is not greater "
        "than 20, so centre_nodata_dry / nodata_dry_review."
    ),
    "nd00199-30m-footprint": (
        "test_footprint_all_nodata_at_30m. Square half-width 0.2 * 30 m around "
        "the centre, edge_ft 0. The only cell centre inside it is the NoData "
        "centre, so the 30 m neighbourhood path is the same as the point: "
        "depth 3, velocity 4."
    ),
    "nd00199-30m-east-911": (
        "The east cell of the 30 m hole (depth 3, velocity 1), finite, so the "
        "20 m rule does not run. sampling is the area label. A 1 ft point "
        "radius does not reach the north cell, so max_vel is 1, not 4. Chart "
        "role 911. Same 911 attributes as _point_house."
    ),
    "nd00199-30m-lot12": (
        "_interpret mobile lot-unit rule, structures.py lines 2139-2148 and "
        "2162. Unit 'Lot 12' on a 911 residence. acer_type Mobile home, "
        "mobile_rule park_lot. Still a 911 point, so chart role 911."
    ),
    "nd00199-30m-nsi": (
        "test_dvchart.py id 2: NSI RES1, habitable Yes, not a 911 point, not "
        "reviewed. Chart role unreviewed_non911. Automatic habitability is "
        "still Yes (classify is unchanged; dvchart.py lines 22-26). Listed on "
        "the structure layer. occtype RES1 is a dwelling, 3 persons."
    ),
    "nd00199-30m-fema": (
        "_interpret lines 1932-1938. FEMA occ_cls / prim_occ are the parcel's "
        "and are not habitability evidence (fema_parcel). No other source, so "
        "category Unverified, habitable Unverified. Chart role "
        "unreviewed_non911. The parcel text is not a second house."
    ),
    "nd00199-30m-barn": (
        "KW_NONHAB 'barn', structures.py lines 175-179 and 2002-2003. "
        "category Not habitable, habitable No. structures_to_layer drops it "
        "(listed false). The chart filter still counts a wet non-911 as "
        "unreviewed_non911; habitability_status does not read Habitable No "
        "until the record is a 911 point (dvchart.py lines 276-277)."
    ),
    "nd00199-30m-reviewed": (
        "test_dvchart.py id 3. NSI RES1 with reviewed set to "
        "'pierred 2026-11-12 (category: Dwelling)' after interpret, because "
        "interpret writes reviewed to '' (structures.py line 2281) and the "
        "chart reads the Review column afterwards. Chart role "
        "reviewed_habitable. This string is not an ACER zone."
    ),
    "nd00199-30m-tower": (
        "A 911 point with Notes 'cell tower' and lone_address set. "
        "_mark_parcel_sites lines 1235-1236 sets lone_address when the "
        "families are exactly {NDGISHUB} and outlines were loaded but none "
        "is within the snap distance. This stand-in sets that flag; it does "
        "not rebuild the inventory. _nondwelling_911 lines 964-982 then "
        "_interpret lines 2112-2115: category Unverified, not counted. Chart "
        "role not_plotted (test_dvchart.py id 5, a 911 point that is not Yes)."
    ),
    "nd00199-30m-singlewide": (
        "single_wide_outline / single_wide_shape, structures.py lines 284-317 "
        "and 2163-2184. OSM building=yes, footprint, dims 16 by 70 ft, on the "
        "finite-0 centre so it is dry. No keyword says house, so acer_type "
        "Mobile home and mobile_rule shape. Habitable Unverified. Chart role "
        "dry. Not a zone."
    ),
    "published_counts": (
        "docs/reference-case.md: Mac Boann about 8-10 habitable structures "
        "wet, PC LISFLOOD-FP 124 habitable structures wet, LIJ 21.3. The "
        "stand-in chart-point count is neither number. absorbed is false."
    ),
}


def main():
    _structs, flags, chart = build()
    doc = canonical_document(flags, chart)
    text = json.dumps(doc, indent=2, sort_keys=True) + "\n"
    os.makedirs(FIXTURE_DIR, exist_ok=True)
    with open(GOLDEN_PATH, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote", GOLDEN_PATH)
    print("chart points", doc["chart"]["plotted_ids"])
    print("left_out", doc["chart"]["left_out"])
    for f in flags:
        print("{:24} hab={:12} role={:20} flag={} d={} v={} listed={}".format(
            f["id"], f["habitable"], f["chart_role"], f["nodata_flag"],
            f["max_depth"], f["max_vel"], f["listed"]))


if __name__ == "__main__":
    main()
