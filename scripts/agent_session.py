"""Start, list and stop named headed Claude sessions in the WezTerm tab "🤖 io".

    python agent_session.py up <name> [--cwd DIR] [--brief FILE] [--no-rc]
    python agent_session.py down <name>
    python agent_session.py status

Work item: docs/work/agent-session/README.md. Only `wezterm cli` list, spawn, split-pane, set-tab-title and
kill-pane are used, always from this outside process: a pane is never moved (`--move-pane-id` from inside the
terminal crashed it on 2027-01-02, docs/2027-01-02-wezterm-crash-in-terminal-selftest-rca.md).
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

TAB = "\U0001F916 io"
REGISTRY = Path.home() / ".claude" / "state" / "agent-sessions.json"
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
TIMEOUT_S = 15
MIN_COLS, MIN_ROWS = 60, 15  # the smallest pane a session is usable in
CELL_ASPECT = 2.2  # a cell is about this much taller than wide: wider than this ratio means split right


class SessionError(Exception):
    """A refusal or failure the caller reports by its text."""


def wez(args, run):
    argv = ["wezterm", "cli", *args]
    try:
        done = run(argv, capture_output=True, encoding="utf-8", errors="replace", timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        raise SessionError(f"wezterm cli {args[0]} timed out after {TIMEOUT_S} s") from None
    except OSError as err:
        raise SessionError(f"wezterm cli {args[0]} could not start: {err}") from None
    if done.returncode != 0:
        raise SessionError(f"wezterm cli {args[0]} failed: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout


def pane_number(out):
    if not out.strip().isdigit():
        raise SessionError(f"wezterm gave no pane id ({out.strip()!r}): look for a stray pane and close it by hand")
    return int(out)


def live_panes(run):
    return json.loads(wez(["list", "--format", "json"], run))


def load(registry):
    if not registry.exists():
        return {}
    try:
        data = json.loads(registry.read_text(encoding="utf-8"))
        if not (isinstance(data, dict) and all(isinstance(r["pane_id"], int) for r in data.values())):
            raise ValueError("not a map of name to record")
    except (ValueError, KeyError, TypeError) as err:
        raise SessionError(f"registry {registry} is unreadable ({err}): delete it, then close stray panes by hand")
    return data


def save(registry, data):
    registry.parent.mkdir(parents=True, exist_ok=True)
    registry.write_text(json.dumps(data, indent=2), encoding="utf-8")


def live(record, panes):
    """A record is live only while its pane still sits in the agents tab (ids are reused after a restart)."""
    return any(p["pane_id"] == record["pane_id"] and p["tab_title"] == TAB for p in panes)


def claude_argv(name, brief, rc):
    argv = ["claude", "-n", name]
    if rc:
        argv += ["--remote-control", name]
    if brief:
        argv.append(f"Read the brief at {brief} and carry on from it.")
    return argv


def up(name, cwd, brief=None, rc=True, run=subprocess.run, registry=None, here=None):
    registry = registry or REGISTRY
    if not NAME.fullmatch(name or ""):
        raise SessionError(f"name {name!r} must be a lower-case slug (letters, digits, hyphens, at most 40)")
    if brief:
        if not Path(brief).is_file():
            raise SessionError(f"brief {brief} not found")
        brief = Path(brief).resolve().as_posix()
    if not Path(cwd).is_dir():
        raise SessionError(f"folder {cwd} not found")
    panes, records = live_panes(run), load(registry)
    if name in records and live(records[name], panes):
        raise SessionError(f"session {name} is already running in pane {records[name]['pane_id']}")
    command = ["--cwd", cwd, "--", *claude_argv(name, brief, rc)]
    tab = [p for p in panes if p["tab_title"] == TAB]
    if tab:
        target = max(tab, key=lambda p: p["size"]["cols"] * p["size"]["rows"])
        cols, rows = target["size"]["cols"], target["size"]["rows"]
        right = cols >= rows * CELL_ASPECT
        if (cols // 2 < MIN_COLS) if right else (rows // 2 < MIN_ROWS):
            raise SessionError(f"the {TAB} tab is full: its largest pane is {cols}x{rows}; stop a session first")
        side = "--right" if right else "--bottom"
        pane_id = pane_number(wez(["split-pane", "--pane-id", str(target["pane_id"]), side, *command], run))
    else:
        window = next((p["window_id"] for p in panes if p["pane_id"] == here), None)
        where = ["--window-id", str(window)] if window is not None else []
        pane_id = pane_number(wez(["spawn", *where, *command], run))
        try:
            wez(["set-tab-title", "--pane-id", str(pane_id), TAB], run)
        except SessionError as err:
            raise SessionError(f"{err}; the session runs unrecorded in pane {pane_id}: close it by hand") from None
    records = {n: r for n, r in records.items() if live(r, panes)}
    records[name] = {"pane_id": pane_id, "cwd": cwd, "started": datetime.now().isoformat(timespec="seconds")}
    save(registry, records)
    return pane_id


def down(name, run=subprocess.run, registry=None):
    registry = registry or REGISTRY
    panes, records = live_panes(run), load(registry)
    record = records.pop(name, None)
    is_live = record is not None and live(record, panes)
    if is_live:
        wez(["kill-pane", "--pane-id", str(record["pane_id"])], run)
    save(registry, {n: r for n, r in records.items() if live(r, panes)})
    if not is_live:
        raise SessionError(f"session {name} is not running")


def status(run=subprocess.run, registry=None):
    panes = live_panes(run)
    return [{"name": n, **r} for n, r in load(registry or REGISTRY).items() if live(r, panes)]


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # a cp1252 console cannot print every folder name or the tab title
        stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Start, list and stop named headed Claude sessions.")
    sub = parser.add_subparsers(dest="verb", required=True)
    start = sub.add_parser("up")
    start.add_argument("name")
    start.add_argument("--cwd", default=os.getcwd())
    start.add_argument("--brief")
    start.add_argument("--no-rc", action="store_true")
    sub.add_parser("down").add_argument("name")
    sub.add_parser("status")
    args = parser.parse_args(argv)
    try:
        if args.verb == "up":
            here = int(os.environ["WEZTERM_PANE"]) if os.environ.get("WEZTERM_PANE", "").isdigit() else None
            pane_id = up(args.name, args.cwd, args.brief, not args.no_rc, registry=REGISTRY, here=here)
            print(f"session {args.name} started in pane {pane_id}")
        elif args.verb == "down":
            down(args.name, registry=REGISTRY)
            print(f"session {args.name} stopped")
        else:
            for row in status(registry=REGISTRY):
                print(f"{row['name']}\tpane {row['pane_id']}\t{row['cwd']}\t{row['started']}")
    except SessionError as err:
        print(f"agent_session: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
