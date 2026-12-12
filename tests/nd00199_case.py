"""ND00199 (Absaraka / DWR-2801) screening case.

The QGIS-free science modules compute the golden outputs. The 1 m lidar
(about 10 GB) and the Screening 7b file ``curve_DWR-2801.csv`` are box data,
not files in this repo, so terrain-dependent steps run on the stand-in grid
built below. The stand-in is a few thousand cells. It is not a flood extent
and it does not replace a published baseline.

Published numbers live in ``REFERENCE`` and stay there when a module returns
a different value. ``findings()`` records the difference.

Regenerate the fixture after an intentional, reviewed change::

    PYTHONPATH=. python tests/nd00199_case.py
"""

import hashlib
import json
import math
import os

import numpy as np

from damsuite_core.screening.science import breach_dir as bd
from damsuite_core.screening.science import breach_hydro as bh
from damsuite_core.screening.science import domain as dm
from damsuite_core.screening.science import estimate as est
from damsuite_core.screening.science import reservoir as rv
from damsuite_core.screening.science import storage as st
from damsuite_core.screening.science import triage as tg
from damsuite_core.screening.science.gridutil import xy_to_rc

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE_DIR = os.path.join(HERE, "fixtures", "nd00199")
GOLDEN_PATH = os.path.join(FIXTURE_DIR, "golden.json")
HYDROGRAPH_PATH = os.path.join(FIXTURE_DIR, "hydrograph.csv")

# International mile. Twenty miles is far above the 1,500 m first clip, so a
# survey mile (1,609.347 m) would not change the domain pin.
MILE_M = 1609.344
# Acre, the figure storage.py uses when it reports a leak in acres.
AC_M2 = 4046.8564224

# Screening-record and Runner-baseline inputs. These are the published
# numbers. A module result that differs is a finding, not a new value here.
REFERENCE = {
    "dam_id": "ND00199",
    "dwr_id": "DWR-2801",
    "name": "Swan Buffalo Detention Dam 12",
    "also_called": "Absaraka",
    "recorded": "2026-12-12",
    "height_ft": 27.5,
    "dam_length_ft": 1700.0,
    "screening_storage_acft": 1615.496,
    "domain_storage_acft": 1615.5,
    "inventory_storage_rounded_acft": 1616.0,
    "runner_storage_m3": 1992690.0,
    "runner_peak_cfs": 25801.0,
    "runner_storage_exponent": 1.9,
    "navd88_top_of_dam_ft": 1071.09,
    "dem_top_of_dam_ft": 1069.1171681161313,
    "dem_top_of_dam_datum": "DEM",
    "normal_pool_area_ac": 111.643,
    "max_pool_area_ac": 154.5,
    "unguarded_dem_storage_acft": 28701.0,
    "crs_reference_case": "EPSG:26914",
    "crs_screening_record": "EPSG:5070",
    "lon": -97.3914888,
    "lat": 46.9830314,
    "dam_x_m": -106343.832,
    "dam_y_m": 2666591.505,
    "inflow_x_m": -106263.8,
    "inflow_y_m": 2666571.5,
    "reach_length_mi": 16.0,
    "reach_half_width_mi": 6.0,
    "reach_step_mi": 3.0,
    "max_extent_mi": 20.0,
    "screening_record_triage": "not run",
}

# Stand-in choices. They are inputs, so they are pinned too.
INPUTS = {
    "curve_steps": 20,
    "curve_exponent": REFERENCE["runner_storage_exponent"],
    "mode": "piping",
    "method": "F2008",
    "pool_below_crest_m": 2.5,
    # analyze_dam sets the bed to min(bed, pool - 0.1). This keeps that bed
    # on the toe so the power curve is not extended below its first point.
    "pool_above_toe_m": 0.1,
    "cell_m": 10.0,
    "grid_nx": 72,
    "grid_ny": 80,
    "ydam_m": 520.0,
    "x0_m": 90.0,
    "channel_x_m": 400.0,
    "pool_x0_m": 160.0,
    "pool_x1_m": 560.0,
    "pool_north_m": 760.0,
    "shore_m": 15.0,
    "triage_downstream_cells": 2,
    "envelope_n": 0.05,
    "envelope_half_width_m": 1500.0,
    "envelope_min_reach_m": 500.0,
    "envelope_volume_factor": 2.0,
    "crest_band_m": 6.0,
    "abutment_m": 20.0,
    "valley_slope": 0.003,
    "channel_depth_m": 2.5,
    "channel_sigma_m": 30.0,
    "upland_above_crest_m": 5.0,
    "toe_below_pool_m": 1.0,
}


