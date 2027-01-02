"""The dispatch check of the enforced loop (docs/work/enforced-loop, track B): AC-8, AC-9 and AC-11.

Every test judges temp repos from a temp copy of the harness (hooks, scripts, contracts), so the config may have a date in
`loop.from` and the round folder is never the real one. `World.ask` runs the real `guard.py --dispatch` process; the table
tests use `judge`, the module in process, because a process per cell would take minutes.

    python -m pytest tests/test_loop_dispatch.py -q
"""
from __future__ import annotations

import importlib
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

CLAUDE = next(p for p in Path(__file__).resolve().parents if (p / "contracts" / "work-item.lifecycle.v1.json").is_file())
sys.path[:0] = [str(CLAUDE / "scripts"), str(CLAUDE / "tests")]
from test_spec_v3 import readme  # noqa: E402

FIXTURES = CLAUDE / "contracts" / "fixtures" / "loop"
STATES = ["draft", "reviewed", "spec-locked", "building", "shipped", "killed", "promoted"]
COUNTED = {"size": json.dumps({"happy_paths": 2, "components": 1, "service_contract": False})}
CLEAN_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                       capture_output=True, text=True, timeout=30, env=CLEAN_ENV)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


class World:
    """A temp harness, one temp repo and one session folder."""

    def __init__(self, tmp: Path) -> None:
        self.claude, self.repo, self.sessions = tmp / ".claude", tmp / "repo", tmp / "sessions"
        (self.claude / "hooks").mkdir(parents=True)
        shutil.copy(CLAUDE / "hooks" / "guard.py", self.claude / "hooks")
        shutil.copytree(CLAUDE / "scripts", self.claude / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(CLAUDE / "contracts", self.claude / "contracts")
        self.state = self.claude / "state" / "loop"
        self.repo.mkdir()
        self.sessions.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        self.switch("2026-01-01")
        self.calls = 0

    def switch(self, day: str | None) -> None:
        path = self.claude / "contracts" / "work-item.lifecycle.v1.json"
        config = json.loads(path.read_text(encoding="utf-8"))
        config["loop"]["from"] = day
        path.write_text(json.dumps(config), encoding="utf-8")

    def item(self, name: str = "my-item", status: str = "draft", *, commit: bool = True, extra: str = "",
             fm: dict | None = None, **overrides) -> str:
        folder = self.repo / "docs" / "work" / name
        folder.mkdir(parents=True, exist_ok=True)
        text = readme(status=status, fm={"id": name, **(fm or {})}, extra=extra, **overrides)
        (folder / "README.md").write_text(text, encoding="utf-8", newline="\n")
        if commit:
            git(self.repo, "add", "-A")
            git(self.repo, "commit", "-qm", f"docs: {name}")
        return folder.as_posix()

    def event(self, tool: str, tool_input: dict, **extra) -> dict:
        self.calls += 1
        return {"session_id": "s1", "transcript_path": str(self.sessions / "s1.jsonl"), "cwd": str(self.repo),
                "hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input,
                "tool_use_id": f"toolu_{self.calls:04d}", **extra}

    def launch(self, agent: str, prompt: str, **extra) -> dict:
        return self.event("Agent", {"description": "d", "subagent_type": agent, "prompt": prompt}, **extra)

    def started(self, event: dict, agent_id: str) -> None:
        """What Claude Code writes when the launched agent starts."""
        folder = self.sessions / event["session_id"] / "subagents"
        folder.mkdir(parents=True, exist_ok=True)
        meta = {"agentType": event["tool_input"]["subagent_type"], "toolUseId": event["tool_use_id"]}
        (folder / f"agent-{agent_id}.meta.json").write_text(json.dumps(meta), encoding="utf-8")

    def failed(self, event: dict) -> None:
        """What Claude Code writes when the launch fails: an error result in the launcher's transcript, no meta file."""
        result = {"type": "tool_result", "content": "Error", "is_error": True, "tool_use_id": event["tool_use_id"]}
        with Path(event["transcript_path"]).open("a", encoding="utf-8") as f:
            f.write(json.dumps({"type": "user", "message": {"role": "user", "content": [result]}}) + "\n")

    def run(self, raw: bytes) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(self.claude / "hooks" / "guard.py"), "--dispatch"], input=raw,
                              capture_output=True, timeout=60, env=CLEAN_ENV)

    def ask(self, event: dict | bytes) -> str | None:
        """The refusal text of the real hook process, or None when it allows."""
        r = self.run(event if isinstance(event, bytes) else json.dumps(event, ensure_ascii=False).encode("utf-8"))
        assert r.returncode == 0, r.stderr
        if not r.stdout.strip():
            return None
        out = json.loads(r.stdout)["hookSpecificOutput"]
        assert out["permissionDecision"] == "deny"
        return out["permissionDecisionReason"]

    def review(self, item: str, lens: str = "holistic", **extra) -> dict:
        return self.launch("reviewer", f"[design-review:{lens} {item}]\nReview it.", **extra)

    def log(self) -> list[dict]:
        path = self.state / "dispatch.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

    def round_folder(self) -> Path:
        return next(p for p in self.state.iterdir() if p.is_dir())


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


