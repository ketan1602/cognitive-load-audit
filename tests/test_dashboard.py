from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from httpx import ASGITransport, AsyncClient

from dashboard.app import app


async def test_measurements_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/measurements")
    assert resp.status_code == 200
    data = resp.json()
    assert "path_a" in data
    assert "path_b" in data


async def test_eval_results_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/eval/results")
    assert resp.status_code == 200
    data = resp.json()
    assert "results" in data
    assert "summary" in data
    assert data["summary"]["total"] > 0


async def test_chart_comparison_table():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/charts/comparison-table")
    assert resp.status_code == 200
    assert "image/svg+xml" in resp.headers["content-type"]
    assert b"<svg" in resp.content


async def test_chart_cognitive_load():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/charts/cognitive-load")
    assert resp.status_code == 200
    assert b"<svg" in resp.content


async def test_demo_run_comparison(sample_input):
    from paths.path_a_without_platform.agent.runner import RunResult

    mock_a_result = RunResult(
        run_id="run-a", success=True,
        output={"decision": "approved", "risk_tier": "standard",
                "adjusted_premium_usd": 1950.0, "conditions": [],
                "rationale": "ok", "requires_human_review": False},
        error=None, error_type=None, duration_ms=500,
        retry_attempts=1, token_cost_estimate_usd=0.0, audit_log=[],
    )
    mock_harness = MagicMock()
    mock_harness_result = MagicMock(
        success=True, output=MagicMock(model_dump=lambda: {"decision": "approved"}),
        error=None, duration_ms=300, retry_attempts=1,
        cost_usd=0.001, audit_events=[], lifecycle_states=[],
    )
    mock_harness.run = AsyncMock(return_value=mock_harness_result)

    with (
        patch("dashboard.routes.demo._run_path_a", new_callable=AsyncMock, return_value=mock_a_result),
        patch("dashboard.routes.demo.build_harness", return_value=mock_harness),
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/demo/run", json=sample_input)
    assert resp.status_code == 200
    data = resp.json()
    assert "path_a" in data
    assert "path_b" in data
    assert data["path_a"]["success"] is True
