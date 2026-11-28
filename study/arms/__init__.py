"""The arms, one signature: (scenario, family, provider, log) -> ArmOutput."""

from study.arms import bare, harness, harness_eval, plain_loop
from study.features import discover

ARMS = {
    "bare": bare.run,
    "tools": plain_loop.run,
    "harness": harness.run,
    "harness_eval": harness_eval.run,
}
CORE_ARMS = tuple(ARMS)  # the four arms every scenario family supports without extra setup
ARMS.update(discover())  # feature arms (memory, subagents, mcp, sandbox, yolo, ...)
DEFAULT_ARMS = ("bare", "tools", "harness")  # harness_eval is opt-in