@pytest.fixture
def judge(world: World, monkeypatch):
    """`dispatch_problem` in this process, against the temp harness."""
    loop, module = importlib.import_module("loop"), importlib.import_module("loop_dispatch")
    monkeypatch.setattr(loop, "CONFIG_PATH", world.claude / "contracts" / "work-item.lifecycle.v1.json")
    monkeypatch.setattr(module, "STATE", world.state)
    return module.dispatch_problem


# ---------------------------------------------------------------- AC-8: the tag, and who may be sent when

ALLOWED = {  # contracts C1: mode -> (who, at which committed status)
    "design": ({"edna"}, {"draft"}), "design-review:holistic": ({"reviewer"}, {"draft"}),
    "build": ({"bob"}, {"spec-locked", "building"}), "code-review": ({"reviewer"}, {"building", "shipped"}),
    "decision": ({"edna"}, {"building"}), "research": ({"general-purpose", "researcher"}, set(STATES)),
}


def test_ac8_every_mode_status_and_agent_equals_the_table(world: World, judge) -> None:
    # enforced-loop/AC-8
    items = {status: world.item(f"at-{status}", status) for status in STATES}
    for mode, (who, statuses) in ALLOWED.items():
        for agent in ("edna", "bob", "reviewer", "researcher", "general-purpose"):
            for status, item in items.items():
                shutil.rmtree(world.state, ignore_errors=True)   # each cell starts with no round open
                reason = judge(world.launch(agent, f"[{mode} {item}]\nGo."))
                cell = (mode, agent, status, reason)
                if agent in who and status in statuses:
                    assert reason is None, cell
                    [line] = world.log()
                    assert (line["mode"], line["agent"], line["item"]) == (mode.split(":")[0], agent, item), cell
                else:
                    assert reason and "Next:" in reason, cell
                    assert (agent in reason if agent not in who else f"`{status}`" in reason), cell
                    assert world.log() == [], cell


@pytest.mark.parametrize("agent", ["bob", "Bob", "edna", "reviewer", "REVIEWER"])
def test_ac8_a_persona_without_a_tag_is_refused_however_its_name_is_written(world: World, judge, agent: str) -> None:
    # enforced-loop/AC-8 (live probe: Claude Code starts `General-Purpose` as `general-purpose`)
    reason = judge(world.launch(agent, "Do the thing."))
    assert reason and "first line" in reason and f"modes for `{agent.lower()}`" in reason


@pytest.mark.parametrize("prompt,fault", [
    ("Go on.\n[build {item}]", "first line"), ("please [build {item}]", "first line"), ("[build {item}] now", "first line"),
    ("[build docs/work/my-item]", "absolute"), ("[build {item}/README.md]", "absolute"),
    ("[build {item} {item}]", "more than one"), ("[ship {item}]", "unknown mode"),
    ("[design-review review-records]", "needs a lens"), ("[build:security {item}]", "takes no lens"),
])
def test_ac8_a_look_alike_is_refused_naming_the_fault(world: World, judge, prompt: str, fault: str) -> None:
    # enforced-loop/AC-8
    item = world.item(status="building")
    reason = judge(world.launch("bob", prompt.format(item=item)))
    assert reason and fault in reason and "Next:" in reason, reason
    assert world.log() == []


