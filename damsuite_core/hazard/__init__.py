"""Hazard classification. No QGIS.

Stage 1, structures and habitability, is ``structures.py``. It samples
depth and velocity rasters and decides which structures are habitable.
It does not assign an ACER zone. The later names in STAGES are still the
planned port order. Each of those lands as its own pull request with a
golden test before the next stage starts.

1. structures (landed)
2. charts (ACER TM-11 depth x velocity)
3. roads and rail
4. nd_class (REG_05.2026 5.2 / 5.3)
5. network, lifelines, dams in series
6. eap
7. report
"""

from damsuite_core.hazard.structures import (
    evaluate_structures, habitable_only, interpret, make_structure, structure_flags,
)
from damsuite_core.hazard.subject import mark_subject, series_dams

# Port order. ``structures`` has landed. The names after it have not.
STAGES = (
    "structures",
    "charts",
    "roads",
    "nd_class",
    "network",
    "eap",
    "report",
)

__all__ = [
    "STAGES", "mark_subject", "series_dams",
    "evaluate_structures", "habitable_only", "interpret", "make_structure",
    "structure_flags",
]
