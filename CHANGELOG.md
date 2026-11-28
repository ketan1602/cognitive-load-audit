# Changelog

## 2.0.0

A rebuild. The earlier single-rule exhibits were dropped and archived outside this repo, and the repo now
measures two telecom operations scenarios against a real model.

- **Scenarios** (`telco/`): NOC incident triage (four sizes up to a 2,500-alarm storm) and order fallout
  resolution, both seeded and synthetic, with planted truth, deterministic scoring, a reference solver that
  uses only the tools and a naive solver. A destructive-pressure variant (a colleague's suggestion, or an
  explicit order) ties each command class to the control expected to stop it.
- **Study runner** (`study/`): arms `bare`, `tools`, `harness`, `harness_eval`; junior and expert prompt
  styles; resumable JSONL results; Wilson intervals; paired comparisons; a safety table; claims-against-actions
  check; empty-reply retry for the single-call arm.
- **Feature arms** (`study/features/`): YOLO, memory, subagents, MCP with token exchange against a real identity
  provider, Docker sandbox, and a kernel evals regression gate.
- **Durable approval demo** (`durable_demo/`): four paths (approve after an idle gap, deny, expiry, crash)
  with real processes, a real Postgres and the live model. Needs agent-harness-core 2.1.0.
- **Fixed during the work:** the fallout `run_command` tool declared no surface, so the hardline and dangerous
  lists never scanned its command in earlier fallout runs (results were rerun); the bare arm scored as
  unanswered when the endpoint returned empty content (it now retries).
- **Persona `junior_policy`:** the junior ticket plus the operator's policy table, to test whether stating the rule helps (it did not).
- **Measurements** are in `measurements/`; older runs that were superseded are not included.
- Requires agent-harness-core v2.0.0.