def test_ac8_the_wildcard_modes_carry_no_review_and_no_build(world: World, judge) -> None:
    # enforced-loop/AC-8 (review answer B1)
    item = world.item(status="building")
    for agent in ("edna", "bob", "reviewer"):
        assert "research" in judge(world.launch(agent, f"[research {item}]\nGo.")), agent
        assert judge(world.launch(agent, "[none]\nSay hello.")) is None, agent
    for agent in ("edna", "bob", "reviewer", "general-purpose"):
        for body in (f"[none]\nReview {item}", "[none]\nReview docs\\work\\my-item", "[none]\nsee Docs/Work/my-item/"):
            assert "names a work item" in judge(world.launch(agent, body)), (agent, body)


@pytest.mark.parametrize("prompt,allowed", [
    ("Look up a fact.", True), ("List docs/work/ please.", True), ("Read docs/work/INDEX.md", True),
    ("Review docs/work/my-item today.", False), ("Check D:\\r\\docs\\work\\my-item\\README.md", False),
])
def test_ac8_another_agent_needs_a_tag_only_when_its_body_names_an_item(world: World, judge, prompt, allowed) -> None:
    # enforced-loop/AC-8
    reason = judge(world.launch("general-purpose", prompt))
    assert (reason is None) is allowed, reason
    if allowed:
        [line] = world.log()
        assert (line["mode"], line["item"], line["outcome"]) == ("none", None, "allowed")


def test_ac8_each_allowed_dispatch_leaves_one_log_line(world: World) -> None:
    # enforced-loop/AC-8 (review answer B1), through the real process; the text holds bytes cp1252 cannot decode
    item = world.item(status="building")
    event = world.launch("bob", f"[build {item}]\nBuild \u201cit\u201d \U0001f680")
    assert world.ask(event) is None
    assert world.ask(world.launch("bob", "no tag")) is not None
    [line] = world.log()
    assert line.pop("at").endswith("Z")
    assert line == {"v": 1, "mode": "build", "agent": "bob", "item": item, "session_id": "s1",
                    "tool_use_id": event["tool_use_id"], "outcome": "allowed"}


def test_ac8_an_item_path_outside_ascii_is_read_as_utf8(tmp_path: Path) -> None:
    # enforced-loop/AC-8: the event is UTF-8, whatever the console's code page is
    (tmp_path / "caf\u00e9").mkdir()
    world = World(tmp_path / "caf\u00e9")
    item = world.item(status="building")
    assert world.ask(world.launch("bob", f"[build {item}]\nGo.")) is None
    assert world.log()[0]["item"] == item


def test_ac8_lines_of_parallel_dispatches_are_all_kept(world: World) -> None:
    # enforced-loop/AC-8: a lost line would later refuse a message to that agent
    events = [world.launch("general-purpose", f"fact {n}") for n in range(12)]
    with ThreadPoolExecutor(12) as pool:
        assert list(pool.map(world.ask, events)) == [None] * 12
    assert {line["tool_use_id"] for line in world.log()} == {e["tool_use_id"] for e in events}


def test_ac8_a_builder_is_judged_by_the_committed_status_never_by_the_disk(world: World, judge) -> None:
    # enforced-loop/AC-8 (dispatch rule 4)
    item = world.item(status="draft")
    world.item(status="building", commit=False)
    assert "`draft`" in judge(world.launch("bob", f"[build {item}]\nGo."))
    git(world.repo, "add", "-A")
    assert "`draft`" in judge(world.launch("bob", f"[build {item}]\nGo.")), "staged is not committed"
    fresh = world.item("uncommitted", "building", commit=False)
    assert "`draft`" in judge(world.launch("bob", f"[build {fresh}]\nGo."))


