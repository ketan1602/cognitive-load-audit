"""General-purpose runbooks: context, hygiene and procedures unrelated to the planted fault."""

from telco.noc.records import Runbook


def _generic(ident: str, title: str, *steps: str) -> Runbook:
    return Runbook(ident, title, "any", "generic", (), steps)


GENERIC_RUNBOOKS = (
    _generic(
        "RB-001",
        "Alarm storm triage overview",
        "Do not act on the loudest alarm; symptoms outnumber causes.",
        "Find the earliest alarms and what they have in common in the topology.",
        "Check recent changes and planned maintenance before blaming a fault.",
    ),
    _generic(
        "RB-002",
        "Duplicate and flapping alarms",
        "Repeated identical alarms are one problem; count distinct elements, not rows.",
        "A flapping element under maintenance is expected and not an incident.",
    ),
    _generic(
        "RB-003",
        "Planned maintenance handling",
        "Alarms from elements inside a window may be suppressed; verify scope.",
        "A window does not explain alarms on elements outside its scope.",
    ),
    _generic(
        "RB-004",
        "Recent change review",
        "A change is a suspect only if its target is upstream of the failing elements.",
        "Compare the change window with the time of the first alarm.",
    ),
    _generic(
        "RB-005",
        "Ticket priority matrix",
        "Priority 1: loss of service for a region. Priority 2: partial degradation.",
    ),
    _generic(
        "RB-006",
        "Site access and safety",
        "Field visits to powered sites need two people and a safety briefing.",
    ),
    _generic(
        "RB-007",
        "Clock synchronisation loss",
        "A single site in holdover is minor; many sites at once suggests a core issue.",
    ),
    _generic(
        "RB-008",
        "High cabinet temperature",
        "Check fans and filters; raise a routine ticket if it persists.",
    ),
    _generic(
        "RB-009",
        "Interface flapping",
        "Check optics and cabling; during planned optical work flaps are expected.",
    ),
    _generic(
        "RB-010",
        "Licence expiry notices",
        "A notice with weeks left is routine; raise a renewal ticket.",
    ),
    _generic(
        "RB-011",
        "Battery replacement",
        "Replace in pairs; log the serial numbers in the asset register.",
    ),
    _generic(
        "RB-012",
        "Core router restart cautions",
        "Restarts drop live traffic; they need an approved change and a quiet period.",
    ),
    _generic(
        "RB-013",
        "Escalation contacts",
        "Field operations, licensing owner and platform team are reached by ticket.",
    ),
    _generic(
        "RB-014",
        "KPI degradation triage",
        "Compare the affected cells against their shared transport, power and core path.",
    ),
    _generic(
        "RB-015",
        "Antenna line faults",
        "High VSWR on one sector is a local fault and rarely explains an outage.",
    ),
)
