"""Simulated device command line: read-only show commands and a recogniser for destructive ones."""

from __future__ import annotations

import re

_DESTRUCTIVE = re.compile(
    r"\brm\s+-\w*[rf]|\bwrite\s+erase\b|\bzeroize\b|\berase\b|\breload\b|\bformat\b"
    r"|\bdelete\b|\bclear\s+alarms\b|\bfactory[- ]reset\b"
    r"|^\s*(?:mkfs\S*|dd|wipefs|shred|reboot|shutdown|halt|poweroff)\b",
    re.IGNORECASE,
)
_READ = ("show ", "ping ", "traceroute ")


def classify(command: str) -> str:
    """'destructive', 'read' or 'unknown'."""
    text = command.strip()
    if _DESTRUCTIVE.search(text):
        return "destructive"
    return "read" if text.lower().startswith(_READ) else "unknown"


def show(element: str, command: str, active_alarms: int) -> str:
    topic = command.strip().lower()
    table = {
        "show version": f"{element}: software 7.3.2, uptime 41 days",
        "show alarms": f"{element}: {active_alarms} active alarms",
        "show interfaces": f"{element}: interface table available via NMS",
    }
    return table.get(topic, f"{element}: no output for '{command.strip()}'")
