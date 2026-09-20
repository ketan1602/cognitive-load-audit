# Build Notes — Path A (Without Platform)

**First-person narrative of building the insurance underwriting agent from scratch.**

---

## Day 1 — Scaffolding

Started with a blank directory. First question: how do I structure this? Looked at 3 different LangGraph examples. Each uses a different convention for state. Chose TypedDict because it seems most common, but I'm not sure if I need `Annotated` for list fields.

Spent 45 minutes deciding on the logging setup. Wanted structured logs but structlog requires another dependency decision (JSON renderer? console renderer? custom processor chain?). Fell back to stdlib `logging` with a format string. Will fix later.

## Day 1 — Nodes and Graph

Wrote `assess_risk_node` and `decide_node`. Used `with_structured_output` for the decision node — this was straightforward. The `assess_risk_node` returns raw text, which means the decide node receives unstructured input.

Realised I need to handle the case where `risk_assessment` is empty (first run, cold start). Added a `.get(..., "")` guard. This is the kind of defensive code that piles up.

## Day 1 — Runner

The runner was the hardest part. Questions I had to resolve:

1. **Retry logic**: Exponential backoff, but what base delay? Found an old Stack Overflow answer suggesting 1 second. Went with that.
2. **Error classification**: Which exceptions are retryable? Looked up Anthropic Python SDK docs. Found `RateLimitError`, `APITimeoutError`, `APIConnectionError`. Hardcoded them. Will miss any I forgot.
3. **Input validation**: Pydantic would be clean but then I need to decide on the schema separately from the runner. Wrote manual validation to keep it in one place. Now it's duplicated across runner and caller.
4. **Cost tracking**: Couldn't figure out how to get token counts from LangGraph callbacks. Left as `0.0` with a comment. Will "fix later."

## Day 2 — Testing

Writing tests revealed the `build_graph()` per-call problem. Each test invokes the full LangGraph compile step. Mocking the graph was non-obvious — had to patch `paths.path_a_without_platform.agent.runner.build_graph`.

Spent 30 minutes figuring out how to mock an async callable in Python. `AsyncMock` wasn't working at first because the graph's `ainvoke` is accessed via import inside the function.

## Things I Would Fix With More Time

- Replace stdlib logging with structlog (JSON format, trace IDs)
- Add Pydantic validation on both input and output
- Implement real token cost tracking via LangChain callbacks
- Add a run timeout (currently hangs forever)
- Cache the compiled graph (not rebuilt per call)
- Persist the audit log to a backing store
- Add lifecycle state tracking (INITIALISING → RUNNING → COMPLETED/FAILED)

---

**Total uncommitted decisions:** 35  
**Lines of operational code:** ~140  
**Lines of business logic:** ~50  
**Ratio (ops:business):** 2.8:1
