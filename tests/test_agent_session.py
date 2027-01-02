"""Named headed Claude sessions in one WezTerm tab (work item agent-session).

Every test drives scripts/agent_session.py through a fake `wezterm`: no test touches the live terminal
(rules/shell.md, "live workspaces").
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import agent_session as s  # noqa: E402


def pane(pane_id, tab_id, tab_title, cols=200, rows=50, window_id=0):
    return {"window_id": window_id, "tab_id": tab_id, "pane_id": pane_id, "tab_title": tab_title,
            "title": "x", "workspace": "nexus", "size": {"cols": cols, "rows": rows}}


class FakeWez:
    """Answers `wezterm cli ...` from a pane list and records every call."""

    def __init__(self, panes, fail=None, hang=False):
        self.panes, self.calls, self.fail, self.hang, self.next_id = list(panes), [], fail, hang, 90

    def __call__(self, argv, **kwargs):
        assert kwargs.get("timeout"), "every wezterm call carries a timeout"
        assert kwargs.get("encoding") == "utf-8", "pane titles hold emoji: cp1252 cannot read them"
        self.calls.append(argv)
        verb = argv[2]
        if self.hang:
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        if verb == self.fail:
            return subprocess.CompletedProcess(argv, 1, "", "No space for split!")
        out = ""
        if verb == "list":
            out = json.dumps(self.panes)
        elif verb in ("spawn", "split-pane"):
            out, self.next_id = f"{self.next_id}\n", self.next_id + 1
            self.panes.append(pane(int(out), 7, s.TAB if verb == "split-pane" else ""))
        elif verb == "set-tab-title":
            for p in self.panes:
                if p["pane_id"] == int(argv[argv.index("--pane-id") + 1]):
                    p["tab_title"] = argv[-1]
        elif verb == "kill-pane":
            gone = int(argv[argv.index("--pane-id") + 1])
            self.panes = [p for p in self.panes if p["pane_id"] != gone]
        return subprocess.CompletedProcess(argv, 0, out, "")

    def verbs(self):
        return [c[2] for c in self.calls]


@pytest.fixture
def reg(tmp_path):
    return tmp_path / "agent-sessions.json"


def up(wez, reg, name="side-topic", **kw):
    return s.up(name, kw.pop("cwd", str(Path.cwd())), run=wez, registry=reg, here=kw.pop("here", 2), **kw)


def test_ac1_no_agents_tab_makes_one_in_the_callers_window(reg):
    """agent-session/AC-1: without the sessions tab, a new tab is spawned and titled."""
    wez = FakeWez([pane(1, 0, "Nexus", window_id=0), pane(2, 0, "Nexus", window_id=3)])
    pane_id = up(wez, reg, here=2)
    assert wez.verbs() == ["list", "spawn", "set-tab-title"]
    spawn = wez.calls[1]
    assert spawn[spawn.index("--window-id") + 1] == "3"
    assert wez.calls[2][-1] == s.TAB and str(pane_id) in wez.calls[2]


def test_ac1_an_agents_tab_gets_a_new_pane_not_a_new_tab(reg):
    """agent-session/AC-1: with the tab present, its largest pane is split; nothing is moved."""
    wez = FakeWez([pane(1, 0, "Nexus"), pane(5, 7, s.TAB, cols=60), pane(6, 7, s.TAB, cols=150)])
    up(wez, reg)
    assert wez.verbs() == ["list", "split-pane"]
    split = wez.calls[1]
    assert split[split.index("--pane-id") + 1] == "6" and "--right" in split
    assert "--move-pane-id" not in split


def test_ac1_a_tall_pane_is_split_downward(reg):
    """agent-session/AC-1: the split follows the pane's longer side."""
    wez = FakeWez([pane(5, 7, s.TAB, cols=90, rows=60)])
    up(wez, reg)
    assert "--bottom" in wez.calls[1]


