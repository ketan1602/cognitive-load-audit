from __future__ import annotations

import tempfile
from pathlib import Path

from measurement.cognitive_load_index import CognitiveLoadIndex
from measurement.decision_logger import DecisionLogger
from measurement.doc_burden_counter import DocBurdenCounter

_PATH_A = {
    "total_decisions": 35,
    "platform_decisions": 0,
    "uncertain_decisions": 12,
    "time_to_deploy_hours": 8,
    "documentation_burden_lines": 140,
}
_PATH_B = {
    "total_decisions": 10,
    "platform_decisions": 8,
    "uncertain_decisions": 2,
    "time_to_deploy_hours": 2,
    "documentation_burden_lines": 8,
}


def test_cli_path_a_is_100():
    result = CognitiveLoadIndex().calculate(_PATH_A, _PATH_B)
    assert result["path_a"]["cognitive_load_index"] == 100.0


def test_cli_path_b_lower_than_a():
    result = CognitiveLoadIndex().calculate(_PATH_A, _PATH_B)
    assert result["path_b"]["cognitive_load_index"] < 100.0


def test_cli_reduction_positive():
    result = CognitiveLoadIndex().calculate(_PATH_A, _PATH_B)
    assert result["reduction_pct"] > 0


def test_decision_logger_records_decisions():
    logger = DecisionLogger()
    log = logger.start_path("path_a")
    log.add("Logging", "Which framework?", "stdlib logging", uncertainty="many options")
    log.add("Retry", "Max attempts?", "3", uncertainty="arbitrary")
    assert log.total == 2
    assert log.uncertain_count == 2


def test_decision_logger_platform_count():
    logger = DecisionLogger()
    log = logger.start_path("path_b")
    log.add("Retry", "Strategy?", "platform config", platform_provided=True)
    log.add("Schema", "Input fields?", "domain-driven")
    assert log.platform_count == 1
    assert log.total == 2


def test_doc_burden_counter_counts_comments():
    counter = DocBurdenCounter()
    with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
        f.write("# comment\nx = 1\n# another\ny = 2\n")
        tmp = Path(f.name)
    counts = counter.count_file(tmp)
    tmp.unlink()
    assert counts["comment_lines"] == 2
    assert counts["code_lines"] == 2


def test_doc_burden_counter_directory():
    counter = DocBurdenCounter()
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "a.py").write_text("# doc\nx = 1\n")
        (Path(d) / "b.py").write_text("y = 2\nz = 3\n")
        counts = counter.count_directory(d)
    assert counts["comment_lines"] == 1
    assert counts["code_lines"] == 3