def _r(value, places):
    return round(float(value), places)


def _crest_m():
    return REFERENCE["dem_top_of_dam_ft"] * st.FT_M


def _height_m():
    return REFERENCE["height_ft"] * st.FT_M


def _storage_m3():
    return REFERENCE["screening_storage_acft"] * bh.AF_M3


def _crest_length_m():
    return REFERENCE["dam_length_ft"] * st.FT_M


def _power_curve(vmax, steps, exponent):
    """V = Vmax * (h / H) ** exponent from the toe to the DEM top of dam."""
    crest = _crest_m()
    height = _height_m()
    toe = crest - height
    elev = np.linspace(toe, crest, int(steps) + 1)
    vol = float(vmax) * ((elev - toe) / height) ** float(exponent)
    return elev, vol, float(toe), float(crest)


def route(vmax, steps, exponent):
    """Level-pool breach hydrograph for the power curve from the toe to the crest.

    No flood model. ``analyze_dam`` sets the bed to ``min(bed_elev, pool - 0.1)``
    and extends the curve down to that bed. The screening record has no
    normal-pool elevation. Passing the toe as ``pool`` would drop the bed 0.1 m
    below the toe. ``pool`` is passed ``pool_above_toe_m`` (0.1 m) above the toe,
    so the bed stays on the toe and the routed curve is the power curve itself.
    The top-of-dam breach still starts at the crest, and the invert is the toe.
    """
    elev, vol, toe, crest = _power_curve(vmax, steps, exponent)
    pool = toe + float(INPUTS["pool_above_toe_m"])
    if pool - 0.1 < toe - 1e-9:
        raise ValueError("pool is too close to the toe; analyze_dam would drop the bed")
    out = bh.analyze_dam(
        elev, vol, pool=pool, crest=crest, base=toe,
        mode=INPUTS["mode"], crest_len=_crest_length_m(), bed_elev=toe,
        below_exp=float(exponent), sunny=False, method=INPUTS["method"],
    )
    return out


def hydrograph_text(routed=None):
    """Recorded screening hydrograph. CI reads this file and does not run a flood model."""
    if routed is None:
        routed = route(_storage_m3(), INPUTS["curve_steps"], INPUTS["curve_exponent"])
    td = routed["td"]
    lines = ["t_s,q_m3s"]
    for t, q in zip(td["t"], td["q"]):
        lines.append("{:.4f},{:.6f}".format(float(t), float(q)))
    return "\n".join(lines) + "\n"


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _grid():
    cell = float(INPUTS["cell_m"])
    nx, ny = int(INPUTS["grid_nx"]), int(INPUTS["grid_ny"])
    gt = (0.0, cell, 0.0, ny * cell, 0.0, -cell)
    return cell, nx, ny, gt


def _elev_fn():
    """Local stand-in surface, metres. x east, y north, origin at the SW corner.

    North of an east-west crest: a flat pool that does not touch the grid edge.
    South: a valley falling south, lowest at ``channel_x_m``. The crest elevation
    is the screening record's DEM top of dam. The pool is ``pool_below_crest_m``
    below that crest, a stand-in water surface (the record has no pool elevation).
    """
    crest = _crest_m()
    pool = crest - float(INPUTS["pool_below_crest_m"])
    ydam = float(INPUTS["ydam_m"])
    x0 = float(INPUTS["x0_m"])
    x1 = x0 + _crest_length_m()
    xch = float(INPUTS["channel_x_m"])
    px0, px1 = float(INPUTS["pool_x0_m"]), float(INPUTS["pool_x1_m"])
    shore = float(INPUTS["shore_m"])
    yn = float(INPUTS["pool_north_m"])

    def elev(x, y):
        x, y = float(x), float(y)
        if px0 <= x <= px1 and ydam + shore <= y <= yn:
            return pool
        if px0 <= x <= px1 and ydam <= y < ydam + shore:
            return crest + (pool - crest) * ((y - ydam) / shore)
        band = float(INPUTS["crest_band_m"])
        abut = float(INPUTS["abutment_m"])
        if abs(y - ydam) <= band and (x0 - abut) <= x <= (x1 + abut):
            return crest
        if y < ydam - band:
            dist = (ydam - band) - y
            z = (pool - float(INPUTS["toe_below_pool_m"])) - float(INPUTS["valley_slope"]) * dist
            sigma = float(INPUTS["channel_sigma_m"])
            z -= float(INPUTS["channel_depth_m"]) * math.exp(-((x - xch) / sigma) ** 2)
            return z
        return crest + float(INPUTS["upland_above_crest_m"])

    return elev, pool, crest


