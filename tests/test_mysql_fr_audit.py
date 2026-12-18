"""Opt-in: run the live 20-FR audit probe against internship_career_portal_test."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.mysql_integration
ROOT = Path(__file__).resolve().parents[1]


def test_live_fr_audit_probe_passes():
    if os.getenv('ICP_MYSQL_INTEGRATION') != '1':
        pytest.skip('Set ICP_MYSQL_INTEGRATION=1 to opt into test-database writes.')
    result = subprocess.run(
        [sys.executable, str(ROOT / 'tests' / 'mysql_fr_audit_probe.py')],
        cwd=ROOT, capture_output=True, text=True, timeout=300,
    )
    failures = [line for line in result.stdout.splitlines() if line.startswith('FAIL')]
    assert result.returncode == 0, '\n'.join(failures) or (result.stdout[-3000:] + result.stderr[-3000:])
