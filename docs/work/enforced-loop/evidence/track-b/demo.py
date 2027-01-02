"""Track B demo: the sequence of 2027-01-01 (contracts/fixtures/loop/dispatch-three-reviews.json) through the real
`guard.py --dispatch` process, against a temp harness and a temp repo. Nothing real is read or written.

    python demo.py        (prints the three passes; the saved output is demo.txt)

Pass 1: tagged, `loop.from` a past date. Pass 2: as sent, without tags, same config. Pass 3: tagged, `loop.from` null.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "contracts" / "work-item.lifecycle.v1.json").is_file())
sys.path[:0] = [str(ROOT / "tests"), str(Path(__file__).resolve().parent)]
import test_loop_dispatch as t  # noqa: E402

if not hasattr(t, "World"):         # until the proposed tests replace the placeholders in tests/
    del sys.modules["test_loop_dispatch"]
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import test_loop_dispatch as t  # noqa: E402

CALLS = json.loads((t.FIXTURES / "dispatch-three-reviews.json").read_text(encoding="utf-8"))["calls"]


def replay(title: str, day: str | None, tagged: bool) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        world = t.World(Path(tmp))
        world.switch(day)
        for name in ("item-a", "item-b"):
            world.item(name, fm=t.COUNTED)
        print(f"\n== {title}")
        designer = None
        for n, call in enumerate(CALLS, start=1):
            if call["body"].startswith("Review item-a again"):
                world.item("item-a", fm=t.COUNTED, extra="\nfixed after the first review\n")    # what the fix message led to
            if call["tool"] == "SendMessage":
                event = t.message(world, "d1", call["body"])
            else:
                tag = (call["tag"] or "").replace("D:/repo/Lib/example", world.repo.as_posix())
                event = world.launch(call["agent"], f"{tag}\n{call['body']}" if tagged else call["body"])
            reason = world.ask(event)
            if designer is None:
                designer = event
                world.started(event, "d1")      # the designer runs in both histories; its messages follow
            shown = (reason or "allowed").replace(world.repo.as_posix(), "<repo>")
            print(f"{n}. {call['tool']:<11} {call['agent']:<8} {call['body']:<40} {shown}")
            if tagged and day:
                assert (reason is None) == (call["tagged"] == "allow"), call
        print("   log:")
        for line in world.log():
            print(f"   {line['outcome']:<12} {str(line['mode']):<13} {str(line['agent']):<8} "
                  f"{line.get('reason', '').replace(world.repo.as_posix(), '<repo>')[:110]}")


replay("tagged, loop.from 2026-01-01: the second review and the builders are refused", "2026-01-01", True)
replay("as sent (no tags), loop.from 2026-01-01", "2026-01-01", False)
replay("tagged, loop.from null (the live value): all allowed, logged as would-refuse", None, True)
