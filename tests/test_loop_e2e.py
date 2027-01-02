"""The enforced loop end to end (docs/work/enforced-loop, track P).

Not built yet: each test below asserts the first thing its criterion needs, and is a strict xfail, so the track that
builds it must replace the placeholder with the criterion's real test.
"""
from __future__ import annotations

from pathlib import Path

import pytest

CLAUDE = Path(__file__).resolve().parents[1]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="not built: the dispatch check of track B (track P)")
def test_ac10_the_sequence_of_2027_01_01_is_refused() -> None:
    # enforced-loop/AC-10: placeholder, not the criterion's test
    assert (CLAUDE / "scripts" / "loop_dispatch.py").is_file()


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="not built: the move command of track A (track P)")
def test_ac15_an_m_and_an_s_item_reach_the_builder() -> None:
    # enforced-loop/AC-15: placeholder, not the criterion's test
    assert (CLAUDE / "scripts" / "loop_move.py").is_file()
