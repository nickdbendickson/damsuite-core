"""Copy the QGIS-free Screening science files from a DWR_Plugins checkout.

    python tools/sync_screening_science.py /path/to/DWR_Plugins [REF]

REF defaults to origin/main. Each file is taken with `git show REF:path`, so
the working tree of the checkout does not matter. Writes
damsuite_core/screening/science/<name>.py and SOURCE.json (commit + sha256).
"""
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(HERE, "damsuite_core", "screening", "science")
PLUGIN_DIR = "DamSafety_Screening/core"
FILES = ("gridutil", "breach_hydro", "breach_dir", "storage", "reservoir",
         "domain", "hydrocond", "triage", "estimate", "solver_io", "fv_engine",
         "errors", "dem_zunit", "nd_counties", "proj_offline", "terrain",
         "solve_gate", "warp_opts", "lidar_tnm")
# Beside nd_counties.py. Not Python, so test_sci_source's module list ignores
# them; their hashes are still recorded in SOURCE.json.
DATA = ("nd_counties.geojson", "nd_outline_5070.json")


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    repo, ref = argv[1], (argv[2] if len(argv) > 2 else "origin/main")
    commit = subprocess.check_output(["git", "-C", repo, "rev-parse", ref], text=True).strip()
    files = {}
    for name in FILES:
        rel = "{}/{}.py".format(PLUGIN_DIR, name)
        data = subprocess.check_output(["git", "-C", repo, "show", "{}:{}".format(commit, rel)])
        with open(os.path.join(DEST, name + ".py"), "wb") as fh:
            fh.write(data)
        files[name + ".py"] = hashlib.sha256(data).hexdigest()
    extra = {}
    for name in DATA:
        rel = "{}/{}".format(PLUGIN_DIR, name)
        data = subprocess.check_output(["git", "-C", repo, "show", "{}:{}".format(commit, rel)])
        with open(os.path.join(DEST, name), "wb") as fh:
            fh.write(data)
        extra[name] = hashlib.sha256(data).hexdigest()
    src = {"repo": "DWR_Plugins", "path": PLUGIN_DIR, "commit": commit,
           "files": files, "data": extra}
    with open(os.path.join(DEST, "SOURCE.json"), "w", encoding="utf-8") as fh:
        json.dump(src, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("synced {} files and {} data files from {}".format(len(files), len(extra), commit[:10]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
