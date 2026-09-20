# Build Notes — Path B (With Platform)

**First-person narrative of building the same insurance underwriting agent using the platform.**

---

## Hour 1 — Schemas and Nodes

Started by defining the I/O schemas. The factory template told me exactly what fields to include — `application_id`, typed inputs, structured output. No guessing.

Wrote the two LangGraph nodes. These are pure business logic: the prompts are about insurance underwriting, not about logging or retrying. This felt different from Path A. I was thinking about the domain, not infrastructure.

## Hour 1 — Graph

The graph is three lines after imports:
```
assess_risk → decide → END
```

Same as Path A. Identical. The graph is unchanged — it was never the problem.

## Hour 2 — Harness Setup

```python
def build_harness() -> AgentHarness:
    return AgentHarness(
        graph=build_graph(),
        agent_name="insurance-underwriting",
        agent_version="1.0.0",
        input_schema=UnderwritingInput,
        output_schema=UnderwritingDecision,
        config_path="config/harness.yaml",
    )
```

Done. No retry code. No logging setup. No validation code. No cost tracking.  
The harness handles all of it automatically via the LangChain callback system.

## Hour 2 — Testing

Tests were straightforward. Mock `graph.ainvoke`, call `harness.run()`, assert `result.success == True`. No need to test retry logic, validation logic, or audit logic — that's the harness's job and it has its own test suite.

## What the Platform Eliminated

| Concern | Path A | Path B |
|---|---|---|
| Logging setup | 10 lines, stdlib | 0 lines |
| Retry logic | 25 lines | 0 lines |
| Input validation | 15 lines | 0 lines |
| Output validation | 10 lines | 0 lines |
| Cost tracking | 0 lines (not implemented!) | 0 lines (automatic) |
| Audit trail | 15 lines (incomplete) | 0 lines (complete, structured) |
| Lifecycle tracking | 0 lines (not implemented) | 0 lines (automatic) |

---

**Total uncommitted decisions:** 10  
**Lines of operational code:** 8 (harness_setup.py)  
**Lines of business logic:** ~90 (nodes.py + graph.py)  
**Ratio (ops:business):** 0.09:1