def _water_distance(x, y):
    x0, x1 = float(INPUTS["pool_x0_m"]), float(INPUTS["pool_x1_m"])
    y0 = float(INPUTS["ydam_m"]) + float(INPUTS["shore_m"])
    y1 = float(INPUTS["pool_north_m"])
    dx = 0.0 if x0 <= x <= x1 else (x0 - x if x < x0 else x - x1)
    dy = 0.0 if y0 <= y <= y1 else (y0 - y if y < y0 else y - y1)
    return math.hypot(dx, dy)


def _dem_arrays():
    elev, pool, crest = _elev_fn()
    cell, nx, ny, gt = _grid()
    dem = np.empty((ny, nx), float)
    for r in range(ny):
        y = gt[3] + (r + 0.5) * gt[5]
        for c in range(nx):
            x = gt[0] + (c + 0.5) * gt[1]
            dem[r, c] = elev(x, y)
    water = np.isclose(dem, pool)
    return dem, water, gt, cell, pool, crest, elev


def _with_scipy(fn):
    """Storage and the reservoir bed use scipy.ndimage. Another test installs a
    fake on ``storage.ndi`` at import, so this call puts the real module back
    for the pin and restores whatever was there."""
    import scipy.ndimage as ndi

    previous = st.ndi
    st.ndi = ndi
    try:
        return fn()
    finally:
        st.ndi = previous


def _dam_line():
    y = float(INPUTS["ydam_m"])
    x0 = float(INPUTS["x0_m"])
    x1 = x0 + _crest_length_m()
    return [(x0, y), (x1, y)], ((x0 + x1) / 2.0, y)