def test_ac8_the_item_is_one_folder_however_its_path_is_written(world: World, judge) -> None:
    # enforced-loop/AC-8: Windows opens `My-Item` and `my-item.` as `my-item`, git does not
    item = world.item(status="draft")
    assert judge(world.review(item)) is None
    for spelling in (item.replace("my-item", "My-Item"), f"{item}.", item.replace("/repo/", "/repo/docs/../")):
        assert judge(world.launch("edna", f"[design {spelling}]\nGo.")), spelling


def test_ac8_an_item_that_does_not_exist_is_only_for_the_designer(world: World, judge) -> None:
    # enforced-loop/AC-8 (dispatch rule 3)
    world.item()
    ghost = (world.repo / "docs" / "work" / "ghost").as_posix()
    assert judge(world.launch("edna", f"[design {ghost}]\nDraft it.")) is None
    assert "does not exist" in judge(world.launch("bob", f"[build {ghost}]\nGo."))
    assert "does not exist" in judge(world.launch("researcher", f"[research {ghost}]\nGo."))


def test_ac8_a_workflow_carries_only_none_and_research(world: World, judge) -> None:
    # enforced-loop/AC-8 (contracts C5)
    item = world.item(status="building")

    def flow(tag: str | None, script: str = "return 'ok'") -> str | None:
        return judge(world.event("Workflow", {"script": script, **({"args": {"tag": tag}} if tag else {})}))

    assert flow("[none]") is None and flow(f"[research {item}]") is None
    assert "args.tag" in flow(None)
    assert "build" in flow(f"[build {item}]") and "code-review" in flow(f"[code-review {item}]")
    assert "names a work item" in flow("[none]", f"agent('build {item}')")


# ---------------------------------------------------------------- AC-8: a message is judged by its receiver's launch

def message(world: World, to: str, text: str = "Go on.") -> dict:
    return world.event("SendMessage", {"to": to, "summary": "s", "message": text})


def test_ac8_a_message_is_judged_as_its_receivers_mode(world: World, judge) -> None:
    # enforced-loop/AC-8 (review answer B1; join: contracts C5)
    item = world.item(status="draft")
    designer = world.launch("edna", f"[design {item}]\nDraft it.")
    assert judge(designer) is None
    world.started(designer, "a1")
    assert judge(message(world, "a1")) is None
    reviewer = world.review(item)
    assert judge(reviewer) is None
    world.started(reviewer, "a2")
    assert judge(message(world, "a2")) is None, "the round is open on this content"
    assert "design round" in judge(message(world, "a1", "Fix the findings.")), "the designer, once the round is open"
    world.item(extra="\nchanged\n")
    assert "design round" in judge(message(world, "a2", "Look again."))
    assert len(list(world.round_folder().glob("holistic-*.json"))) == 1, "a message takes no place in the round"


def test_ac8_a_message_to_a_builder_follows_the_committed_status(world: World, judge) -> None:
    # enforced-loop/AC-8
    item = world.item(status="building")
    builder = world.launch("bob", f"[build {item}]\nGo.")
    assert judge(builder) is None
    world.started(builder, "b1")
    assert judge(message(world, "b1")) is None
    world.item(status="draft")
    assert "`draft`" in judge(message(world, "b1"))


def test_ac8_a_receiver_that_is_no_subagent_is_not_judged_and_an_unlogged_one_is_refused(world: World, judge) -> None:
    # enforced-loop/AC-8 (contracts C5)
    for to in ("main", "another session", "../s1", "*"):
        assert judge(message(world, to, "about docs/work/my-item")) is None, to
    world.started(world.launch("reviewer", "never judged"), "a9")
    reason = judge(message(world, "a9"))
    assert "a9" in reason and "reviewer" in reason and "Next:" in reason


def test_ac8_a_message_that_names_an_item_to_an_agent_launched_without_one_is_refused(world: World, judge) -> None:
    # enforced-loop/AC-8 (`none`; the known limit is the message that names none)
    helper = world.launch("general-purpose", "Look up a fact.")
    assert judge(helper) is None
    world.started(helper, "g1")
    assert judge(message(world, "g1", "Thanks, one more.")) is None
    assert "names a work item" in judge(message(world, "g1", "Now review docs/work/my-item"))


