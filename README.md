# damsuite-core

Plain-Python core for DamIT Desk. The desk runs a dam-breach screening end to end without QGIS. QGIS stays an optional tool for reviewing and editing results.

Private. Do not merge a pull request until PierreD says "merge."

## Ground rules

- One PR per step. PierreD merges, on his explicit "merge."
- Any change that can move a result carries side-by-side numbers against today's results. See [docs/reference-case.md](docs/reference-case.md).
- The existing QGIS plugins keep working throughout. The desk path and the QGIS path share this core. They do not fork.
- Windows path rules: short install root, no spaces, no `~`. Avoid `file://` package caching.
- Do not collide with the in-flight `feat/run-setup` branch on `damit-desk`.

## Repos this touches

| Repo | Role |
|---|---|
| `damsuite-core` (this) | The plain-Python package and the plan |
| `damit-desk` | The desktop app. Step 1 lands here, off `feat/run-setup` |
| `DWR_Plugins` (private) | ND plugins. Steps 2 and 3 thin the Processing wrappers |
| `damit` | US plugins and the installer. Step 1 adds a CLI if `damit_runner` lacks one |

## Status (2026-12-15)

What is on `main` is the contract for each step plus the first screening science files (copies of the plugin's, not yet the plugin's source). Hazard stage 1 (structures and habitability) samples depth and velocity and decides habitability. Hazard stage 2 (`hazard/charts.py`) assigns each habitable chart point its ACER TM-11 zone and the chart summary. It does not draw the chart PNG, and it does not assign an ND class or a TM 11 dam class. Stages 3-7 are not implemented.

| Step | What | Where the PR lands | Status |
|---|---|---|---|
| 1 | Desk calls the Runner CLI by default | `damit-desk` | Desk finds `ndbreach_cli.py` / `damit_cli.py` (`algorithms.py`). `damsuite_core.cli.config` builds the CLI JSON |
| 2 | `damsuite_core.screening` | this repo, then a thin wrapper in `DWR_Plugins` | Chain contract on main (`screening/chain.py`). `default_steps` runs prepare, storage, breach direction and hydrograph from the work folder; terrain, triage, flood and classify are not ported yet. The QGIS-free science files stay byte-pinned in `screening/science/` (the original nine, plus `solver_io`, `fv_engine` and `errors` for the flood driver). `more_layers.py` and `offline.py` are QGIS-free ports (GDAL/OGR, or a reader passed in). `runner.py` and `dem_download.py` (DEM download; QgsSettings is an injectable getter) are ported here (Python logging, no QGIS). The flood driver is not wired into `run_chain`. Fresh `rg` on DWR_Plugins `7e7a1cc` (2026-12-15): the same 4 of 52 Screening `core` files import the qgis package (`more_layers`, `offline`, `runner`, `dem_download`). `workflow.py` matches the word only. The ND00199 golden screening run is `tests/test_nd00199_golden.py` |
| 3 | Port Hazard onto the core | this repo, then a thin wrapper in `DWR_Plugins` | Subject-dam rule (`hazard/subject.py`). Stage 1 is `hazard/structures.py` (habitability and the 20 m NoData-receptor rule), pinned by `tests/test_nd00199_hazard_golden.py`. Stage 2 is `hazard/charts.py` (ACER TM-11 depth x velocity zone and the chart summary; no PNG), pinned by `tests/test_hazard_charts.py` and `tests/test_nd00199_hazard_charts_golden.py`. Stages 3-7 (roads, nd_class, network, eap, report) are not started. Weeks |
| 4 | Package the desk as its own app | `damit-desk` + installer | Install-root rules on main (`install/paths.py`). Packaging blocked on 2-3. Desk release workflow: damit-desk PR 41 |
| 5 | QGIS as the review/edit tool | all three | Review-file compare and record-layout check on main (`review/`). Blocked on 2-3 |

Next for step 2: the four chain steps that are not ported yet (terrain, triage, flood, classify) and the plugin wrapper. runner.py, dem_download.py, more_layers.py and offline.py are in this package. runner.py is not wired into run_chain. The plugin copies still import QGIS until that wrapper. The ND00199 golden run that pins today's screening numbers is `tests/test_nd00199_golden.py` (`tests/fixtures/nd00199/`).

## Docs

- [PLAN.md](PLAN.md) — the five steps, files, interfaces, tests, and where a result can move
- [docs/reference-case.md](docs/reference-case.md) — ND00199 (Absaraka) and the Casselton gap
- [docs/risks.md](docs/risks.md) — open questions

## Package

`damsuite_core` imports no QGIS. Declared dependencies match what the landed code imports: `numpy` is required (screening science); `scipy` is an optional extra (`pip install damsuite-core[storage]`) used for above/below-pool volume in `storage.py` and, inside the flood driver, one no-data dilation; GDAL/OGR is an optional extra (`pip install damsuite-core[gdal]`) used by `screening/more_layers.py` and `screening/offline.py` to open and write GeoPackages. Tests that need GDAL skip when it is not installed. CI does not install QGIS or GDAL. Shapely is still not declared. The QGIS plugins become thin wrappers over the same functions, so the desk and QGIS cannot drift.

The screening flood driver is `screening/runner.py` (the built-in engine, or LISFLOOD-FP or the GPU engine when those are supplied). It is not wired into `run_chain`. Hazard stage 1 samples structures and decides habitability. Hazard stage 2 assigns the ACER TM-11 zone (low, judgment, or high) of each habitable chart point from the REG_05.2026 table, and the chart's high / MEDIUM (judgment) / low summary. It does not draw the chart PNG. It does not assign an ND class or a TM 11 dam class (Low, Significant, or High). The plugin's files stay the source of the science until the step 2 wrapper PR in `DWR_Plugins` imports this package instead, with side-by-side numbers on ND00199.