def test_ac2_the_session_is_named_and_remote_control_is_on_by_default(reg, tmp_path):
    """agent-session/AC-2: claude starts with the name, Remote Control under that name, and the brief."""
    brief = tmp_path / "brief.md"
    brief.write_text("carry on", encoding="utf-8")
    wez = FakeWez([pane(5, 7, s.TAB)])
    up(wez, reg, name="grid-work", brief=str(brief), cwd=str(tmp_path))
    argv = wez.calls[1]
    cmd = argv[argv.index("--") + 1:]
    assert cmd[0] == "claude" and cmd[cmd.index("-n") + 1] == "grid-work"
    assert cmd[cmd.index("--remote-control") + 1] == "grid-work"
    assert argv[argv.index("--cwd") + 1] == str(tmp_path)
    assert brief.resolve().as_posix() in cmd[-1]


def test_ac2_remote_control_can_be_left_off(reg):
    """agent-session/AC-2: --no-rc starts the session without Remote Control."""
    wez = FakeWez([pane(5, 7, s.TAB)])
    up(wez, reg, rc=False)
    assert "--remote-control" not in wez.calls[1]


@pytest.mark.parametrize("name", ["", "Has Space", "a;b", "-n", "x" * 41, "UPPER"])
def test_ac2_a_name_that_is_not_a_plain_slug_is_refused_before_any_call(reg, name):
    """agent-session/AC-2: the name goes into a command line, so only a lower-case slug passes."""
    wez = FakeWez([])
    with pytest.raises(s.SessionError, match="name"):
        up(wez, reg, name=name)
    assert wez.calls == []


def test_ac2_a_missing_brief_is_refused_before_any_pane_opens(reg, tmp_path):
    """agent-session/AC-2: a brief that is not there never yields a session with nothing to do."""
    wez = FakeWez([pane(5, 7, s.TAB)])
    with pytest.raises(s.SessionError, match="brief"):
        up(wez, reg, brief=str(tmp_path / "none.md"))
    assert wez.calls == []


def test_ac3_a_live_name_is_not_started_twice(reg):
    """agent-session/AC-3: one session per name while its pane lives."""
    wez = FakeWez([pane(5, 7, s.TAB)])
    up(wez, reg)
    with pytest.raises(s.SessionError, match="already running"):
        up(wez, reg)
    assert wez.verbs().count("split-pane") == 1


def test_ac3_down_closes_only_the_named_pane_and_forgets_it(reg):
    """agent-session/AC-3: down kills the session's own pane and no other."""
    wez = FakeWez([pane(1, 0, "Nexus"), pane(5, 7, s.TAB)])
    mine = up(wez, reg)
    s.down("side-topic", run=wez, registry=reg)
    kill = [c for c in wez.calls if c[2] == "kill-pane"]
    assert len(kill) == 1 and kill[0][kill[0].index("--pane-id") + 1] == str(mine)
    assert s.status(run=wez, registry=reg) == []
    up(wez, reg)  # the name is free again


def test_ac3_a_recorded_pane_that_is_gone_or_reused_elsewhere_is_never_killed(reg):
    """agent-session/AC-3: a stale record (terminal restarted, id reused by another tab) kills nothing."""
    wez = FakeWez([pane(5, 7, s.TAB)])
    mine = up(wez, reg)
    wez.panes = [pane(mine, 0, "Nexus")]  # same id, now the owner's own pane
    with pytest.raises(s.SessionError, match="not running"):
        s.down("side-topic", run=wez, registry=reg)
    assert "kill-pane" not in wez.verbs()
    assert s.status(run=wez, registry=reg) == []


def test_ac3_status_lists_live_sessions_with_their_panes(reg):
    """agent-session/AC-3: status names each live session."""
    wez = FakeWez([pane(5, 7, s.TAB)])
    mine = up(wez, reg, name="one")
    rows = s.status(run=wez, registry=reg)
    assert [(r["name"], r["pane_id"]) for r in rows] == [("one", mine)]


def test_ac4_a_refused_split_is_a_named_failure_and_records_nothing(reg):
    """agent-session/AC-4: wezterm's own refusal is reported with its words."""
    wez = FakeWez([pane(5, 7, s.TAB)], fail="split-pane")
    with pytest.raises(s.SessionError, match="No space for split"):
        up(wez, reg)
    assert not reg.exists() or json.loads(reg.read_text()) == {}