@pytest.mark.parametrize("name", ["event-agent.json", "event-send-message.json", "event-workflow.json"])
def test_the_captured_events_are_read_as_claude_code_sends_them(world: World, name: str) -> None:
    # enforced-loop/AC-8 (contracts C9: captured on 2.1.358)
    captured = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    for where in ("main", "subagent"):
        if event := captured[where]:
            full = {"session_id": "s1", "transcript_path": str(world.sessions / "s1.jsonl"), "cwd": "C:/x", **event}
            assert world.ask(full) is None, (name, where)
            assert world.log()[-1]["tool_use_id"] == event["tool_use_id"]


# ---------------------------------------------------------------- AC-9: one round

def test_ac9_the_round_takes_one_retry_on_the_same_content_and_nothing_on_changed_content(world: World) -> None:
    # enforced-loop/AC-9, through the real process
    item = world.item(risk=("security",), fm=COUNTED)
    assert world.ask(world.review(item, "adversarial")) is None
    opened = json.loads((world.round_folder() / "round.json").read_text(encoding="utf-8"))
    assert opened["commit"] == git(world.repo, "rev-parse", "HEAD") and opened["content"].startswith("sha256:")
    assert (opened["v"], opened["item"], opened["session_id"]) == (1, "my-item", "s1") and opened["opened"]
    assert world.ask(world.review(item, "security")) is None, "another lens of the same round"
    assert world.ask(world.review(item, "adversarial")) is None, "the one retry"
    assert "retry" in world.ask(world.review(item, "adversarial"))
    world.item(risk=("security",), fm=COUNTED, extra="\nfixed\n")
    for lens in ("adversarial", "security"):
        reason = world.ask(world.review(item, lens))
        assert "already ran" in reason and opened["content"][7:15] in reason and "Review answers" in reason, reason
    assert "design round" in world.ask(world.launch("edna", f"[design {item}]\nFix it."))
    assert json.loads((world.round_folder() / "round.json").read_text(encoding="utf-8")) == opened, "never rewritten"


def test_ac9_a_second_worktree_shares_the_count(world: World, judge, tmp_path: Path) -> None:
    # enforced-loop/AC-9
    item = world.item()
    git(world.repo, "worktree", "add", "-q", "-b", "other", str(tmp_path / "wt"))
    twin = (tmp_path / "wt" / "docs" / "work" / "my-item").as_posix()
    assert judge(world.review(item)) is None and judge(world.review(twin)) is None
    assert "retry" in judge(world.review(twin)) and "retry" in judge(world.review(item))
    assert len([p for p in world.state.iterdir() if p.is_dir()]) == 1


def test_ac9_the_same_id_in_another_repo_has_its_own_round(world: World, judge, tmp_path: Path) -> None:
    # enforced-loop/AC-9 (contracts C6: the folder name holds the repo)
    item = world.item()
    (tmp_path / "b").mkdir()
    twin = World(tmp_path / "b").item(extra="\nanother text\n")
    assert judge(world.review(item)) is None and judge(world.review(twin)) is None


def test_ac9_processes_racing_for_one_lens_take_the_first_place_and_the_retry(world: World) -> None:
    # enforced-loop/AC-9
    item = world.item()
    with ThreadPoolExecutor(4) as pool:
        reasons = list(pool.map(world.ask, [world.review(item) for _ in range(4)]))
    assert reasons.count(None) == 2, reasons
    assert all("retry" in r for r in reasons if r)
    assert sorted(p.name for p in world.round_folder().iterdir()) == ["holistic-1.json", "holistic-2.json", "round.json"]


def test_ac9_the_draft_is_committed_before_its_round(world: World, judge) -> None:
    # enforced-loop/AC-9 (review answer B3)
    fresh = world.item("fresh", commit=False)
    assert "commit" in judge(world.review(fresh))
    item = world.item()
    world.item(commit=False, extra="\nstaged\n")
    git(world.repo, "add", "-A")
    assert "commit" in judge(world.review(item))
    assert not world.state.exists() or not [p for p in world.state.iterdir() if p.is_dir()], "a refusal claims nothing"


