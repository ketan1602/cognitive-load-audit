"""Process-level facts for the evidence: who claimed with which epoch, what the engine said."""

from harness_core.engine.states import is_terminal
from harness_core.engine.worker import StepContext

from .files import RunFiles


class TimelineActivity:
    """Wraps the bridge activity: records the claim (epoch) and a resume from a checkpoint."""

    def __init__(self, inner, files: RunFiles, store, worker_id: str) -> None:
        self._inner, self._files, self._store, self._worker = inner, files, store, worker_id

    def __call__(self, ctx: StepContext):
        tl, run_id = self._files.timeline, ctx.run_id
        tl.append("claimed", worker=self._worker, epoch=ctx.epoch, attempt=ctx.attempt)
        ref = self._store.latest(run_id)
        if ref is not None:
            saved = self._store.get(ref)
            tl.append(
                "resumed_from_checkpoint",
                worker=self._worker,
                epoch=ctx.epoch,
                checkpoint_steps=saved["steps"],
                tool_attempts=saved["tool_attempts"],
                at_approval=bool(saved["pending"]),
            )
        return self._inner(ctx)


def snapshot(engine, run_id: str) -> dict:
    """Run and wait state names, reason codes and the approver id; never content."""
    run, wait = engine.get_run(run_id), engine.get_wait(run_id)
    return {
        "run_state": run.state,
        "run_reason": run.reason,
        "epoch": run.epoch,
        "terminal": is_terminal(run.state),
        "wait_kind": wait.kind if wait else None,
        "wait_state": wait.state if wait else None,
        "wait_decision": wait.decision if wait else None,
        "wait_approver": wait.approver if wait else None,
    }
