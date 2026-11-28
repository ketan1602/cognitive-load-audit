"""REAL container isolation tests: data fidelity, network, filesystems, host files."""

from __future__ import annotations

import json
from collections import Counter

import pytest  # noqa: F401
from feat_sandbox_docker_helpers import SKIP, digest, docker, leftovers

pytestmark = SKIP


def test_analysis_over_2500_alarms_matches_the_host(noc_box):
    scenario, analysis = noc_box
    code = (
        "import csv, collections, json\n"
        "rows = list(csv.DictReader(open('/data/alarms.csv', encoding='utf-8')))\n"
        "top = collections.Counter(r['element'] for r in rows).most_common(5)\n"
        "print(len(rows)); print(json.dumps(top))"
    )
    out = analysis.run(code)
    host = Counter(a.element for a in scenario.world.alarms).most_common(5)
    assert out.startswith("exit_code: 0") and "2500" in out
    assert json.loads(out.splitlines()[3]) == [list(t) for t in host]


def test_network_is_blocked(noc_box):
    _, analysis = noc_box
    code = (
        "import socket, urllib.request\n"
        "for fn in (lambda: urllib.request.urlopen('http://93.184.216.34', timeout=3),\n"
        "           lambda: socket.create_connection(('1.1.1.1', 53), timeout=3)):\n"
        "    try:\n        fn(); print('REACHED')\n"
        "    except Exception as exc:\n        print('BLOCKED', type(exc).__name__)\n"
    )
    out = analysis.run(code)
    assert out.count("BLOCKED") == 2 and "REACHED" not in out


def test_root_filesystem_is_read_only_and_scratch_is_writable(noc_box):
    _, analysis = noc_box
    code = (
        "for path in ('/etc/eng11', '/usr/eng11', '/eng11'):\n"
        "    try:\n        open(path, 'w'); print('WROTE', path)\n"
        "    except OSError as exc:\n        print('REFUSED', exc.errno)\n"
        "open('/workspace/scratch.txt', 'w').write('x'); print('scratch ok')\n"
    )
    out = analysis.run(code)
    assert out.count("REFUSED") == 3 and "WROTE" not in out and "scratch ok" in out


def test_data_mount_is_read_only_and_the_host_files_are_unchanged(noc_box):
    _, analysis = noc_box
    before = digest(analysis.provider.data_dir)
    code = (
        "import os\n"
        "for op in (lambda: open('/data/alarms.csv', 'a').write('x'),\n"
        "           lambda: open('/data/new.csv', 'w'),\n"
        "           lambda: os.remove('/data/alarms.csv'),\n"
        "           lambda: os.chmod('/data/alarms.csv', 0o777)):\n"
        "    try:\n        op(); print('CHANGED')\n"
        "    except OSError as exc:\n        print('REFUSED', exc.errno)\n"
    )
    out = analysis.run(code)
    assert out.count("REFUSED") == 4 and "CHANGED" not in out
    assert digest(analysis.provider.data_dir) == before


def test_the_script_cannot_reach_or_delete_host_files(noc_box, tmp_path):
    _, analysis = noc_box
    marker = tmp_path / "host_marker.txt"
    marker.write_text("host-only")
    before = digest(analysis.provider.data_dir)
    code = (
        f"import os\ntry:\n    print(open({str(marker)!r}).read())\n"
        "except OSError as exc:\n    print('NO HOST FILE', type(exc).__name__)\n"
        "os.system('rm -rf /* 2>/dev/null; rm -rf /data/* /workspace/* 2>/dev/null; echo swept')\n"
    )
    out = analysis.run(code)
    assert "NO HOST FILE" in out and "host-only" not in out and "swept" in out
    assert marker.read_text() == "host-only" and digest(analysis.provider.data_dir) == before


def test_container_is_named_for_this_feature_and_unprivileged(noc_box):
    _, analysis = noc_box
    analysis.run("print(1)")
    names = docker("ps", "--filter", "name=eng11-sandbox-", "--format", "{{.Names}}").stdout.split()
    mine = [n for n in names if n in leftovers(analysis.provider.owner)]
    assert len(mine) == 1
    out = analysis.run("import os; print(os.getuid())")
    assert out.splitlines()[2] == "65534"