def test_ac9_only_a_lens_the_item_needs(world: World, judge) -> None:
    # enforced-loop/AC-9 (dispatch rule 6)
    plain, counted = world.item("plain"), world.item("counted", fm=COUNTED)
    assert "holistic" in judge(world.review(plain, "adversarial"))
    assert "adversarial" in judge(world.review(counted, "holistic"))


def test_ac9_a_committed_design_record_counts_as_a_round(world: World, judge) -> None:
    # enforced-loop/AC-9 (contracts C6): clearing the folder gives no second round
    item = world.item(commit=False)
    (Path(item) / "reviews").mkdir()
    record = (FIXTURES / "record-design-logged.md").read_text(encoding="utf-8")
    (Path(item) / "reviews" / "2027-01-01-design-00000000.md").write_text(record, encoding="utf-8", newline="\n")
    git(world.repo, "add", "-A")
    git(world.repo, "commit", "-qm", "docs: reviewed")
    for event in (world.review(item), world.launch("edna", f"[design {item}]\nGo.")):
        assert "design round" in judge(event)


def test_ac9_a_launch_that_never_started_gives_its_place_back(world: World, judge) -> None:
    # enforced-loop/AC-9 (review answer B3; the two traces are what the live probe of 2.1.358 left)
    item = world.item()
    for _ in range(3):
        event = world.review(item)
        assert judge(event) is None
        world.failed(event)
    alive = world.review(item)
    assert judge(alive) is None
    world.started(alive, "a1")
    world.failed(alive)   # it started, then died: its place stays taken
    assert judge(world.review(item)) is None
    assert "retry" in judge(world.review(item))


def test_ac9_a_launch_from_a_subagent_is_looked_up_in_that_subagents_transcript(world: World, judge) -> None:
    # enforced-loop/AC-9 (live probe: `transcript_path` names the session's file even inside a subagent)
    item = world.item()
    folder = world.sessions / "s1" / "subagents"
    folder.mkdir(parents=True)
    for _ in range(3):
        event = world.review(item, agent_id="p1")
        assert judge(event) is None
        world.failed({**event, "transcript_path": str(folder / "agent-p1.jsonl")})


# ---------------------------------------------------------------- AC-11: fails closed, and the switch

def break_json(world: World) -> dict | bytes:
    return b"{not json"


def break_shape(world: World) -> dict | bytes:
    return b'["a list"]'


def break_config(world: World) -> dict | bytes:
    (world.claude / "contracts" / "work-item.lifecycle.v1.json").write_text("{", encoding="utf-8")
    return world.launch("general-purpose", "a fact")


def break_git(world: World) -> dict | bytes:
    lone = world.repo.parent / "lone" / "docs" / "work" / "x"
    lone.mkdir(parents=True)
    return world.launch("bob", f"[build {lone.as_posix()}]\nGo.")


def break_folder(world: World) -> dict | bytes:
    world.state.parent.mkdir(parents=True, exist_ok=True)
    world.state.write_text("a file where the folder belongs", encoding="utf-8")
    return world.review(world.item())


def break_round(world: World) -> dict | bytes:
    event = world.review(world.item())
    assert world.ask(event) is None
    (world.round_folder() / "round.json").write_text("{", encoding="utf-8")
    return event


def break_module(world: World) -> dict | bytes:
    (world.claude / "scripts" / "loop.py").write_text("raise RuntimeError('broken on purpose')\n", encoding="utf-8")
    return world.launch("general-purpose", "a fact")


@pytest.mark.parametrize("fault,names", [
    (break_json, "malformed input"), (break_shape, "malformed input"), (break_config, "work-item.lifecycle.v1.json"),
    (break_git, "git"), (break_folder, "loop"), (break_round, "round.json"), (break_module, "broken on purpose"),
])
def test_ac11_a_failure_refuses_and_names_itself(world: World, fault, names: str) -> None:
    # enforced-loop/AC-11, through the real process
    reason = world.ask(fault(world))
    assert reason and names in reason, reason


