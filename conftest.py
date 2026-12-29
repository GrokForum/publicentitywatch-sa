"""Every test session runs the POPIA gate before any selected test."""
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "pipeline"))
import build_site  # noqa: E402
import popia_gate  # noqa: E402


def pytest_sessionstart(session):
    errors = popia_gate.check_repo()
    if not errors:
        errors = popia_gate.check_data()
    if not errors:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            try:
                build_site.build(out)
            except SystemExit as exc:
                errors = [str(exc)]
            else:
                errors = popia_gate.check_site(out)
    if errors:
        session.config.get_terminal_writer().line("\n".join(["POPIA gate failed:"] + errors), red=True)
        pytest.exit("POPIA gate failed; tests stopped.", returncode=1)
