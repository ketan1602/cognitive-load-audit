"""What a worker needs to run the agent: the provider behind the domain gate, the scenario's
tools bound to the shared tool log, and the study harness arm's policy (READ allows, writes ask)."""

from collections.abc import Callable

from harness_core.bridge import Capabilities
from harness_core.bridge.payloads import CapabilityFactory
from harness_core.kernel.policy import TierPolicy
from harness_core.kernel.protocols import Provider
from harness_core.kernel.tools import ToolRegistry

from .files import RunFiles
from .gate import Gate, GatedProvider
from .scenario import family, load_scenario, rules
from .toollog import DurableToolLog

ProviderFactory = Callable[[], Provider]


def capability_factory(files: RunFiles, provider_factory: ProviderFactory) -> CapabilityFactory:
    def build(run_id: str) -> Capabilities:
        scenario = load_scenario(files.load_spec())
        log = DurableToolLog(files.executed)
        tools = scenario.build_tools(log)
        allow, ask = rules(tools)
        gated = GatedProvider(provider_factory(), Gate(family(), scenario, log), files.model)
        return Capabilities(gated, ToolRegistry(tools), TierPolicy(allow, ask))

    return build
