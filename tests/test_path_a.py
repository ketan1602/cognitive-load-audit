from __future__ import annotations

from unittest.mock import AsyncMock, patch

from paths.path_a_without_platform.agent.runner import RunResult, run_underwriting

_GRAPH_MOD = "paths.path_a_without_platform.agent.graph.build_graph"


async def test_successful_run(sample_input, sample_graph_output):
    mock_graph = AsyncMock()
    mock_graph.ainvoke = AsyncMock(return_value=sample_graph_output)
    with patch(_GRAPH_MOD, return_value=mock_graph):
        result = await run_underwriting(sample_input)
    assert isinstance(result, RunResult)
    assert result.success is True
    assert result.output is not None
    assert result.error is None
    assert result.run_id != ""


async def test_missing_required_field():
    bad_input = {"applicant_name": "Jane"}
    result = await run_underwriting(bad_input)
    assert result.success is False
    assert "application_id" in (result.error or "")


async def test_non_retryable_error_stops_immediately(sample_input):
    mock_graph = AsyncMock()
    mock_graph.ainvoke = AsyncMock(side_effect=ValueError("schema mismatch"))
    with patch(_GRAPH_MOD, return_value=mock_graph):
        result = await run_underwriting(sample_input)
    assert result.success is False
    assert mock_graph.ainvoke.call_count == 1


async def test_retryable_error_exhausts_attempts(sample_input):
    class RateLimitError(Exception):
        pass

    mock_graph = AsyncMock()
    mock_graph.ainvoke = AsyncMock(side_effect=RateLimitError("too many requests"))
    with (
        patch(_GRAPH_MOD, return_value=mock_graph),
        patch("paths.path_a_without_platform.agent.runner._RETRYABLE", {"RateLimitError"}),
        patch("asyncio.sleep", new_callable=AsyncMock),
    ):
        result = await run_underwriting(sample_input)
    assert result.success is False


async def test_audit_log_populated(sample_input, sample_graph_output):
    mock_graph = AsyncMock()
    mock_graph.ainvoke = AsyncMock(return_value=sample_graph_output)
    with patch(_GRAPH_MOD, return_value=mock_graph):
        result = await run_underwriting(sample_input)
    assert len(result.audit_log) >= 2
    events = [e["event"] for e in result.audit_log]
    assert "run_start" in events
    assert "run_complete" in events


async def test_cost_always_zero(sample_input, sample_graph_output):
    mock_graph = AsyncMock()
    mock_graph.ainvoke = AsyncMock(return_value=sample_graph_output)
    with patch(_GRAPH_MOD, return_value=mock_graph):
        result = await run_underwriting(sample_input)
    assert result.token_cost_estimate_usd == 0.0
