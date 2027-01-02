"""The enforced loop end to end (docs/work/enforced-loop, track P).

Not built yet: each test below is a strict xfail, so the track that builds it must replace the placeholder with the
criterion's real test. AC-15 asserts the first thing it needs. What AC-10 needs exists (track B), so it can only say that
the replay is not written; docs/work/enforced-loop/evidence/track-b/demo.py runs the same sequence as a demo.
"""
from __future__ import annotations

from pathlib import Path

import pytest

CLAUDE = Path(__file__).resolve().parents[1]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="not built: the replay of the sequence (track P)")
def test_ac10_the_sequence_of_2027_01_01_is_refused() -> None:
    # enforced-loop/AC-10: placeholder, not the criterion's test
    raise AssertionError("replay contracts/fixtures/loop/dispatch-three-reviews.json here")


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="not built: the move command of track A (track P)")
def test_ac15_an_m_and_an_s_item_reach_the_builder() -> None:
    # enforced-loop/AC-15: placeholder, not the criterion's test
    assert (CLAUDE / "scripts" / "loop_move.py").is_file()
