# Decision Log — Path B (With Platform)

**Agent:** Insurance Underwriting  
**Approach:** Factory-scaffolded, harness-wrapped — platform handles all operational concerns  
**Total decisions:** 10

---

## Schemas (Decisions 1–2)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 1 | Input schema fields? | Guided by domain + factory template | Template eliminates structural choices |
| 2 | Output schema fields? | Driven by business requirements only | Platform handles validation automatically |

## Business Logic (Decisions 3–5)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 3 | Node decomposition? | 2 nodes: assess_risk + decide | Clear separation of LLM concerns |
| 4 | Prompt structure? | Domain-specific — actual business content | No operational prompts needed |
| 5 | Structured output model for decide? | Pydantic `_DecisionOutput` inlined in nodes | Standard LangChain pattern |

## Harness Configuration (Decisions 6–8)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 6 | Retry strategy? | `config/harness.yaml` — exponential | Platform provides all strategies |
| 7 | Retry attempts and delays? | YAML config — tunable without code change | Standard defaults work for most cases |
| 8 | Cost tracking model prices? | YAML config — current Sonnet pricing | Update in one place for all agents |

## Integration (Decisions 9–10)

| # | Decision | Choice Made | Uncertainty |
|---|---|---|---|
| 9 | Pass input/output schemas to harness? | Yes — `UnderwritingInput`, `UnderwritingDecision` | Enforced by harness constructor |
| 10 | Config path? | Default `config/harness.yaml` | Standard across all agents in series |

---

**Build time (estimated):** 2 hours  
**Uncertain decisions (required research):** 2  
**Decisions eliminated by platform:** 25
