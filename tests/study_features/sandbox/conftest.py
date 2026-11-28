"""Fixture of the real-container tests: one NOC storm scenario with its analysis sandbox."""

import pytest
from feat_sandbox_docker_helpers import IMAGE, LIMITS, leftovers

from study.features.sandbox import capability
from study.features.sandbox.config import SandboxSettings
from telco import noc


@pytest.fixture
def noc_box():
    scenario = noc.generate(0, "storm", "act")
    settings = SandboxSettings(IMAGE, 8.0, LIMITS)
    with capability.open_analysis(scenario, "noc", settings) as analysis:
        yield scenario, analysis
    assert leftovers(analysis.provider.owner) == []