def compute():
    """Today's screening outputs, rounded to the pin resolution."""
    vmax = _storage_m3()
    routed = route(vmax, INPUTS["curve_steps"], INPUTS["curve_exponent"])
    td = routed["td"]
    text = hydrograph_text(routed)
    fine = route(vmax, 200, INPUTS["curve_exponent"])["td"]
    default_exp = route(vmax, INPUTS["curve_steps"], 2.0)["td"]

    line, ref = _dam_line()
    height = _height_m()
    direction = bd.resolve_breach(line, ref, _water_distance, _elev_fn()[0], known_height_m=height)

    def terrain():
        dem, water, gt, cell, pool, crest, _elev = _dem_arrays()
        breach_xy = direction["breach"]
        breach_rc = xy_to_rc(gt, breach_xy[0], breach_xy[1])
        dam_rc = xy_to_rc(gt, ref[0], ref[1])
        stor = st.estimate_storage(
            dem, water, cell, dam_xy_idx=dam_rc, known_height_m=height, crest_z_m=crest,
        )
        choice = st.resolve_storage_choice(None, vmax, st.STORAGE_MAX)
        anchored, scale, info = st.anchor_inventory_storage(
            stor.curve, stor.below_pool_m3, stor.pool_elev, None, vmax, choice["kind"],
            crest_m=crest,
        )
        ys = gt[3] + (np.arange(dem.shape[0]) + 0.5) * gt[5]
        dam_mask = np.isclose(dem, crest) & (
            np.abs(ys[:, None] - float(INPUTS["ydam_m"])) <= float(INPUTS["crest_band_m"])
        )
        seed = rv.seed_upstream(dem, breach_rc, direction["flow_az"], cell, exclude=dam_mask)
        mask, why = rv.find_reservoir(dem, dam_mask, seed, crest)
        toe = (breach_rc[0] + int(INPUTS["triage_downstream_cells"]), breach_rc[1])
        env = tg.envelope(
            dem, gt, toe, q_peak=float(td["qp_route"]), volume_m3=float(td["released_m3"]),
            n=float(INPUTS["envelope_n"]), half_width_m=float(INPUTS["envelope_half_width_m"]),
            min_reach_m=float(INPUTS["envelope_min_reach_m"]),
            volume_factor=float(INPUTS["envelope_volume_factor"]),
        )
        return stor, choice, anchored, scale, info, seed, breach_rc, mask, why, env

    stor, choice, anchored, scale, info, seed, breach_rc, mask, why, env = _with_scipy(terrain)

    rmax = REFERENCE["max_extent_mi"] * MILE_M
    radius = dm.starting_radius_m(vmax)
    radius_1615_5 = dm.starting_radius_m(REFERENCE["domain_storage_acft"] * dm.AF_M3)
    cell = dm.auto_cell(vmax, bavg_m=float(td["bavg_m"]), dem_cell=1.0)
    first = dm.first_clip_radius_m(vmax, rmax)
    t_end = est.hydro_end_s(td["t"], td["q"])
    plan = est.plan_dam(
        vw_m3=vmax, bavg_m=float(td["bavg_m"]), hb_m=float(td["hb_m"]),
        t_hydro_end_s=t_end, dem_cell_m=1.0, radius_m=radius,
    )
    dx = REFERENCE["inflow_x_m"] - REFERENCE["dam_x_m"]
    dy = REFERENCE["inflow_y_m"] - REFERENCE["dam_y_m"]

    return {
        "breach_direction": {
            "ok": bool(direction["ok"]),
            "flow_az_deg": _r(direction["flow_az"], 6),
            "axis_az_deg": _r(direction["axis_az"], 6),
            "length_m": _r(direction["length_m"], 3),
            "breach_x_m": _r(direction["breach"][0], 3),
            "breach_y_m": _r(direction["breach"][1], 3),
            "dir_method": direction["dir_method"],
            "dir_conf": direction["dir_conf"],
            "breach_method": direction["breach_method"],
            "notes": list(direction["notes"]),
        },
        "hydrograph": {
            "method": td["method"],
            "mode": INPUTS["mode"],
            "label": td["label"],
            "vw_m3": _r(td["vw_m3"], 3),
            "hb_m": _r(td["hb_m"], 6),
            "bavg_m": _r(td["bavg_m"], 6),
            "z": _r(td["z"], 3),
            "tf_s": _r(td["tf_s"], 4),
            "tp_s": _r(td["tp_s"], 4),
            "qp_m3s": _r(td["qp_route"], 6),
            "qp_cfs": _r(td["qp_route"] / bh.CFS_M3S, 3),
            "released_m3": _r(td["released_m3"], 3),
            "qp_f95_m3s": _r(td["qp_f95"], 6),
            "qp_tr60_m3s": _r(td["qp_tr60"], 6),
            "duration_s": _r(td["t"][-1], 4),
            "n_points": int(len(td["t"])),
            "series_sha256": _sha256(text),
            "crest_clamped": any("crest length" in n for n in td["notes"]),
            "src_text": td["src_text"],
        },
        "storage": {
            "kind": choice["kind"],
            "label": choice["label"],
            "volume_m3": _r(choice["volume_m3"], 3),
            "volume_acft": REFERENCE["screening_storage_acft"],
            "fallback": choice["fallback"],
            "text": choice["text"],
            "anchor": info["anchor"],
            "anchor_scale": _r(scale, 6),
            "flags": list(info["flags"]),
            "anchor_notes": list(info["notes"]),
            "anchored_top_m3": _r(anchored[-1][1], 3),
            "standin_pool_m": _r(stor.pool_elev, 6),
            "standin_crest_m": _r(stor.crest_elev, 6),
            "standin_area_m2": _r(stor.surface_area_m2, 3),
            "standin_below_m3": _r(stor.below_pool_m3, 3),
            "standin_above_m3": _r(stor.above_pool_m3, 3),
            "standin_total_m3": _r(stor.total_m3, 3),
            "standin_total_acft": _r(stor.total_m3 / bh.AF_M3, 4),
            "standin_confidence": stor.confidence,
            "standin_shallow": bool(st.is_shallow_basin(st.curve_span_m(stor), height)),
            "standin_notes": list(stor.notes),
        },
        "reservoir": {
            "cells": int(mask.sum()),
            "reaches_edge": bool(
                mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any()
            ),
            "note": why,
            "seed_rc": [int(seed[0]), int(seed[1])],
            "breach_rc": [int(breach_rc[0]), int(breach_rc[1])],
        },
        "domain": {
            "starting_radius_m": _r(radius, 3),
            "starting_radius_1615_5_acft_m": _r(radius_1615_5, 3),
            "cell_m": _r(cell, 3),
            "first_clip_m": _r(first, 3),
            "max_extent_cap_m": _r(rmax, 3),
            "cap_binds": bool(first < radius - 1e-9),
            "plan_cells": int(plan["cells"]),
            "plan_sim_s": _r(plan["sim_s"], 4),
            "plan_steps": int(plan["steps"]),
        },
        "triage": {
            "reach_m": _r(env["reach_m"], 3),
            "end": env["end"],
            "edge": bool(env["edge"]),
            "trace_end": env["trace_end"],
            "wet_cells": int(env["mask"].sum()),
            "path_cells": int(len(env["path"])),
            "q_peak_m3s": _r(td["qp_route"], 6),
            "volume_m3": _r(td["released_m3"], 3),
        },
        "sensitivity": {
            "peak_cfs_201_points": _r(fine["qp_route"] / bh.CFS_M3S, 3),
            "peak_cfs_exponent_2": _r(default_exp["qp_route"] / bh.CFS_M3S, 3),
        },
        "published_geometry": {
            "inflow_dx_m": _r(dx, 3),
            "inflow_dy_m": _r(dy, 3),
            "inflow_bearing_deg": _r(bd.bearing(dx, dy), 6),
        },
    }


