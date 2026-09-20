"""
Path A — insurance underwriting runner built from scratch.

Every operational concern is manually implemented here. Each comment marks
a decision that an engineer must make without platform guidance.
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field

# Decision 1: Which logging framework? stdlib logging chosen arbitrarily.
# Decision 2: What log level? INFO by default — no structured format.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
_log = logging.getLogger(__name__)

# Decision 3: Which errors are retryable? Must maintain this list manually.
_RETRYABLE = {"RateLimitError", "APITimeoutError", "APIConnectionError"}

# Decision 4: How many retries? Hardcoded — no config file integration.
_MAX_ATTEMPTS = 3

# Decision 5: What backoff strategy? Exponential chosen — but what base delay?
_BASE_DELAY_S = 1.0

# Decision 6: What max delay? Arbitrary cap.
_MAX_DELAY_S = 30.0


@dataclass
class RunResult:
    # Decision 7: What fields does the result object need? Every field is a choice.
    run_id: str
    success: bool
    output: dict | None
    error: str | None
    error_type: str | None
    duration_ms: int
    retry_attempts: int
    # Decision 8: Token cost — how to calculate? No LangChain callback integration.
    token_cost_estimate_usd: float
    audit_log: list[dict] = field(default_factory=list)


def _is_retryable(exc: Exception) -> bool:
    # Decision 9: Check by class name — fragile if Anthropic renames errors.
    return type(exc).__name__ in _RETRYABLE


def _validate_input(data: dict) -> None:
    # Decision 10: Validate manually — no Pydantic schema enforcement here.
    # Decision 11: Which fields are required? Must enumerate by hand.
    required = [
        "application_id", "applicant_name", "applicant_age",
        "policy_type", "coverage_amount_usd", "credit_score",
        "claims_history_count", "risk_factors",
    ]
    for f in required:
        if f not in data:
            raise ValueError(f"Missing required field: {f}")
    # Decision 12: Type checks? Skipping — too much boilerplate.
    # Decision 13: Range checks on credit_score, age? Skipping for now.


def _validate_output(result: dict) -> None:
    # Decision 14: What output fields are required?
    required = ["decision", "risk_tier", "adjusted_premium_usd", "rationale"]
    for f in required:
        if f not in result:
            raise ValueError(f"Output missing required field: {f}")
    # Decision 15: Type-check output fields? Skip.
    # Decision 16: Validate enum values for decision/risk_tier? Skip.


async def run_underwriting(input_data: dict) -> RunResult:
    # Decision 17: Generate run_id here or let caller supply it?
    run_id = str(uuid.uuid4())
    start_ts = time.monotonic()
    audit: list[dict] = []

    # Decision 18: Emit audit event at start?
    audit.append({"event": "run_start", "run_id": run_id, "ts": time.time()})
    _log.info("run_start run_id=%s", run_id)

    try:
        _validate_input(input_data)
    except ValueError as exc:
        duration_ms = int((time.monotonic() - start_ts) * 1000)
        audit.append({"event": "input_invalid", "error": str(exc)})
        return RunResult(
            run_id=run_id, success=False, output=None,
            error=str(exc), error_type="ValueError",
            duration_ms=duration_ms, retry_attempts=0,
            token_cost_estimate_usd=0.0, audit_log=audit,
        )

    # Decision 19: Rebuild graph per call or cache it?
    from .graph import build_graph  # noqa: PLC0415
    graph = build_graph()

    last_exc: Exception | None = None
    result: dict | None = None

    for attempt in range(_MAX_ATTEMPTS):
        try:
            result = await graph.ainvoke(input_data)
            break
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            audit.append({"event": "attempt_failed", "attempt": attempt, "error": str(exc)})
            if not _is_retryable(exc):
                _log.error("non_retryable run_id=%s error=%s", run_id, exc)
                break
            # Decision 20: Cap delay at max — easy to forget.
            delay = min(_BASE_DELAY_S * (2**attempt), _MAX_DELAY_S)
            _log.warning("retry attempt=%d delay=%.1fs run_id=%s", attempt + 1, delay, run_id)
            await asyncio.sleep(delay)

    duration_ms = int((time.monotonic() - start_ts) * 1000)

    if result is None:
        audit.append({"event": "run_failed", "run_id": run_id})
        return RunResult(
            run_id=run_id, success=False, output=None,
            error=str(last_exc), error_type=type(last_exc).__name__ if last_exc else None,
            duration_ms=duration_ms, retry_attempts=_MAX_ATTEMPTS,
            token_cost_estimate_usd=0.0, audit_log=audit,
        )

    try:
        _validate_output(result)
    except ValueError as exc:
        audit.append({"event": "output_invalid", "error": str(exc)})
        return RunResult(
            run_id=run_id, success=False, output=None,
            error=str(exc), error_type="ValueError",
            duration_ms=duration_ms, retry_attempts=1,
            # Decision 21: Cost = 0 because token counts aren't captured.
            token_cost_estimate_usd=0.0, audit_log=audit,
        )

    # Decision 22: Cost tracking not implemented — would need callback integration.
    audit.append({"event": "run_complete", "run_id": run_id, "duration_ms": duration_ms})
    _log.info("run_complete run_id=%s duration_ms=%d", run_id, duration_ms)

    return RunResult(
        run_id=run_id, success=True, output=result,
        error=None, error_type=None,
        duration_ms=duration_ms, retry_attempts=1,
        token_cost_estimate_usd=0.0, audit_log=audit,
    )
