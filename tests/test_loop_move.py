"""The status moves of the enforced loop (docs/work/enforced-loop, track A).

Not built yet: each test below asserts the first thing its criterion needs, and is a strict xfail, so the track that
builds it must replace the placeholder with the criterion's real test.
"""
from __future__ import annotations

from pathlib import Path

import pytest

CLAUDE = Path(__file__).resolve().parents[1]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="not built: scripts/loop_move.py (track A)")
def test_ac4_the_move_to_reviewed() -> None:
    # enforced-loop/AC-4: placeholder, not the criterion's test
    assert (CLAUDE / "scripts" / "loop_move.py").is_file()


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="not built: scripts/loop_move.py (track A)")
def test_ac5_the_move_to_locked() -> None:
    # enforced-loop/AC-5: placeholder, not the criterion's test
    assert (CLAUDE / "scripts" / "loop_move.py").is_file()