def findings(comp):
    """Differences from published numbers. The published numbers stay in REFERENCE."""
    peak = comp["hydrograph"]["qp_cfs"]
    baseline = REFERENCE["runner_peak_cfs"]
    delta_cfs = _r(peak - baseline, 3)
    record_m3 = comp["storage"]["volume_m3"]
    log_m3 = REFERENCE["runner_storage_m3"]
    domain_m3 = _r(REFERENCE["domain_storage_acft"] * bh.AF_M3, 3)
    top_delta = _r(REFERENCE["navd88_top_of_dam_ft"] - REFERENCE["dem_top_of_dam_ft"], 6)
    fine = comp["sensitivity"]["peak_cfs_201_points"]
    exp2 = comp["sensitivity"]["peak_cfs_exponent_2"]
    bearing = comp["published_geometry"]["inflow_bearing_deg"]
    flow = comp["breach_direction"]["flow_az_deg"]
    return {
        "hydrograph_peak": {
            "screening_cfs": peak,
            "runner_baseline_cfs": baseline,
            "delta_cfs": delta_cfs,
            "text": (
                "Screening level-pool routing of the 21-point curve gives {:.3f} cfs. "
                "The trusted Runner baseline (DWR_Plugins docs/RESULTS_LOG.md, Absaraka "
                "before #14, storage exponent 1.9) is {:.0f} cfs. The difference is "
                "{:.3f} cfs. The Runner baseline stays {:.0f} cfs. A 201-point curve "
                "gives {:.3f} cfs ({:+.3f} cfs against the baseline). The screening default "
                "exponent 2.0 on the 21-point curve gives {:.3f} cfs. The golden curve "
                "keeps 20 steps, the screening stage-storage resolution, and exponent "
                "1.9, the published baseline exponent."
            ).format(peak, baseline, delta_cfs, baseline, fine, _r(fine - baseline, 3), exp2),
        },
        "storage_volume": {
            "screening_record_m3": record_m3,
            "domain_comment_m3": domain_m3,
            "runner_baseline_m3": log_m3,
            "delta_record_minus_baseline_m3": _r(record_m3 - log_m3, 3),
            "text": (
                "The screening record stores {:.3f} ac-ft, which is {:.3f} m3 at "
                "breach_hydro.AF_M3. domain.py's 1,615.5 ac-ft is {:.3f} m3, the figure "
                "RESULTS_LOG prints as {:.0f} m3. The storage.py comment rounds that "
                "inventory to {:.0f} ac-ft. All three stay. The stand-in DEM total is "
                "{:.4f} ac-ft. The same comment's unguarded Absaraka DEM storage, "
                "{:.0f} ac-ft, stays that published real-lidar figure."
            ).format(
                REFERENCE["screening_storage_acft"], record_m3,
                domain_m3, log_m3, REFERENCE["inventory_storage_rounded_acft"],
                comp["storage"]["standin_total_acft"],
                REFERENCE["unguarded_dem_storage_acft"],
            ),
        },
        "top_of_dam": {
            "navd88_ft": REFERENCE["navd88_top_of_dam_ft"],
            "dem_ft": REFERENCE["dem_top_of_dam_ft"],
            "delta_ft": top_delta,
            "text": (
                "docs/reference-case.md gives {:.2f} ft NAVD88. The screening record "
                "gives {:.12f} ft, datum DEM. The difference is {:.6f} ft. The screening "
                "hydrograph uses the DEM top of dam. Both numbers stay."
            ).format(
                REFERENCE["navd88_top_of_dam_ft"], REFERENCE["dem_top_of_dam_ft"], top_delta,
            ),
        },
        "breach_direction": {
            "standin_flow_az_deg": flow,
            "inflow_bearing_deg": bearing,
            "delta_deg": _r(flow - bearing, 6),
            "text": (
                "On the stand-in the downstream azimuth is {:.1f} deg. The bearing from "
                "the screening dam point to the RESULTS_LOG inflow point "
                "({:.1f}, {:.1f}) is {:.3f} deg, from breach_dir.bearing. Both stay. "
                "The stand-in grid is local metres, not EPSG:5070 and not EPSG:26914."
            ).format(
                flow, REFERENCE["inflow_x_m"], REFERENCE["inflow_y_m"], bearing,
            ),
        },
        "pool_area": {
            "screening_record_ac": REFERENCE["normal_pool_area_ac"],
            "reference_run_ac": REFERENCE["max_pool_area_ac"],
            "standin_ac": _r(comp["storage"]["standin_area_m2"] / AC_M2, 3),
            "text": (
                "The screening record area is {:.3f} ac. Reference runs use the DWR "
                "maximum-pool area {:.1f} ac. The stand-in pool is {:.3f} ac. All three stay."
            ).format(
                REFERENCE["normal_pool_area_ac"], REFERENCE["max_pool_area_ac"],
                comp["storage"]["standin_area_m2"] / AC_M2,
            ),
        },
        "reach": {
            "standin_triage_m": comp["triage"]["reach_m"],
            "first_clip_m": comp["domain"]["starting_radius_m"],
            "runner_reach_mi": REFERENCE["reach_length_mi"],
            "text": (
                "The stand-in triage reach is {:.0f} m and ends on the grid edge. "
                "The first terrain clip for this storage is {:.0f} m. The Runner "
                "setting on this dam is a {:.0f} mi reach. This fixture does not record "
                "a flood extent. The Casselton gap in docs/reference-case.md is unchanged."
            ).format(
                comp["triage"]["reach_m"], comp["domain"]["starting_radius_m"],
                REFERENCE["reach_length_mi"],
            ),
        },
    }


