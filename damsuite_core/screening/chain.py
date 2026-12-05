"""Screening chain orchestration. No flood science and no QGIS.

The step functions are passed in. This module decides the order, whether a
finished step may be skipped, and whether the DEM opened. It does not compute
a depth.
"""

import hashlib
import json
import os

STEPS = (
    "prepare",
    "terrain",
    "storage",
    "breach_direction",
    "hydrograph",
    "triage",
    "flood",
    "classify",
)

MANIFEST = "chain-manifest.json"

# Re-checked on DWR_Plugins main 2e44f8d, 2026-12-05: five Screening core
# files import the qgis package (workflow.py joined the four of 2026-12-01).
# They stay in the plugin until a later PR gives each a GDAL reader. This
# package does not import them.
QGIS_COUPLED = (
    "DamSafety_Screening/core/more_layers.py",
    "DamSafety_Screening/core/offline.py",
    "DamSafety_Screening/core/runner.py",
    "DamSafety_Screening/core/dem_download.py",
    "DamSafety_Screening/core/workflow.py",
)


class ChainError(Exception):
    """The chain did not start, or a step refused. No partial class is published."""


def _digest(dam, max_extent_mi, step):
    payload = {
        "dam_id": dam.get("dam_id"),
        "dem": dam.get("dem"),
        "max_extent_mi": max_extent_mi,
        "step": step,
    }
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def require_dem(path, opener):
    """Fail before any step when the DEM will not open.

    opener(path) -> True when the raster opens. There is no default: a file
    that exists is not an open DEM.
    """
    if opener is None:
        raise ChainError("no DEM opener was given")
    if not path or not opener(path):
        raise ChainError("DEM did not open: {}".format(path))


def retry_3dep(fetch, attempts=3):
    """Call fetch up to `attempts` times. Only OSError is retried.

    A bad request (ValueError) is not retried. The last OSError is raised.
    """
    if attempts < 1:
        raise ValueError("attempts must be at least 1")
    last = None
    for _ in range(attempts):
        try:
            return fetch()
        except OSError as exc:
            last = exc
    raise last


def run_chain(dam, work, max_extent_mi, steps, resume=True, dem_ok=None):
    """Run STEPS in order.

    max_extent_mi is required and must be > 0. It is passed to every step.
    resume skips a step only when its input digest still matches. A changed
    reach, DEM or dam id reruns from that step on. Missing step functions
    are an error, not a skip.
    """
    try:
        reach = float(max_extent_mi)
    except (TypeError, ValueError):
        raise ChainError("max_extent_mi is required")
    if not reach > 0:
        raise ChainError("max_extent_mi must be greater than 0")
    if not isinstance(steps, dict):
        raise ChainError("steps must be a dict of functions")
    missing = [name for name in STEPS if name not in steps]
    if missing:
        raise ChainError("missing steps: {}".format(", ".join(missing)))
    if dem_ok is not None:
        require_dem(dam.get("dem"), dem_ok)
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, MANIFEST)
    done = _load(path) if resume else {}
    results = {}
    rerun = False
    for name in STEPS:
        digest = _digest(dam, reach, name)
        if not rerun and done.get(name) == digest:
            results[name] = {"skipped": True}
            continue
        rerun = True
        results[name] = steps[name](dam, work, reach)
        done[name] = digest
        _write(path, done)
    return results


def _write(path, done):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(done, fh, indent=1, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)
