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
