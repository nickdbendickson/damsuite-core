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
