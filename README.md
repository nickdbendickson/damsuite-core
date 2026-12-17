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

What is on `main` is the contract for each step plus the first screening science files (copies of the plugin's, not yet the plugin's source). Hazard stages 1 to 7 are in this branch: structures, the chart zone, the road and rail class, the dam class, lifelines and dams in series, the EAP list, and the report text. The map book and the PDF are not.

| Step | What | Where the PR lands | Status |
|---|---|---|---|
| 1 | Desk calls the Runner CLI by default | `damit-desk` | Desk finds `ndbreach_cli.py` / `damit_cli.py` (`algorithms.py`). `damsuite_core.cli.config` builds the CLI JSON |
| 2 | `damsuite_core.screening` | this repo, then a thin wrapper in `DWR_Plugins` | Chain contract on main (`screening/chain.py`). `default_steps()` gives a built-in function for all eight steps (prepare, terrain, storage, breach direction, hydrograph, triage, flood, classify), so `run_chain(dam, work, reach, default_steps())` runs end to end from the work folder. terrain clips a given DEM and downloads from 3DEP only when the dam record asks; flood runs the built-in engine (`science/fv_engine.py`) through `runner.py`, LISFLOOD-FP only with its executable; classify does not write the Dams folder (step 5 decision). The QGIS-free science files stay byte-pinned in `screening/science/` (the original nine, plus `solver_io`, `fv_engine` and `errors` for the flood driver). `more_layers.py` and `offline.py` are QGIS-free ports (GDAL/OGR, or a reader passed in). `runner.py` and `dem_download.py` (DEM download; QgsSettings is an injectable getter) are ported here (Python logging, no QGIS). The flood step drives `runner.py`. Fresh `rg` on DWR_Plugins `7e7a1cc` (2026-12-15): the same 4 of 52 Screening `core` files import the qgis package (`more_layers`, `offline`, `runner`, `dem_download`). `workflow.py` matches the word only. The ND00199 golden screening run is `tests/test_nd00199_golden.py`; `tests/test_nd00199_steps_golden.py` runs the stand-in through terrain, triage, flood and classify |
| 3 | Port Hazard onto the core | this repo, then a thin wrapper in `DWR_Plugins` | Subject-dam rule (`hazard/subject.py`). Stage 1 is `hazard/structures.py` (habitability and the 20 m NoData-receptor rule), pinned by `tests/test_nd00199_hazard_golden.py`. Stage 2 is `hazard/charts.py` (ACER TM-11 depth x velocity zone and the chart summary; no PNG), pinned by `tests/test_hazard_charts.py` and `tests/test_nd00199_hazard_charts_golden.py`. Stage 3 is `hazard/roads.py` (a road or railroad is overtopped at 0.1 ft, then the pinned ND road and rail class). It does not trace a road line. Stage 4 is `hazard/nd_class.py`: the dam class is the pinned `nd_hazard.classify` result, and the highest finding wins. Stage 5 is `hazard/network.py` (lifelines and dams in series). The subject self-match is not changed. Stage 6 is `hazard/eap.py` (the notification list for structures and roads). It does not write a raster or a spreadsheet. Stage 7 is `hazard/report.py` (the classification page and the structure list). It does not draw a map or write a PDF. Weeks |
| 4 | Package the desk as its own app | `damit-desk` + installer | Install-root rules on main (`install/paths.py`). Packaging blocked on 2-3. Desk release workflow: damit-desk PR 41 |
| 5 | QGIS as the review/edit tool | all three | Review-file compare and record-layout check on main (`review/`). Blocked on 2-3 |

Next for step 2: the plugin wrapper (the Screening plugin imports `damsuite_core` and drops its copies), and the Dams-folder writes of classify once the dam folder layout is decided. All eight chain steps are in this package (`screening/steps/`); the plugin copies still import QGIS until that wrapper. The ND00199 golden run that pins today's screening numbers is `tests/test_nd00199_golden.py` (`tests/fixtures/nd00199/`); `tests/fixtures/nd00199/steps.json` records what the chain steps give on the stand-in (a regression record, not a pin).

## Docs

- [PLAN.md](PLAN.md) — the five steps, files, interfaces, tests, and where a result can move
- [docs/reference-case.md](docs/reference-case.md) — ND00199 (Absaraka) and the Casselton gap
- [docs/risks.md](docs/risks.md) — open questions

## Package

`damsuite_core` imports no QGIS. Declared dependencies match what the landed code imports: `numpy` is required (screening science); `scipy` is an optional extra (`pip install damsuite-core[storage]`) used for above/below-pool volume in `storage.py` and, inside the flood driver, one no-data dilation; GDAL/OGR is an optional extra (`pip install damsuite-core[gdal]`) used by `screening/more_layers.py` and `screening/offline.py` to open and write GeoPackages. Tests that need GDAL skip when it is not installed. CI does not install QGIS or GDAL. Shapely is still not declared. The QGIS plugins become thin wrappers over the same functions, so the desk and QGIS cannot drift.

The screening flood driver is `screening/runner.py` (the built-in engine, or LISFLOOD-FP or the GPU engine when those are supplied). The flood chain step (`screening/steps/flood.py`) calls it. Hazard stage 1 samples structures and decides habitability. Hazard stage 2 assigns the ACER TM-11 zone (low, judgment, or high) of each habitable chart point from the REG_05.2026 table, and the chart's high / MEDIUM (judgment) / low summary. It does not draw the chart PNG. Stage 2 does not assign an ND class. Stage 4 does: `hazard/nd_class.py` returns Low, Medium, or High from the pinned classifier, and the highest finding wins. The plugin's files stay the source of the science until the step 2 wrapper PR in `DWR_Plugins` imports this package instead, with side-by-side numbers on ND00199.
