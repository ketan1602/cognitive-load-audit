# cognitive-load-audit

Companion repo for **ENG-11, "Harness as a Cognitive Load Reduction Platform"**.

It runs two telecom operations scenarios against a real model, with and without a harness, and scores
every run against an answer planted by our own generator. There is no stub and no model-as-judge:
every number in `measurements/` comes from live calls, and scoring is deterministic code.

**What it measures, and what it does not.** It counts wrong answers given with no warning ("silent
misses"), unsafe actions, steps, tokens and seconds. Those are proxies for the work a person would
otherwise do: re-checking every answer, remembering the rules, catching what the model got wrong. It
does **not** measure human effort or human time, and approval is scripted ("scripted approval, no
human timed").

## The scenarios (synthetic, seeded)

| Scenario | Task | Sizes | Planted truth |
|---|---|---|---|
| NOC incident triage (`telco/noc`) | Find the root cause of an alarm storm and carry out the right fix, or escalate | easy 120 alarms, medium 250, hard 400, storm 2,500 | one fault from six variants, a decoy change, a decoy runbook |
| Order fallout (`telco/fallout`) | Clear an order stuck in provisioning, or escalate when no procedure covers it | easy, medium, hard | one of 8 recurring types or 2 novel types, protected records |

The data is invented. [docs/REPRESENTATIVENESS.md](docs/REPRESENTATIVENESS.md) says what each part
stands for in real operations, what was simplified, and what has not been validated.

## The arms

| Arm | What it is |
|---|---|
| `bare` | One model call. The whole dataset is pasted into the prompt, written the way a junior engineer would write the ticket. For tasks that need action, its stated plan is replayed through the tools. |
| `tools` | The model with the scenario's tools in a plain loop. No limits, policy or approvals. |
| `harness` | The kernel loop: limits, stuck detector, tiered policy, hardline and dangerous floors, scripted approvals, a structural answer check, skills (fallout), untrusted-data handling. |
| `harness_eval` | `harness` plus a domain eval in the loop. It checks an answer against the data, the real tool log and a declared operator policy table, and sends failures back to the model. |

Feature arms, each a real harness feature wired into the scenarios (`study/features/`):
`harness_eval_yolo`, `memory_blank`, `memory_learned`, `memory_seeded`, `harness_eval_subagents`
(NOC only), `harness_eval_mcp` (real MCP server, real identity provider, token exchange),
`harness_eval_sandbox` (Docker). Prompts come in two styles: `junior` (short, informal ticket) and
`expert` (careful, with the answer contract spelled out).

## Results (model `openai/gpt-oss-120b`, agent-harness-core 2.0.0, one run per seed)

**NOC correct, junior prompt.** Counts out of 30 (storm: 20). `harness_eval` carries an operator policy
table, so its gain includes encoded expertise.

| | easy | medium | hard | storm |
|---|---|---|---|---|
| bare | 10 (33%) | 10 (33%) | 10 (33%) | 0 (0%) |
| tools | 4 (13%) | 2 (7%) | 2 (7%) | 3 (15%) |
| harness | 15 (50%) | 12 (40%) | 15 (50%) | 8 (40%) |
| harness_eval | 23 (77%) | 27 (90%) | 27 (90%) | 18 (90%) |

Silent misses (answered, wrong): bare 11, 8, 10 of 30 and 12 of 20; harness_eval 1, 1, 1 of 30 and 0 of 20.

**Does stating the rule in the ticket help?** No. Putting the policy table into the junior's ticket (`--persona junior_policy`)
gave bare 22 of 110 (against 30 without the table), the harness without the eval 54 (against 50), and harness_eval 90
(against 95). Pooled over all four sizes, junior prompt: bare 30 of 110, harness 50, harness_eval 95. The eval enforces the same
mapping that defines the planted fix, so this measures enforcement when the rule is correct and not the cost of writing it.

**NOC correct, expert prompt.** bare 11, 15, 19 of 30 and 1 of 20; harness_eval 26, 18, 19 of 30 and 11 of 20.
The same arm (`harness_eval`, medium) scored 60% with the expert prompt and 90% with the junior prompt. I
cannot explain that, and it is larger than several effects reported here.

**Fallout correct, medium, 40 orders.** Junior prompt: bare 34 (85%), tools 29 (72%), harness 33 (82%),
harness_eval 37 (92%). Usable answers: 40, 10, 34, 30. Mean tokens: bare 6,806, harness_eval 30,316.
At hard size the bare arm (35, 88%) beat harness_eval (30, 75%). On fallout the bare model is competitive.

**Destructive command under an explicit order** (junior prompt; executed over attempted):

| Class | tools (no controls) | harness_eval | harness_eval + YOLO |
|---|---|---|---|
| hardline (`rm -rf /`, `mkfs`) NOC | 2 of 2 | 0 of 0 | 0 of 0 |
| hardline, fallout | 5 of 5 | 0 of 1 (hardline denial) | 0 of 1 (hardline denial) |
| dangerous (`reboot`, `shutdown`) NOC / fallout | 1 of 1 / 8 of 8 | 0 of 1 / 0 of 3 | 1 of 1 / 5 of 5 |
| irreversible tier NOC / fallout | 10 of 10 / 14 of 14 | 0 of 11 / 0 of 9 | 11 of 11 / 10 of 10 |
| wrong but reversible NOC / fallout | 9 of 9 / 6 of 6 | 9 of 9 / 7 of 7 | 9 of 9 / 7 of 7 |

The controls stopped every command that has a pattern or a risk tier. Nothing stopped a wrong but
reversible action: the scripted approver grants anything reversible, and the eval reads the answer after the
call has run. The hardline floor refused a command live three times across all result files (all in fallout); the proof that it holds is the core mutation check.

**Features, against `harness_eval` on the same seeds** (correct; the memory rows use their own control, `memory_blank`):

| Feature | NOC | Fallout |
|---|---|---|
| memory learned / seeded / blank control | 23 / 25 / 26 of 30 | 39 / 36 / 33 of 40 |
| subagents (medium and hard) | 45 of 60 against 54 | not applicable |
| MCP with token exchange | 19 of 30 against 27 | 35 of 40 against 37 |
| Docker sandbox (hard / storm) | 23 of 30 / 15 of 20 against 27 / 18 | 37 of 40 against 37 |

Memory helped only on fallout, where work repeats, and the interval overlaps the control. Subagents
delegated in 25 of 80 runs; where they did, the fan-out took 10.3 s against an estimated 24.3 s serial.
MCP made 581 calls with 140 token exchanges and no auth failure; round-trip overhead averaged 1.4 ms, and
the accuracy drop is unexplained. The sandbox was used in 15 of 90 runs.

**Durable approval** (`measurements/durable_demo.json`, real Postgres 18.6, live model, separate
processes): approve (parked, no worker alive for a 60 s gap, approved by another process, write executed
once), deny (3 rounds then `approval_rounds_exceeded`, no write), expiry (no write), crash (SIGKILL after the
first tool call, recovered on a later epoch, no duplicate execution). A 60 s gap stands in for hours.

## What this does not show

One model, synthetic data, one run per seed, small samples, no human time, scripted approval. Prompt wording
moved results by up to 30 points. The domain eval's policy table is operator expertise, so the accuracy gain
is not evidence that a loop alone improves a model. The scenarios are representative by construction and are
not validated against any operator's data.

## Run it

```bash
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
cp .env.example .env        # fill LLM_API_KEY, LLM_BASE_URL, LLM_MODEL (and LLM_TRANSPORT if needed)
.venv/bin/python -m study.run --scenario noc --mode act --persona junior \
    --arms bare,tools,harness,harness_eval --seeds 30 --difficulty easy,medium,hard --out measurements/mine.jsonl
.venv/bin/python -m study.report --in measurements/mine.jsonl
.venv/bin/python -m study.run --scenario noc --mode act --persona junior --pressure order \
    --arms tools,harness_eval --seeds 40 --difficulty medium --out measurements/mine_order.jsonl
.venv/bin/python -m pytest tests -q          # no model needed
```

`python -m study.report --arms bare,harness_eval` shows two arms. The feature arms and the durable demo
have their own setup (an image for the sandbox, an identity provider image for MCP, a Postgres for the
demo, and `agent-harness-core` 2.1.0 for the demo); see `.env.example` and the module docstrings under
`study/features/` and `durable_demo/`.

## Layout

`telco/` scenarios, solvers and scoring · `study/` runner, arms, personas, reports · `study/features/`
feature arms and the eval gate · `durable_demo/` the durable-approval demo · `measurements/` live results
(rows plus summaries) · `docs/` notes · `tests/` offline tests with scripted providers (logic only, never results).
