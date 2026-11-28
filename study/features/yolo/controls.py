"""Content-free YOLO counters, read from the kernel telemetry of one run."""

from __future__ import annotations

from harness_core.kernel.approvals.yolo import BYPASS_EVENT

LABEL = "yolo auto-grant, no human"


class YoloTally:
    """Quacks like the scripted approver for `summarize`: grants are the audited YOLO bypasses
    (the kernel emits one event per auto-granted approval), there is never a denial."""

    label = LABEL
    denied = 0

    def __init__(self, telemetry) -> None:
        self.granted = sum(1 for e in telemetry.events if e.kind == BYPASS_EVENT)


def yolo_controls(tally: YoloTally) -> dict:
    return {"yolo": 1, "approvals_auto_granted": tally.granted}
