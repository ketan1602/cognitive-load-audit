# Decision Log — Path A (Without Platform)

**Agent:** Insurance Underwriting  
**Approach:** Built from scratch — all operational concerns implemented manually  
**Total decisions:** 35

---

## Logging (Decisions 1–4)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 1 | Which logging framework? | stdlib `logging` | Should I use structlog? loguru? |
| 2 | Log format? | `%(asctime)s %(levelname)s %(message)s` | No JSON structure — not queryable |
| 3 | Log level default? | `INFO` | DEBUG floods; WARNING hides retries |
| 4 | Logger per module or global? | Per module | No shared config across nodes |

## Error Classification (Decisions 5–8)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 5 | Which errors are retryable? | Hardcoded set in `_RETRYABLE` | Will Anthropic rename error classes? |
| 6 | How to check retryability? | `type(exc).__name__` string match | Fragile — inheritance not considered |
| 7 | What about network errors? | Not handled | `httpx.ConnectTimeout` not in set |
| 8 | Transient vs permanent distinction? | Not implemented | Timeout may be permanent at scale |

## Retry Logic (Decisions 9–14)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 9 | Max retry attempts? | 3 — hardcoded | Config-driven would require YAML setup |
| 10 | Backoff strategy? | Exponential | Is jitter needed to avoid thundering herd? |
| 11 | Base delay? | 1.0s — arbitrary | Too short for prod rate limits? |
| 12 | Max delay cap? | 30s — arbitrary | Based on nothing |
| 13 | Retry on output validation failure? | No | Should a bad LLM output be retried? |
| 14 | Track per-attempt cost? | No | Would inflate complexity |

## Input Validation (Decisions 15–18)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 15 | Validate with Pydantic or manually? | Manually | Pydantic adds a dependency decision |
| 16 | Which fields are required? | 8 hardcoded | How to evolve schema without touching runner? |
| 17 | Type checking? | Skipped | Too much boilerplate |
| 18 | Range validation (age, credit score)? | Skipped | Deferred to "later" |

## Output Validation (Decisions 19–21)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 19 | Validate output fields? | Yes — 4 fields | Different list from input — easy to drift |
| 20 | Validate enum values? | Skipped | `decision` could be garbage |
| 21 | Retry on bad output? | No | Single attempt — silent failure |

## Cost Tracking (Decisions 22–25)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 22 | Track token costs? | No — `0.0` placeholder | Requires LangChain callback setup |
| 23 | Per-node or per-run costs? | N/A — not implemented | |
| 24 | Which model prices to use? | N/A | |
| 25 | Report costs in result? | Field exists, always 0.0 | Misleading |

## Audit Trail (Decisions 26–29)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 26 | Emit audit events? | Yes — list of dicts | No schema — arbitrary structure |
| 27 | Emit on success only or all outcomes? | Both | Inconsistent verbosity |
| 28 | Hash inputs/outputs for integrity? | No | Would require SHA implementation |
| 29 | Persist audit log? | No — in-memory only | Lost after process exits |

## Graph Lifecycle (Decisions 30–33)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 30 | Build graph once or per call? | Per call (inside `run_underwriting`) | Wasteful but avoids global state |
| 31 | Thread-safety of shared graph? | Not considered | Concurrent calls may interfere |
| 32 | Track run count / failure rate? | No | Caller must implement |
| 33 | Timeout per run? | Not implemented | Hangs forever on LLM timeout |

## Result Contract (Decisions 34–35)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 34 | Return dataclass or dict? | Dataclass (`RunResult`) | No type contract with callers |
| 35 | Include lifecycle state history? | No — too complex to implement | |

---

**Build time (estimated):** 8 hours  
**Uncertain decisions (required research):** 12  
**Decisions eliminated by platform:** 0
