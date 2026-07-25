"""Tests for the unified dashboard.py entry point."""

import os
import subprocess
import sys
import time

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASHBOARD = os.path.join(PROJECT_ROOT, "dashboard.py")
PYTHON = sys.executable


def test_demo_exits_zero():
    """`dashboard.py --demo` drives the real features and exits 0 quickly."""
    proc = subprocess.run(
        [PYTHON, DASHBOARD, "--demo"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "SELF-TEST PASSED" in proc.stdout
    assert "Traceback" not in (proc.stdout + proc.stderr)


def test_demo_json_summary():
    proc = subprocess.run(
        [PYTHON, DASHBOARD, "--demo", "--json"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0
    assert '"passed": true' in proc.stdout


def test_eof_exits_promptly():
    """Piping /dev/null must exit fast with bounded output (no infinite loop)."""
    start = time.time()
    with open(os.devnull, "rb") as devnull:
        proc = subprocess.run(
            [PYTHON, DASHBOARD],
            cwd=PROJECT_ROOT,
            stdin=devnull,
            capture_output=True,
            text=True,
            timeout=12,
        )
    elapsed = time.time() - start
    assert proc.returncode == 0
    assert elapsed < 10
    assert len(proc.stdout) < 1_000_000


def test_help_exits_zero():
    proc = subprocess.run(
        [PYTHON, DASHBOARD, "--help"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0
    assert "--demo" in proc.stdout


def test_loopback_selftest_api():
    """The self-test helper returns a fully-passing result."""
    sys.path.insert(0, PROJECT_ROOT)
    import dashboard
    r = dashboard.run_loopback_selftest(quiet=True)
    assert r["handshake"] is True
    assert r["transferred"] is True
    assert r["verified"] is True
