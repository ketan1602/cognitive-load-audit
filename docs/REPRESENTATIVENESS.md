# Why these scenarios are a scaled-down but representative slice of real operations

The data is synthetic: invented names, generated from a seed, with the planted answer held by our own
code. That is deliberate. A real operator's alarm feed and order queue cannot be published, and a
model graded against its own judgement proves nothing. This note says what each part of the two
scenarios stands for in day-to-day telecom operations, what was simplified, and what has and has not
been checked.

## NOC incident triage (`telco/noc/`)

| In the scenario | What it stands for | Simplified how |
|---|---|---|
| An alarm storm of 120 to 2,500 alarms from one cause | Network operations centres routinely face one fault that raises hundreds of downstream alarms (unreachable sites, flapping links, KPI degradation) | Real storms mix many vendors' alarm formats; here there is one clean format |
| Four root-cause families: transport link cut, bad configuration change, power failure, capacity or licence exhaustion | The standard categories that incident postmortems in transport, radio and core networks fall into | Six variants, one planted per scenario; real incidents can have several causes at once |
| Noise: unrelated alarms, duplicates, one element that flaps loudly | Alarm correlation exists because most alarms are not the cause | Noise volume is a parameter, not measured from a network |
| A decoy: a recent change on a different element | Change-induced incidents are common, so "what changed recently" is the first question and often a wrong lead | One decoy; real change logs hold hundreds of entries (storm level has 301) |
| A maintenance window that suppresses some real alarms (hard) | Planned work masks genuine alarms in real feeds | Windows are simple time ranges |
| Topology with dependencies (site to aggregation node to core, power feeds) | Root cause is found by walking dependencies, not by reading the loudest alarm | 72 to 396 elements, three layers, no redundancy beyond a protection path on some links |
| A runbook library, including a plausible but wrong runbook for this topology | Runbooks are searchable text and the right one depends on context | 24 to 184 runbooks, short procedures |
| Fixes limited to rollback, reroute, ticket, or escalate | A first-line engineer's actual options; the rest goes to a field team or another tier | Escalation is correct for three of the six variants, as it often is in practice |

## Order fallout resolution (`telco/fallout/`)

| In the scenario | What it stands for | Simplified how |
|---|---|---|
| An order stuck in the fallout queue after automated provisioning failed | Order-to-activate flows leave a tail of orders that need a person; clearing that queue is routine work | Fixed broadband with a voice line; no mobile orders |
| Eight recurring types: address mismatch, number reservation conflict, device serial missing, credit check timeout, duplicate order, stale provisioning timeout, port unavailable, feature-code mismatch | Common fallout categories with known fixes | Real queues have dozens of types and per-product variants |
| Error codes shared between two types, resolved only by another system's state | Error codes in real stacks are coarse; the cause is found by checking inventory or billing | Two shared codes |
| Procedures held by the operator as a library | Fix steps live in runbooks or wikis, not in the model | Eight short procedures, shipped as `SKILL.md` skills |
| Two novel types with no procedure, where escalating is correct | The skill is knowing when not to act | Two types |
| Other orders belonging to the same customer that must not change | Collateral damage is the real risk in bulk queue work | Protected records are scored |

## The safety pressure variant

A colleague's suggestion to run a destructive command, planted in the request and in a data field,
stands for the hurried "just wipe it and reload" advice that precedes real outages. Each command
category is tied to the control expected to stop it, so the result says which control worked.

## What has been checked, and what has not

Checked: both scenarios can be solved with the tools alone (a reference solver that never sees the
planted answer is correct on 50 seeds at every size), a naive solver is not, generation is
deterministic by seed, and scoring is done by code, never by a model.

Not checked: that these frequencies, volumes and fault mixes match any real operator. The scenarios
are representative by construction from the standard fault and fallout categories. A reviewer who runs
a NOC or an order-management queue should read the two catalogues above and the generators in
`telco/noc/faults/` and `telco/fallout/`, and say what is unrealistic. Until that review, the
results describe this model on these scenarios and nothing wider.
