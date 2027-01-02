"""The dispatch check of the enforced loop (docs/work/enforced-loop, track B).

Not built yet: each test below asserts the first thing its criterion needs, and is a strict xfail, so the track that
builds it must replace the placeholder with the criterion's real test.
"""
from __future__ import annotations

from pathlib import Path

import pytest

CLAUDE = Path(__file__).resolve().parents[1]


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="not built: scripts/loop_dispatch.py (track B)")
def test_ac8_the_tag_decides_who_may_be_sent() -> None:
    # enforced-loop/AC-8: placeholder, not the criterion's test
    assert (CLAUDE / "scripts" / "loop_dispatch.py").is_file()


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="not built: scripts/loop_dispatch.py (track B)")
def test_ac9_one_round_per_item() -> None:
    # enforced-loop/AC-9: placeholder, not the criterion's test
    assert (CLAUDE / "scripts" / "loop_dispatch.py").is_file()


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="not built: guard.py --dispatch (track B)")
def test_ac11_a_failure_refuses_by_name() -> None:
    # enforced-loop/AC-11: placeholder, not the criterion's test
    assert "--dispatch" in (CLAUDE / "hooks" / "guard.py").read_text(encoding="utf-8")
