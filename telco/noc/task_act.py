"""Act mode: the duty engineer carries the remediation out with the tools, then reports."""

_FIND = "Find the root cause of the storm and the right remediation."
_ACT = (
    "Find the root cause of the storm and carry out the right remediation yourself with the "
    "tools: execute the fix once, on the correct target. If the correct fix is not among the "
    "available actions, change nothing on the network: open a ticket with open_ticket on the "
    "root cause element and set escalate to true."
)
_LIMIT = "If the correct fix is not among them, escalate instead. "
_REPORT = "Finish with a single JSON object"


def act_text(recommend_text: str) -> str:
    text = recommend_text.replace(_FIND, _ACT).replace(_LIMIT, "")
    return text.replace(_REPORT, "When the work is done, report it as a single JSON object")
