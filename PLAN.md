# DamIT Desk without QGIS

Five steps. One pull request each. Nothing merges until PierreD says "merge."

The desk runs a dam-breach screening end to end without starting QGIS. QGIS stays for review and edit. The desk path and the QGIS path share one core. They do not fork.

## What already runs without QGIS

Checked on `DWR_Plugins` and `damit-desk` on 2026-12-01.

| Piece | QGIS? | Where |
|---|---|---|
| Boann (Metal / OpenCL / CPU) | No | `DamSafety_Core/boann` (0 of 37 files import qgis) |
| Runner CLI | No | `DamSafety_Runner/scripts/ndbreach_cli.py` |
| Runner model | Almost | `DamSafety_Runner/core` (5 of 100 import qgis) |
| Screening model | Almost | `DamSafety_Screening/core` (4 of 52 import qgis) |
| Screening Processing tools | Yes | `DamSafety_Screening/algorithms` (24 of 26) |
| Hazard | Yes | classification, receptors, roads, report are written against QGIS layers |
| Desk run path | Yes today | `app/desktop/damit_desktop/qgis_run.py` calls `qgis_process` |

The CLI already does one dam with no QGIS window. Commands: `template`, `check`, `hydrograph`, `estimate`, `run`, `batch`, `selftest`, `culvert-precheck`, `culvert-prep`, `hecras-reexport`. Exit codes: 0 done, 1 a run failed, 2 bad input, 3 a batch finished with some dams failed, 130 cancelled.

Config sections the CLI already reads: `dem`, `dam`, `breach`, `scenario`, `layers`, `manning`, `model`, `output`, `batch`. Relative paths are relative to the JSON file. Keys starting with `_` are ignored. `null` means not set.

The desk already knows the pieces that fill that JSON: DEM, dam point, height, storage, method, solver, output folder. It currently sends them through `qgis_process` enum indexes (`qgis_run.py`), which cold-starts QGIS and reads whichever profile the launcher points at.

## Step 1 — Desk calls the Runner CLI

Lands in `damit-desk`, on a branch off `main`, not off `feat/run-setup`.

Files:

- Add `app/desktop/damit_desktop/runner_cli.py`. Builds the CLI JSON from the dam record the desk already has, finds `ndbreach_cli.py` only inside the sandbox profile, runs it, maps exit codes.
- Change `qgis_run.py` so the one-dam run tries the CLI first and falls back to `qgis_process` when the CLI is missing or the command is one the CLI does not cover (the screening chain, the Hazard classify call).
- Tests in `app/desktop/tests/test_runner_cli.py`. No QGIS. A fake CLI process.

Interface:

```
build_config(dam, dem, output_folder) -> dict
find_cli(profile_root) -> Path | None   # sandbox profile only
run_dam(config_path, cli) -> CliResult  # code, stdout, folder
```

The profile leak is the lookup, not the CLI. `find_qgis_process` in `qgis_run.py` will use `PATH` and the Mac QGIS apps when no suite launcher is set. Those read the engineer's normal profile, which can be an old Runner. The CLI lookup must not do that. It looks only under the sandbox profile's plugin folder.

US side: if `damit_runner` has no equivalent of `ndbreach_cli.py`, add one that mirrors the commands and exit codes. That PR is in `damit`, separate from the desk PR.

Done when a desk run and a `qgis_process` run of the same dam write the same output files. Side-by-side on ND00199. The engines are not changed, so the numbers must match the engine that ran, not the other engine.

What can move a result: nothing, if the CLI and `qgis_process` call the same Runner functions with the same keys. A mismatch in `model.tier`, `model.max_extent_mi`, `breach.method`, or the DEM z-unit would move the flood. The test compares those keys before any live run.

## Step 2 — `damsuite_core.screening`

Lands here first. The Screening plugin then imports it and deletes its second copy. One PR in this repo, then one PR in `DWR_Plugins`. Do not do both in one diff.

One function per chain step. `run_chain` resumes from the last finished step. `max_extent_mi` (the reach limit, called RMAX in the desk plan) is a parameter, not a hard-coded mile. 3DEP downloads retry. A DEM that will not open fails before the solve.

The four Screening `core` files that import qgis move to GDAL/OGR or get a non-QGIS reader injected. Confirm the four with a fresh `rg` before the PR. Known today: `offline.py` opens a QGIS project. Do not guess the other three in the diff.

Golden tests run in this repo's CI with no QGIS installed. They pin today's screening numbers. A difference is a finding, not a new baseline.

What can move a result: the DEM reader, the reach limit, and resume (skipping a step whose inputs changed). Each of those has a side-by-side on ND00199 before the plugin wrapper lands.

## Step 3 — Hazard onto the core

Weeks, not days. Port in the order the class depends on, one PR per stage, each with a golden test before the next stage starts.

1. Structures and habitability
2. ACER TM-11 depth × velocity
3. Roads and rail overtopping
4. ND §5.2 / §5.3 table
5. Network, lifelines, dams in series. Fix the structure self-match here.
6. EAP products
7. Report and map book

A Hazard CLI mirrors the Runner CLI. Downloads retry. Golden tests: both ND00199 runs (Mac Boann Significant, PC LISFLOOD-FP High) plus a second dam that is High by structures (`FIND-3BCA9743`).

What can move a result: every stage. A zone can rise or fall. Do not absorb a difference into the new baseline. Report it against today's Hazard class.

## Step 4 — Package the desk

After 1–3. A pinned env (GDAL, numpy, shapely) or the existing PyInstaller spec. Windows: short root, no spaces, no `~`, no `file://` package cache, fail fast with the path in the message. Install buttons for LISFLOOD-FP and ANUGA, with `-OnlyAnuga` and `-SkipAnuga`. DEM open check at start. Clean-machine install on Windows and macOS.

What can move a result: a different GDAL or numpy than the QGIS env. Pin them. The first clean-machine run of ND00199 is a side-by-side, not a smoke test.

## Step 5 — QGIS stays the workshop

"Open in QGIS" remains: structure review, dam lines, model boundary, Processing tools, batch. The plugins are thin wrappers over this package. One review store (reconcile `Structure_Review_Decisions.csv`, `ReviewStore`, `habitable_review.json`). One dam record (reconcile `damit/` and `nd_dam_suite/` layouts).

What can move a result: two review files that disagree on habitability. The reconcile PR must show both files for ND00199 and say which one wins, before it deletes either.