def test_ac4_a_pane_too_small_to_split_is_refused_without_asking_wezterm(reg):
    """agent-session/AC-4: a full agents tab says so instead of making an unusable pane."""
    wez = FakeWez([pane(5, 7, s.TAB, cols=50, rows=14)])
    with pytest.raises(s.SessionError, match="full"):
        up(wez, reg)
    assert wez.verbs() == ["list"]


def test_ac4_a_hung_wezterm_call_times_out_with_a_name(reg):
    """agent-session/AC-4: no call waits for ever."""
    wez = FakeWez([], hang=True)
    with pytest.raises(s.SessionError, match="timed out"):
        up(wez, reg)


def test_ac4_the_command_line_exits_1_with_the_reason(reg, capsys, monkeypatch):
    """agent-session/AC-4: the CLI prints the reason and exits 1."""
    monkeypatch.setattr(s, "REGISTRY", reg)
    assert s.main(["up", "Bad Name"]) == 1
    assert "name" in capsys.readouterr().err


def test_ac4_the_start_message_is_plain_ascii(reg, capsys, monkeypatch):
    """agent-session/AC-4: the tab title holds an emoji, which a cp1252 console cannot print (2027-01-02)."""
    monkeypatch.setattr(s, "up", lambda *a, **k: 5)
    assert s.main(["up", "ok-name"]) == 0
    out = capsys.readouterr().out
    assert "pane 5" in out and out.isascii()


def test_ac2_the_command_line_turns_remote_control_on_unless_told_not_to(monkeypatch):
    """agent-session/AC-2: the default is pinned where real runs enter, not only in up()."""
    seen = []
    monkeypatch.setattr(s, "up", lambda name, cwd, brief, rc, **k: seen.append(rc) or 5)
    assert s.main(["up", "one"]) == 0 and s.main(["up", "two", "--no-rc"]) == 0
    assert seen == [True, False]


def test_ac2_a_folder_that_is_not_there_is_refused_before_any_call(reg):
    """agent-session/AC-2: a missing folder would start the session somewhere else, without its rules."""
    wez = FakeWez([pane(5, 7, s.TAB)])
    with pytest.raises(s.SessionError, match="folder"):
        up(wez, reg, cwd="Z:/no/such/folder")
    assert wez.calls == []


def test_ac4_a_short_pane_is_not_split_downward(reg):
    """agent-session/AC-4: the row limit binds on a tall narrow pane."""
    wez = FakeWez([pane(5, 7, s.TAB, cols=40, rows=28)])
    with pytest.raises(s.SessionError, match="full"):
        up(wez, reg)


def test_ac4_a_missing_wezterm_is_a_named_failure(reg):
    """agent-session/AC-4: wezterm not on PATH is reported, not a traceback."""
    def absent(argv, **kwargs):
        raise FileNotFoundError("wezterm")
    with pytest.raises(s.SessionError, match="could not start"):
        up(absent, reg)


def test_ac4_a_failure_after_the_pane_opened_names_the_pane(reg):
    """agent-session/AC-4: a session that runs unrecorded is named, so it can be closed by hand."""
    wez = FakeWez([pane(1, 0, "Nexus")], fail="set-tab-title")
    with pytest.raises(s.SessionError, match="pane 90"):
        up(wez, reg)


@pytest.mark.parametrize("text", ["{bad", "", "[]", '{"a": 5}', '{"a": {}}'])
def test_ac4_an_unreadable_registry_is_a_named_failure_before_any_pane_opens(reg, text):
    """agent-session/AC-4: a corrupt state file says so and opens nothing."""
    reg.write_text(text, encoding="utf-8")
    wez = FakeWez([pane(5, 7, s.TAB)])
    with pytest.raises(s.SessionError, match="registry"):
        up(wez, reg)
    assert "split-pane" not in wez.verbs()


def test_ac4_help_is_printable_on_a_cp1252_console():
    """agent-session/AC-4: --help crashed on the emoji in the description (review 2027-01-02)."""
    done = subprocess.run([sys.executable, str(Path(s.__file__)), "--help"], capture_output=True, timeout=30,
                          env={**__import__("os").environ, "PYTHONIOENCODING": "cp1252"})
    assert done.returncode == 0, done.stderr
