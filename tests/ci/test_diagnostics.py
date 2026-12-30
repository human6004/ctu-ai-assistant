"""Deliberately fail in a subprocess, never echo its untrusted output."""

import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest


def test_failed_assertion_does_not_print_credentials(tmp_path: Path) -> None:
    marker = secrets.token_hex(24)
    probe = tmp_path / "test_probe.py"
    probe.write_text(
        "import logging, os\n"
        "def test_failure():\n"
        "    value = os.environ['CTU_PROBE']\n"
        "    print(value)\n"
        "    logging.warning(value)\n"
        "    assert value == 'sanitized'\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-c", "pyproject.toml", "-v", str(probe)],
        env={**os.environ, "CTU_PROBE": marker},
        capture_output=True,
        check=False,
    )
    output = result.stdout + result.stderr
    if marker.encode() in output:
        pytest.fail("Sensitive diagnostic output")
    if result.returncode != 1 or b"AssertionError" not in output:
        pytest.fail("Diagnostic probe did not exercise the failure path")