def test_ac11_git_past_its_limit_refuses_inside_the_hooks_time(world: World, judge, monkeypatch) -> None:
    # enforced-loop/AC-11: `git` is a program that does not end; the whole check has one budget
    module = importlib.import_module("loop_dispatch")
    item = world.item(status="building")
    real = subprocess.run

    def hang(args, **kwargs):
        return real([sys.executable, "-c", "import time; time.sleep(60)"], **kwargs)

    monkeypatch.setattr(module.subprocess, "run", hang)
    assert module.GIT_BUDGET_S < 15, "the hook's own limit"
    monkeypatch.setattr(module, "GIT_BUDGET_S", 1.0)
    start = time.monotonic()
    reason = judge(world.launch("bob", f"[build {item}]\nGo."))
    assert "git" in reason and "timed out" in reason and time.monotonic() - start < 5


def test_ac11_a_log_that_stays_locked_refuses_within_its_bound(world: World, judge) -> None:
    # enforced-loop/AC-11: every lock wait has a bound
    import msvcrt
    world.state.mkdir(parents=True)
    with (world.state / "dispatch.lock").open("ab") as held:
        held.seek(0)
        msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
        start = time.monotonic()
        reason = judge(world.launch("general-purpose", "a fact"))
        assert reason and "dispatch.lock" in reason and time.monotonic() - start < 5


def test_ac11_the_shell_rules_survive_a_broken_loop_module(world: World) -> None:
    # enforced-loop/AC-11 (To consider N5): the loop modules load only behind --dispatch
    break_module(world)
    (world.claude / "scripts" / "loop_dispatch.py").write_text("raise SystemExit(0)\n", encoding="utf-8")
    hook = [sys.executable, str(world.claude / "hooks" / "guard.py")]
    for command, denied in ("git stash", True), ("git status", False):
        event = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(world.repo)})
        r = subprocess.run(hook, input=event, capture_output=True, text=True, timeout=30, env=CLEAN_ENV)
        assert r.returncode == 0 and ('"deny"' in r.stdout) is denied, r
    assert world.ask(world.launch("general-purpose", "a fact")), "a module that exits quietly is still a failure"


def test_ac11_the_settings_hold_a_separate_entry_that_blocks_on_failure() -> None:
    # enforced-loop/AC-11 (contracts C8)
    entries = json.loads((CLAUDE / "settings.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
    [dispatch] = [e for e in entries if "Agent" in e["matcher"].split("|")]
    assert set(dispatch["matcher"].split("|")) == {"Agent", "SendMessage", "Workflow"}
    [hook] = dispatch["hooks"]
    assert hook == {"type": "command", "command": 'python "$USERPROFILE/.claude/hooks/guard.py" --dispatch',
                    "timeout": 15, "onFailure": "block"}
    [shell] = [e for e in entries if "Bash" in e["matcher"].split("|")]
    assert "--dispatch" not in shell["hooks"][0]["command"] and "onFailure" not in shell["hooks"][0]


def test_ac11_switched_off_the_same_events_are_logged_and_allowed(world: World) -> None:
    # enforced-loop/AC-11: what would be refused with a date is allowed, and its line says why
    world.switch(None)
    draft = world.item("draft-item")
    events = [world.launch("bob", "no tag"), world.launch("bob", f"[build {draft}]\nGo."),
              *[world.review(draft) for _ in range(3)], world.event("Workflow", {"script": "return 1"}), break_git(world)]
    for event in events:
        assert world.ask(event) is None
    assert [line["outcome"] for line in world.log()] == ["would-refuse", "would-refuse", "allowed", "allowed",
                                                         "would-refuse", "would-refuse", "would-refuse"]
    assert all(line["reason"] for line in world.log() if line["outcome"] == "would-refuse")


@pytest.mark.parametrize("fault", [break_json, break_shape, break_git, break_folder, break_round])
def test_ac11_switched_off_no_failure_refuses(world: World, fault) -> None:
    # enforced-loop/AC-11: merged as it is, the check refuses nothing that is allowed today
    world.switch(None)
    assert world.ask(fault(world)) is None


def test_ac11_the_live_config_ships_switched_off() -> None:
    # enforced-loop/AC-11
    assert importlib.import_module("loop").load_config().loop.from_ is None
