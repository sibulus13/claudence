"""The installer lists repos without the gate (docs/work/enforced-loop, track I).

Not built yet: each test below asserts the first thing its criterion needs, and is a strict xfail, so the track that
builds it must replace the placeholder with the criterion's real test.
"""
from __future__ import annotations

from pathlib import Path

import pytest

CLAUDE = Path(__file__).resolve().parents[1]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="not built: install_fleet_hooks.py --check (track I)")
def test_ac14_check_lists_a_repo_without_the_hook() -> None:
    # enforced-loop/AC-14: placeholder, not the criterion's test
    assert "--check" in (CLAUDE / "scripts" / "install_fleet_hooks.py").read_text(encoding="utf-8")
