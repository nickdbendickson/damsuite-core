"""Hazard classification. No QGIS.

Port order is the order the class depends on. Each stage lands as its own
pull request with a golden test before the next stage starts.

1. structures
2. charts (ACER TM-11 depth x velocity)
3. roads and rail
4. nd_class (REG_05.2026 5.2 / 5.3)
5. network, lifelines, dams in series
6. eap
7. report
"""

STAGES = (
    "structures",
    "charts",
    "roads",
    "nd_class",
    "network",
    "eap",
    "report",
)