PROVENANCE = {
    "breach_direction": (
        "breach_dir.resolve_breach on the stand-in crest, pool and valley. "
        "Dam length is the screening record's 1,700 ft times storage.FT_M. "
        "The channel is 400 m east of the origin, off the line's midpoint, so the "
        "breach is the lowest downstream toe. Confidence high means the terrain "
        "vote agreed with the water body; the method label remains waterbody, "
        "which is how resolve_breach names that agreement. The screening record "
        "has no breach azimuth. The 104 deg bearing is breach_dir.bearing of the "
        "EPSG:5070 offset from dam.json's dam point (-106343.832, 2666591.505) to "
        "the RESULTS_LOG inflow (-106263.8, 2666571.5) after Runner change #14."
    ),
    "hydrograph": (
        "breach_hydro.analyze_dam, method F2008, piping, start at the top of dam. "
        "That is ND 5.1.1 as RUN-ABSARAKA states it: piping, Froehlich (2008), "
        "routed, no inflow, breach at the top of dam. The curve is 21 elevations "
        "(above_pool_curve's default steps=20) from the toe to the DEM top of dam, "
        "V = 1,615.496 ac-ft * ((z-toe)/H)**1.9. The acre-feet are dam.json's "
        "storage_acft. The exponent is the RESULTS_LOG trusted-baseline exponent. "
        "curve_DWR-2801.csv is not in this repo. analyze_dam clamps the bed to "
        "pool - 0.1 m, so pool is passed 0.1 m above the toe and the bed stays "
        "on the toe: the routed curve is these 21 points, the breach starts at "
        "the crest, and the invert is the toe. The series in hydrograph.csv is "
        "this routing. LISFLOOD-FP, ANUGA and HEC-RAS are not run. qp_f95 and "
        "qp_tr60 are the module's Froehlich (1995) and TR-60 cross-checks. "
        "The Runner baseline peak, 25,801 cfs, is the RESULTS_LOG trusted baseline "
        "and is not replaced by the screening peak."
    ),
    "storage": (
        "storage.resolve_storage_choice and storage_choice_volume use the screening "
        "record's 1,615.496 ac-ft as the maximum. dam.json has no separate normal "
        "storage and no normal-pool or max-pool elevation, so anchor_inventory_storage "
        "takes the maximum-at-top-of-dam fallback. The stand-in DEM estimate is "
        "storage.estimate_storage on the closed pool (scipy.ndimage). "
        "28,701 ac-ft is the unguarded real-lidar figure in the storage.py docstring "
        "('Absaraka 28,701 ac-ft vs DWR 1,616') and is not recomputed here. "
        "1,992,690 m3 is the RESULTS_LOG baseline storage."
    ),
    "reservoir": (
        "reservoir.seed_upstream and reservoir.find_reservoir on the stand-in, "
        "failure pool at the DEM top of dam, dam cells held at that crest. "
        "The published areas, 111.643 ac on the screening record and 154.5 ac "
        "in RUN-ABSARAKA and sample_dam.py, stay as published areas."
    ),
    "domain": (
        "domain.starting_radius_m and domain.auto_cell on the screening-record "
        "storage and the Froehlich average breach width. domain.py states that "
        "1,615.5 ac-ft stays at 1,500 m; the same call on 1,615.496 ac-ft is pinned "
        "beside it. The 20 mi cap is RUN-ABSARAKA's max extent, converted with the "
        "international mile, and first_clip_radius_m keeps 1,500 m. plan_dam is the "
        "estimate module's domain for that radius and this hydrograph. It does not "
        "run a flood."
    ),
    "triage": (
        "triage.envelope from two cells downstream of the stand-in breach, with "
        "the recorded hydrograph's peak and released volume. Manning n 0.05, "
        "half-width 1,500 m, minimum reach 500 m and volume factor 2 are the "
        "envelope defaults. The Runner flood Manning 0.06 is not applied. "
        "dam.json's screening status says triage was not run, so this pin is the "
        "function on the stand-in, not a saved triage polygon. The 16 mi reach, "
        "6 mi half-width and 3 mi step are RUN-ABSARAKA settings and stay there."
    ),
    "top_of_dam": (
        "1,071.09 ft NAVD88 is docs/reference-case.md. 1,069.1171681161313 ft, "
        "datum DEM, is tools/mac/absaraka/Dams/DWR-2801/dam.json (ndscreen 0.17.5, "
        "top of dam written by ndbreach 3.10.2). sample_dam.py rounds the DEM "
        "value to 1,069.117 ft and says the Runner uses it with no datum shift. "
        "The screening math uses the DEM value."
    ),
    "where": (
        "DWR_Plugins sources, read 2026-12-12: tools/mac/absaraka/Dams/DWR-2801/dam.json, "
        "tools/mac/absaraka/RUN-ABSARAKA.md, DamSafety_Core/damsuite/sample_dam.py, "
        "docs/RESULTS_LOG.md (trusted baseline row), DamSafety_Screening/core/domain.py "
        "and storage.py comments, and DamSafety_Screening/tests/test_starting_radius.py. "
        "In this repo: docs/reference-case.md. Science modules are the copies pinned "
        "by damsuite_core/screening/science/SOURCE.json. This fixture does not edit them."
    ),
}


def document():
    comp = compute()
    return {
        "dam_id": REFERENCE["dam_id"],
        "recorded": REFERENCE["recorded"],
        "reference": REFERENCE,
        "inputs": INPUTS,
        "computed": comp,
        "findings": findings(comp),
        "provenance": PROVENANCE,
    }


def canonical(doc=None):
    if doc is None:
        doc = document()
    return json.dumps(doc, indent=2, sort_keys=True) + "\n"


def write_fixtures():
    os.makedirs(FIXTURE_DIR, exist_ok=True)
    text = hydrograph_text()
    doc = document()
    if doc["computed"]["hydrograph"]["series_sha256"] != _sha256(text):
        raise RuntimeError("hydrograph text and computed hash diverged")
    with open(GOLDEN_PATH, "w", encoding="utf-8") as fh:
        fh.write(canonical(doc))
    with open(HYDROGRAPH_PATH, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote", GOLDEN_PATH)
    print("wrote", HYDROGRAPH_PATH)


if __name__ == "__main__":
    write_fixtures()
