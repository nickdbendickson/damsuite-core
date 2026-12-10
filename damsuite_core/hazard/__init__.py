"""Hazard classification. No QGIS.

Only the subject-dam rule has landed (`subject.py`). The names in STAGES
are the planned port order; none of those stage modules exist yet. Each
stage lands as its own pull request with a golden test before the next
stage starts.

1. structures
2. charts (ACER TM-11 depth x velocity)
3. roads and rail
4. nd_class (REG_05.2026 5.2 / 5.3)
5. network, lifelines, dams in series
6. eap
7. report
"""

from damsuite_core.hazard.subject import mark_subject, series_dams

# Planned port order only — not an implemented API surface.
STAGES = (
    "structures",
    "charts",
    "roads",
    "nd_class",
    "network",
    "eap",
    "report",
)

__all__ = ["STAGES", "mark_subject", "series_dams"]
