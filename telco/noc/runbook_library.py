"""The runbook library: general runbooks plus one runbook per fault type and a wrong-here twin."""

from telco.noc.runbook_bulk import bulk_runbooks
from telco.noc.runbook_faults import FAULT_RUNBOOKS
from telco.noc.runbook_generic import GENERIC_RUNBOOKS

# The plausible-but-wrong runbook for each variant (it does not fit this network's topology).
DECOY_RUNBOOK = {
    "link_cut_protected": "RB-102",
    "link_cut_unprotected": "RB-102",
    "bad_config": "RB-104",
    "power_failure": "RB-106",
    "capacity_leak": "RB-109",
    "licence_exhaustion": "RB-109",
}


def library(bulk: int = 0) -> list:
    books = GENERIC_RUNBOOKS + FAULT_RUNBOOKS + bulk_runbooks(bulk)
    return sorted(books, key=lambda r: r.id)
