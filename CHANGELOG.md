# Changelog

## [1.0.0] - 2026-09-20

### Added
- `paths/path_a_without_platform/` — insurance underwriting agent built from scratch with 35 annotated decisions
- `paths/path_b_with_platform/` — same agent using `AgentHarness` with 10 decisions
- `measurement/cognitive_load_index.py` — Cognitive Load Index formula and calculator
- `measurement/decision_logger.py` — decision recording and persistence
- `measurement/doc_burden_counter.py` — AST-based documentation burden counter
- `shared/llm.py` — AI Refinery LLM factory (env-var driven, LangGraph compatible)
- `dashboard/` — FastAPI dashboard with 4 pages, server-side SVG charts
- `measurements/cognitive_load_comparison.json` — measurements skeleton (zeros)
