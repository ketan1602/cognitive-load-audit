from __future__ import annotations

from unittest.mock import AsyncMock, patch

from harness_core import HarnessResult
from harness_core.schemas import HarnessConfig

from paths.path_b_with_platform.agent.harness_setup import build_harness


def test_build_harness_returns_agent_harness():
    from harness_core import AgentHarness
    with patch(
        "paths.path_b_with_platform.agent.harness_setup.build_graph",
        return_value=AsyncMock(),
    ):
        harness = build_harness()
    assert isinstance(harness, AgentHarness)


async def test_harness_run_success(sample_input, sample_graph_output):
    mock_graph = AsyncMock()
    mock_graph.ainvoke = AsyncMock(return_value=sample_graph_output)
    config = HarnessConfig(max_retry_attempts=1, retry_base_delay_seconds=0.01)
    with patch(
        "paths.path_b_with_platform.agent.harness_setup.build_graph",
        return_value=mock_graph,
    ):
        harness = build_harness()
        harness._config = config
        harness._retry_policy._config = config
    result = await harness.run(sample_input)
    assert isinstance(result, HarnessResult)
    assert result.success is True
    assert result.output is not None


async def test_harness_never_raises(sample_input):
    mock_graph = AsyncMock()
    mock_graph.ainvoke = AsyncMock(side_effect=RuntimeError("graph exploded"))
    config = HarnessConfig(max_retry_attempts=1, retry_base_delay_seconds=0.01)
    with patch(
        "paths.path_b_with_platform.agent.harness_setup.build_graph",
        return_value=mock_graph,
    ):
        harness = build_harness()
        harness._config = config
        harness._retry_policy._config = config
    result = await harness.run(sample_input)
    assert isinstance(result, HarnessResult)
    assert result.success is False


async def test_harness_tracks_lifecycle_states(sample_input, sample_graph_output):
    mock_graph = AsyncMock()
    mock_graph.ainvoke = AsyncMock(return_value=sample_graph_output)
    config = HarnessConfig(max_retry_attempts=1, retry_base_delay_seconds=0.01)
    with patch(
        "paths.path_b_with_platform.agent.harness_setup.build_graph",
        return_value=mock_graph,
    ):
        harness = build_harness()
        harness._config = config
        harness._retry_policy._config = config
    result = await harness.run(sample_input)
    assert len(result.lifecycle_states) >= 3


async def test_harness_cost_usd_is_float(sample_input, sample_graph_output):
    mock_graph = AsyncMock()
    mock_graph.ainvoke = AsyncMock(return_value=sample_graph_output)
    config = HarnessConfig(max_retry_attempts=1, retry_base_delay_seconds=0.01)
    with patch(
        "paths.path_b_with_platform.agent.harness_setup.build_graph",
        return_value=mock_graph,
    ):
        harness = build_harness()
        harness._config = config
        harness._retry_policy._config = config
    result = await harness.run(sample_input)
    assert isinstance(result.cost_usd, float)
    assert result.cost_usd >= 0.0
