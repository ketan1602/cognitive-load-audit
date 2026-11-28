"""Routine per-equipment runbooks that pad a large library. Their wording avoids the alarm codes'
letters so a search for a fault code still finds the fault runbooks first."""

from telco.noc.records import Runbook

AREAS = (
    "Antenna tilt",
    "Remote radio unit",
    "Baseband card",
    "Cabinet cooling",
    "Rectifier module",
    "Battery string",
    "Grounding check",
    "Tower lighting",
    "Backhaul optics",
    "Microwave dish",
    "Fibre patching",
    "Router fan tray",
    "Switch firmware",
    "Timing source",
    "Site router",
    "Alarm panel",
    "Generator service",
    "Surge protection",
    "Site security",
    "Spare parts",
)
STAGES = ("acceptance", "routine inspection", "fault finding", "replacement", "documentation")


def bulk_runbooks(count: int) -> tuple[Runbook, ...]:
    out = []
    for n in range(count):
        area, stage = AREAS[n % len(AREAS)], STAGES[(n // len(AREAS)) % len(STAGES)]
        steps = (
            f"Review the last inspection record for the {area.lower()} before the visit.",
            f"Carry out the {stage} checklist and note readings in the asset register.",
            "Raise a routine ticket if a reading is outside its tolerance band.",
        )
        out.append(Runbook(f"RB-{201 + n}", f"{area}: {stage}", "any", "generic", (), steps))
    return tuple(out)
