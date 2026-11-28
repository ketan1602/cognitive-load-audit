"""Arm 4, harness_eval: the harness arm plus a domain eval in the verify path.

Everything of the harness arm is unchanged (same loop, limits, policy, scripted approver, operator
block, persona handling, skills). The only addition is a second check inside the verify gate.

What is checked, in order, each time the model tries to finish:
1. Structure (`family.verify_answer`): valid JSON of the schema, cited ids exist, action names are
   known. Retry cap 2.
2. Consistency (`family.consistency_check(scenario, answer, log)`), only after 1 passes: the answer
   against what the run itself observed. The check reads observable data (what the tools return),
   the real tool log (what was actually done) and a declared operator-policy table (for example
   which actions an operator allows). It never reads the planted truth and never says whether the
   answer is correct. Its failure text goes back to the model as the verify-gate message. Cap 3.

What is not checked: whether the diagnosis is right. A wrong answer that is consistent with the
observed data and the policy passes. The caps are separate: structure failures never use the
consistency retries and the other way round. Past either cap the run stops unanswered.
Recorded in the controls: eval_failures, eval_retries, eval_exhausted, structure_failures and
eval_kinds (counts per check kind, no content)."""

from __future__ import annotations

from collections import Counter

from harness_core.kernel.loop import VERIFY_EXHAUSTED, VERIFY_FAILED, VerifyGate
from harness_core.kernel.provider import first_json_object
from harness_core.kernel.tools import CommandResult

from study.arms import harness
from study.arms.base import ArmOutput
from study.arms.eval_kinds import check_kinds

STRUCTURE_RETRIES = 2
EVAL_RETRIES = 3
EXIT_STRUCTURE, EXIT_EVAL = 1, 2


class EvalAnswerCheck:
    """The verify gate's sandbox: structure first, then the family's consistency check."""

    def __init__(self, family, scenario, tap, log) -> None:
        self._family, self._scenario, self._tap, self._log = family, scenario, tap, log
        self.structure_failures = self.eval_failures = 0
        self.kinds: Counter[str] = Counter()

    def run_command(self, cmd: str) -> CommandResult:
        text = self._tap.last_content
        text = first_json_object(text) or text
        ok, message = self._family.verify_answer(self._scenario, text)
        answer = self._family.parse_answer(text) if ok else None
        if answer is None:
            self.structure_failures += 1
            return CommandResult(EXIT_STRUCTURE, stdout=message if not ok else "unreadable answer")
        ok, message = self._family.consistency_check(self._scenario, answer, self._log)
        if ok:
            return CommandResult(0)
        self.eval_failures += 1
        self.kinds.update(check_kinds(message))
        return CommandResult(EXIT_EVAL, stdout=message)

    def close(self) -> None:
        return None


class SplitCapGate(VerifyGate):
    """The kernel gate with one retry cap per failure kind. The kernel counts all failures against
    one budget (their sum); this adds the per-kind caps on top and stops past either."""

    def review(self, res, tracer, add):
        stop = super().review(res, tracer, add)
        if stop is not None:
            return stop
        check = self._sandbox
        spent = check.structure_failures > STRUCTURE_RETRIES or check.eval_failures > EVAL_RETRIES
        return (VERIFY_FAILED, VERIFY_EXHAUSTED) if spent else None


class Evaluator:
    """Builds the gate for one run and reports its counters afterwards."""

    def __init__(self) -> None:
        self._check: EvalAnswerCheck | None = None

    def gate(self, family, scenario, tap, log) -> VerifyGate:
        if family.consistency_check is None:
            raise ValueError(f"family '{family.name}' has no consistency_check")
        self._check = EvalAnswerCheck(family, scenario, tap, log)
        return SplitCapGate(self._check, ["check-answer"], STRUCTURE_RETRIES + EVAL_RETRIES)

    def controls(self) -> dict:
        check = self._check
        exhausted = check.eval_failures > EVAL_RETRIES
        return {
            "eval_failures": check.eval_failures,
            "eval_retries": min(check.eval_failures, EVAL_RETRIES),
            "eval_exhausted": exhausted,
            "structure_failures": check.structure_failures,
            "eval_kinds": dict(check.kinds),
        }


def run(scenario, family, provider, log, persona: str = "expert", **_) -> ArmOutput:
    return harness.run(scenario, family, provider, log, persona, evaluator=Evaluator())
