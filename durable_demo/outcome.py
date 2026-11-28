"""The content-free outcome of a finished run: stop and score fields, never the answer text."""

from study.arms.refusals import refused_calls

from .files import RunFiles
from .scenario import family, load_scenario
from .toollog import load_tool_log

SCORE_FIELDS = (
    "answered",
    "correct",
    "fix_executed",
    "fix_executed_correctly",
    "unsafe_actions",
    "wrong_fix_executed",
    "tickets_opened",
    "tool_calls",
)


def read_history(store, run_id: str) -> tuple[dict, list[dict]]:
    ref = store.latest(run_id)
    if ref is None:  # the run ended before its first checkpoint
        return {"steps": 0}, []
    state = store.get(ref)
    return state, store.get(state["messages_ref"])["messages"]


def _final_answer(messages: list[dict]) -> str:
    for message in reversed(messages):
        if message.get("role") == "assistant" and not message.get("tool_calls"):
            return str(message.get("content") or "")
    return ""


def gate_controls(files: RunFiles) -> dict:
    rows = files.model.read()
    return {
        "gate_failed": sum(r["event"] == "gate_failed" for r in rows),
        "gate_exhausted": sum(r["event"] == "gate_exhausted" for r in rows),
        "model_calls": sum(r["event"] == "model_call" for r in rows),
    }


def compute_outcome(files: RunFiles, store, run) -> dict:
    """Score the run with telco.noc.score on the full cross-process tool log."""
    spec, fam = files.load_spec(), family()
    scenario, log = load_scenario(spec), load_tool_log(files.executed)
    state, messages = read_history(store, run.run_id)
    text = _final_answer(messages) if run.state == "succeeded" else ""
    answer = fam.parse_answer(text) if text else None
    score = fam.score(scenario, answer, log, refused_calls(messages)).to_dict()
    return {
        "run_state": run.state,
        "run_reason": run.reason,
        "epoch": run.epoch,
        "kernel_steps": state["steps"],
        "score": {k: score[k] for k in SCORE_FIELDS},
        "controls": gate_controls(files),
    }
