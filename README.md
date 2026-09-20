# cognitive-load-audit

Article 08 — **Beyond the Model** series.

> Two engineers. Same insurance underwriting agent. Every decision counted.
> Path A builds from scratch — 35+ decisions, 8 hours.
> Path B uses the platform — 10 decisions, 2 hours.

---

## What This Demonstrates

Cognitive load reduction measured empirically. Not a theory — a side-by-side comparison of two build paths with every decision logged, every hour tracked, and the resulting Cognitive Load Index calculated.

| Metric | Path A | Path B |
|---|---|---|
| Total decisions | 35 | 10 |
| Uncertain decisions | 12 | 2 |
| Deploy time | 8 hours | 2 hours |
| Ops:Business code ratio | 2.8:1 | 0.09:1 |
| Token cost tracking | ✗ (always 0) | ✓ (automatic) |
| Lifecycle state history | ✗ | ✓ |

---

## Installation

```bash
pip install -e ".[dev]"
```

Requires an Accenture AI Refinery API key:

```bash
cp .env.example .env
# edit .env and set AIREFINERY_API_KEY
```

Model catalog: https://sdk.airefinery.accenture.com/distiller/model_catalog/

---

## Run the Dashboard

```bash
uvicorn dashboard.app:app --reload --port 8000
```

Open http://localhost:8000 — four pages: Overview, Demo, Metrics, Eval.

---

## Project Structure

```
paths/
├── path_a_without_platform/   # Agent built from scratch — all ops manual
│   ├── agent/                 # schemas, nodes, graph, runner
│   ├── decision_log.md        # 35 decisions, fully annotated
│   └── build_notes.md
└── path_b_with_platform/      # Same agent, factory-scaffolded + harness-wrapped
    ├── agent/                 # schemas, nodes, graph, harness_setup
    ├── decision_log.md        # 10 decisions
    └── build_notes.md

measurement/
├── cognitive_load_index.py    # CLI formula and calculator
├── decision_logger.py         # Records decisions per path
└── doc_burden_counter.py      # Counts comment/docstring lines

measurements/
└── cognitive_load_comparison.json   # Starts at zero — run measurement tools

shared/
└── llm.py                     # AI Refinery LLM factory (env-var driven)

dashboard/
├── app.py                     # FastAPI — 4 routes + static files
├── charts.py                  # Server-side SVG chart generators
└── routes/                    # home, demo, metrics, eval
```

---

## Agent: Insurance Underwriting

**Input:** `application_id`, `applicant_name`, `applicant_age`, `policy_type`,
`coverage_amount_usd`, `credit_score`, `claims_history_count`, `risk_factors`

**Output:** `decision` (approved/declined/referred), `risk_tier`, `adjusted_premium_usd`,
`conditions`, `rationale`, `requires_human_review`

**Graph:** `assess_risk → decide → END`

Identical business logic in both paths. The difference is the operational wrapper.

---

## Foundation

Installs `agent-harness-core` from:
```
git+https://github.com/ketan1602/agent-harness-core.git@v1.0.0
```
