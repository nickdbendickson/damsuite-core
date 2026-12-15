# Reference case

ND00199, Absaraka. NAVD88 top of dam 1071.09 ft. Dam point in EPSG:26914.

Two known results on the same dam. They are not a bug to smooth over.

| Run | Where it stops | Class |
|---|---|---|
| Mac Boann, 1 m cells | About 1 mile short of Casselton | TM-11 Significant, about 8–10 habitable structures wet |
| PC LISFLOOD-FP | Floods Casselton | TM-11 High, LIJ 21.3, 124 habitable structures wet |

DEM resolution, datum, and the dam line were ruled out. A cloud Boann run that used the PC's inputs still stopped short. That gap is open. Port work must not change either engine's answer. If a port changes one, that is a finding to report, not a new golden number.

Second golden dam: `FIND-3BCA9743`, High by structures. It catches a class that is High because of habitable structures rather than because the flood reached Casselton.

Every PR that can move a depth, a velocity, a wet count, or a class attaches the side-by-side for both ND00199 runs. The second dam is required from Step 3 on.

## Screening golden

`tests/test_nd00199_golden.py` recomputes the screening pins in `tests/fixtures/nd00199/` with the QGIS-free science modules. The 1 m lidar and `curve_DWR-2801.csv` are not in this repo, so the terrain steps use the stand-in described there. The fixture keeps each published number beside the module result.

- Top of dam: 1071.09 ft NAVD88 in this note, and 1069.117168 ft on the screening record, datum DEM. `sample_dam.py` rounds that DEM value to 1069.117 ft.
- Storage: 1,615.496 ac-ft on the screening record, 1,615.5 ac-ft in the domain comment (the Runner baseline prints 1,992,690 m³), and 28,701 ac-ft for the unguarded real-lidar pool in the storage comment.
- Breach peak: the trusted Runner baseline is 25,801 cfs. The screening router's peak is pinned separately. The difference stays in the fixture.
- Areas: 111.643 ac on the screening record, 154.5 ac on the reference runs.

The run does not record a flood extent or a hazard class. The Casselton gap above is unchanged.

## Hazard stage 1 golden

`tests/test_nd00199_hazard_golden.py` pins per-structure flags from the DWR plugin's own tests, on a 5 by 5 stand-in grid. The Absaraka depth and velocity rasters are not in this repo, and this test does not run a flood model.

The stand-in is `DamSafety_Hazard/tests/test_nodata_receptors.py`: NoData at the centre cell, 3 ft and 1 ft/s on the east cell, 2 ft and 4 ft/s on the north cell. Structure attributes are that test's 911 point (9250 56TH, Place_Type Residence) plus the habitable-only cases in `DamSafety_Hazard/tests/test_dvchart.py`. Provenance for each flag is in `tests/fixtures/nd00199/hazard_structures.json`.

Published wet counts stay as published. They are not the stand-in.

| Count | Value | What the stand-in does |
|---|---|---|
| Mac Boann habitable structures wet | about 8–10 | Does not reproduce it |
| PC LISFLOOD-FP habitable structures wet | 124, LIJ 21.3 | Does not reproduce it |

The stand-in chart has 6 points. That 6 is not a new baseline for either run. `findings.habitable_wet_count.absorbed` stays false.

`FIND-3BCA9743` stays "High by structures" in the fixture, with no per-structure flags. Its structure layer is not in this repo, and this stage does not assign a class.

Rules copied, not re-derived: a cell of 20 m or finer with NoData at the structure and a wet neighbour scores dry and is flagged `nodata_dry_review`; a cell coarser than 20 m takes the 3 by 3 peak (`nodata_neighbourhood`, depth 3 and velocity 4 from different cells). A finite 0 is left dry. Only an ND 911 point, or a structure an engineer has reviewed as habitable, is a chart point. FEMA parcel occupancy is not habitability evidence. A barn is not habitable. No ACER zone is assigned.

## Hazard stage 2 golden

`tests/test_nd00199_hazard_charts_golden.py` takes the stage 1 stand-in chart points and pins the ACER TM-11 zone each one gets. The rule is the plugin's `tm11_curves.zone` (REG_05.2026 Fig. 5.1 for a house, Fig. 5.2 for a mobile home): linear between the tabulated velocities, and a depth on a boundary takes the higher zone. The chart summary is the plugin's line, high / MEDIUM (judgment) / low. The PNG is not drawn.

The stand-in is still the 5 by 5 receptor, not the Absaraka flood. On those 6 points the summary is 1 high, 5 MEDIUM (judgment), 0 low. The one high point is the mobile home at 3 ft and 1 ft/s. The five houses are judgment. That matches the plugin's `zone()` on the same depth and velocity. It is not either published class.

| Run | Published | This stage |
|---|---|---|
| Mac Boann, 1 m cells | Significant, about 8–10 habitable structures wet | Not reproduced |
| PC LISFLOOD-FP | High, LIJ 21.3, 124 habitable structures wet | Not reproduced |
| `FIND-3BCA9743` | High by structures | No per-structure zones. The structure layer is still not in this repo |

`findings.published_class.absorbed`, `findings.habitable_wet_count.absorbed` and `findings.second_dam_zones.absorbed` stay false. The stand-in summary is not a new baseline.

What can move a result: the zone table, the straight line between tabulated velocities, the rule that a depth on a boundary takes the higher zone, and whether the point is a house or a mobile home. A zone can rise or fall. A difference is reported against today's chart. It is not absorbed.
