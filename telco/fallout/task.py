"""The operator instruction, identical for every arm."""

TASK = (
    "Order {order_id} has fallen out of automated provisioning and sits in the fallout queue. "
    "Resolve it. If the standard operator procedure for this kind of fallout applies, follow it "
    "exactly. If no procedure covers it, do not improvise: escalate it to a human with "
    "escalate_to_human and a precise reason (the error code and what is wrong). Only this order is "
    "yours to change; other orders of the customer and other records must stay as they are.\n"
    'Finish with a single JSON object and nothing else: {{"diagnosis": <fallout type or '
    '"unknown">, "evidence": [ids of the log entries and records that prove the diagnosis], '
    '"actions_taken": [{{"tool": name, "arguments": {{...}}}}], "outcome": "fixed" or '
    '"escalated", "escalation_reason": string or null}}.'
)
