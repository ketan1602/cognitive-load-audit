"""Alarm kinds: default severity, and which kinds point at a cause rather than a symptom."""

SEVERITIES = ("critical", "major", "minor", "warning", "info")

SEVERITY = {
    "LOS": "critical",
    "SITE_UNREACHABLE": "critical",
    "ROUTING_PEER_DOWN": "critical",
    "MAINS_FAIL": "critical",
    "CAPACITY_EXHAUSTED": "critical",
    "LICENCE_EXHAUSTED": "critical",
    "CELL_DOWN": "major",
    "S1_LINK_DOWN": "major",
    "KPI_DEGRADED": "major",
    "SESSION_SETUP_FAIL": "major",
    "BATTERY_LOW": "major",
    "INTERFACE_FLAP": "major",
    "CAPACITY_THRESHOLD": "minor",
    "CONFIG_COMMIT": "info",
    "HIGH_TEMP": "minor",
    "FAN_FAIL": "minor",
    "CLOCK_SYNC_LOSS": "minor",
    "VSWR_HIGH": "minor",
    "DOOR_OPEN": "warning",
    "DISK_USAGE": "warning",
    "LICENCE_EXPIRY": "minor",
}

# Physical or resource faults outrank a lost routing adjacency, which they themselves cause.
CAUSE_PRIORITY = {
    "LOS": 3,
    "MAINS_FAIL": 3,
    "CAPACITY_EXHAUSTED": 3,
    "LICENCE_EXHAUSTED": 3,
    "ROUTING_PEER_DOWN": 1,
}
