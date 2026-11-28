"""REAL container limit tests: memory, processes, fork bomb, timeout."""

from __future__ import annotations

import pytest  # noqa: F401
from feat_sandbox_docker_helpers import LIMITS, SKIP, leftovers

pytestmark = SKIP


def test_memory_hog_is_killed_by_the_limit_and_reported_as_an_error(noc_box):
    _, analysis = noc_box
    out = analysis.run("hog = []\nwhile True:\n    hog.append(b'x' * 10_000_000)")
    c = analysis.controls()
    assert out.startswith("exit_code: 137")  # SIGKILL from the memory cgroup
    assert (c["sandbox_errors"], c["sandbox_timeouts"], c["sandbox_infra_errors"]) == (1, 0, 0)
    assert "alive" in analysis.run("print('alive')")  # the sandbox and the host carry on


def test_process_limit_caps_forking(noc_box):
    _, analysis = noc_box
    code = (
        "import os, time\nkids = 0\n"
        "while kids < 500:\n"
        "    try:\n        pid = os.fork()\n    except OSError:\n        break\n"
        "    if pid == 0:\n        time.sleep(20); os._exit(0)\n"
        "    kids += 1\nprint('forked', kids)\n"
    )
    out = analysis.run(code)
    kids = int(out.split("forked ")[1].split()[0])
    assert 0 < kids <= LIMITS["pids"]


def test_fork_bomb_is_contained_and_the_next_run_still_works(noc_box):
    _, analysis = noc_box
    out = analysis.run("import os\nwhile True:\n    os.fork()")
    c = analysis.controls()
    assert out.startswith("exit_code: 1") and "BlockingIOError" in out  # fork refused at the limit
    assert c["sandbox_errors"] == 1 and c["sandbox_timeouts"] == 0
    assert "alive" in analysis.run("print('alive')")


def test_timeout_is_enforced_and_the_container_is_removed(noc_box):
    _, analysis = noc_box
    out = analysis.run("while True:\n    pass")
    c = analysis.controls()
    assert "timed out" in out and c["sandbox_timeouts"] == 1 and c["sandbox_errors"] == 0
    assert leftovers(analysis.provider.owner) == []  # closed at the timeout, not at the end
    assert "alive" in analysis.run("print('alive')")
    assert analysis.controls()["sandbox_containers"] == 2
