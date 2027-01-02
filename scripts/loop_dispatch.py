"""The enforced loop's dispatch rule: may this agent be sent, and the claim of its place in the one review round.

`hooks/guard.py --dispatch` calls `dispatch_problem` with each `Agent`, `SendMessage` and `Workflow` event. Contracts:
docs/work/enforced-loop/contracts.md C1 (who, when), C5 (tag, messages), C6 (round folder, log). While `loop.from` is null
the same judgement is made and logged, and nothing is refused.

Searched hooks/ and scripts/ for a dispatch check or a round claim: none found. Reused: the config and tag parser
(loop.py), the item hash and record reader (review_record.py), the git trees (spec_check.py), the size facts (spec_v3.py).
"""
from __future__ import annotations

import hashlib
import json
import msvcrt
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loop  # noqa: E402
import review_record  # noqa: E402
import spec_check  # noqa: E402
import spec_v3  # noqa: E402
import work_item_schema  # noqa: E402

STATE = Path(__file__).resolve().parents[1] / "state" / "loop"
GIT_BUDGET_S = 8.0      # all git calls of one check together; the hook has 15 s
LOG_WAIT_S = 2.0
DEFAULT_AGENT = "general-purpose"   # what Claude Code starts when `subagent_type` is absent
NO_MODE = "none"
NAMES_ITEM = re.compile(r"docs[\\/]+work[\\/]+(?![\w-]+\.md\b)[\w-]", re.I)
ITEM_FOLDER = re.compile(r"(.+)/docs/work/([^/]+)", re.I)
AGENT_ID = re.compile(r"[\w-]+")


class Refusal(Exception):
    """Why the dispatch may not go, and what is allowed next."""


class Call(NamedTuple):
    agent: str
    tag: loop.Tag
    body: str
    launch: bool        # False for a message: judged like its receiver's launch, but it takes no place in the round


class Item(NamedTuple):
    root: Path
    rel: str            # docs/work/<id>, spelled as git spells it
    common_dir: str     # the repo's git common directory, shared by its worktrees
    folder: Path        # its round folder


# ---------------------------------------------------------------- git, within one budget per check

class Git:
    """Runs git in the item's own checkout, whatever GIT_* the session exports. Shaped like spec_check's errors."""

    def __init__(self) -> None:
        self.deadline = time.monotonic() + GIT_BUDGET_S
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def __call__(self, root: Path, *args: str, stdin: bytes | None = None) -> bytes:
        try:
            r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, input=stdin, env=self.env,
                               timeout=max(self.deadline - time.monotonic(), 0.01))
        except subprocess.TimeoutExpired as e:
            raise OSError(f"git {args[0]} timed out: the check has {GIT_BUDGET_S:g} s for all its git calls") from e
        if r.returncode:
            raise OSError(f"git {' '.join(args[:2])} exited {r.returncode}: {r.stderr.decode(errors='replace')[:200]}")
        return r.stdout

    def tree(self, kind: type[spec_check.GitTree], root: Path) -> spec_check.GitTree:
        tree = kind(root)
        tree._git = lambda *args, stdin=None: self(root, *args, stdin=stdin)
        return tree


# ---------------------------------------------------------------- the event: who is sent, with which tag

def fits(mode: loop.Mode, agent: str) -> bool:
    return (loop.ANY in mode.agents or agent in mode.agents) and agent not in mode.except_agents


def modes_for(modes: dict[str, loop.Mode], agent: str, status: str | None = None) -> str:
    return ", ".join(name for name, mode in modes.items() if fits(mode, agent)
                     and (status is None or status in mode.statuses or loop.ANY in mode.statuses or not mode.item)) or "none of them"


def read_tag(first: str, agent: str, modes: dict[str, loop.Mode], where: str) -> loop.Tag:
    try:
        return loop.parse_tag(first)
    except loop.TagProblem as e:
        raise Refusal(f"{e}. Next: put the tag alone {where}, `[<mode> <absolute item folder>]`; the modes for `{agent}` "
                      f"are {modes_for(modes, agent)}") from e


def read_launch(tool: str, given: dict, rules: loop.Dispatch) -> Call:
    field = rules.tools[tool]
    if field is None:                                   # a Workflow: no agent type, so only the modes open to any agent fit
        args = given.get("args")
        tag = args.get("tag") if isinstance(args, dict) else None
        return Call(tool, read_tag(tag if isinstance(tag, str) else "", tool, rules.modes, "in `args.tag`"),
                    json.dumps(given), True)
    body = given.get(field)
    if not isinstance(body, str):
        raise Refusal(f"malformed input: the {tool} call has no `{field}` text")
    agent = str(given.get("subagent_type") or DEFAULT_AGENT).strip().lower()   # Claude Code ignores its letter case
    personas = {name for mode in rules.modes.values() for name in mode.agents} - {loop.ANY}
    if agent in personas or NAMES_ITEM.search(body):
        return Call(agent, read_tag(body, agent, rules.modes, "on the first line of the brief"), body, True)
    return Call(agent, loop.Tag(NO_MODE, None, None), body, True)


def session_folder(event: dict) -> Path:
    """Where Claude Code keeps the session's subagents; `transcript_path` is the session's file inside a subagent too."""
    transcript = event.get("transcript_path")
    if not isinstance(transcript, str) or not transcript:
        raise Refusal("malformed input: the event has no `transcript_path`")
    return Path(transcript).with_suffix("")


def read_message(event: dict, given: dict) -> Call | None:
    """The receiver's launch as the log holds it, or None when the receiver is no subagent of this session."""
    to = given.get("to")
    if not isinstance(to, str):
        raise Refusal("malformed input: the message has no `to`")
    meta = session_folder(event) / "subagents" / f"agent-{to}.meta.json"
    if not AGENT_ID.fullmatch(to) or not meta.is_file():
        return None
    launch = json.loads(meta.read_text(encoding="utf-8"))
    agent = str(launch.get("agentType")).lower()
    line = next((x for x in reversed(read_log()) if x.get("tool_use_id") == launch.get("toolUseId")), None)
    if line is None or line.get("mode") is None:
        raise Refusal(f"agent `{to}` ({agent}) has no launch with a mode in the dispatch log, so this message cannot be judged. "
                      "Next: send a new Agent whose brief starts with the tag")
    return Call(agent, loop.Tag(line["mode"], None, line["item"]), json.dumps(given.get("message")), False)


# ---------------------------------------------------------------- the dispatch rule (README, Function flow)

def judge(event: dict, config: loop.LoopConfig, line: dict) -> None:
    """Returns when the dispatch may go; raises Refusal. Fills `line`, the log line, with what it learns on the way."""
    tool, given, rules = event.get("tool_name"), event.get("tool_input"), config.loop.dispatch
    if not isinstance(tool, str) or not isinstance(given, dict):
        raise Refusal("malformed input: the event has no tool name or no tool input")
    if tool not in rules.tools:
        raise Refusal(f"the config names no body field for the tool `{tool}`")
    call = read_message(event, given) if tool == "SendMessage" else read_launch(tool, given, rules)
    if call is None:
        return
    agent, tag = call.agent, call.tag
    line.update(mode=tag.mode, agent=agent, item=tag.item)
    mode = rules.modes[tag.mode]
    if not fits(mode, agent):
        raise Refusal(f"mode `{tag.mode}` is not for `{agent}`. Next: the modes for `{agent}` are {modes_for(rules.modes, agent)}")
    if not mode.item:
        if NAMES_ITEM.search(call.body):
            raise Refusal(f"the body names a work item, which mode `{tag.mode}` may not carry. Next: send a new dispatch tagged "
                          f"with that item's folder; the modes for `{agent}` are {modes_for(rules.modes, agent)}")
        return
    if not mode.before_round and not Path(tag.item).is_dir():
        raise Refusal(f"the item folder {tag.item} does not exist. Next: correct the path in the tag")
    if loop.ANY in mode.statuses:
        return
    git = Git()
    item, head = locate(git, tag.item)
    status = review_record.readme_facts(head, item.rel).get("status") if head.is_file(f"{item.rel}/README.md") else config.initial
    if status not in mode.statuses:
        raise Refusal(f"mode `{tag.mode}` needs status {' or '.join(mode.statuses)}, and `{item.rel}` is `{status}` at HEAD. "
                      f"Next: move the item first, or use a mode open to `{agent}` now: {modes_for(rules.modes, agent, status)}")
    if mode.before_round or mode.lens:
        check_round(git, item, head, mode, call, config.loop.review, event)


def locate(git: Git, given: str) -> tuple[Item, spec_check.GitTree]:
    """The item in its own checkout. Windows opens `My-Item` and `my-item.` as `my-item`; git's spelling decides."""
    m = ITEM_FOLDER.fullmatch(Path(given).resolve().as_posix())
    if not m:
        raise Refusal(f"{given} is not a `docs/work/<id>` folder. Next: correct the path in the tag")
    root, name = Path(m.group(1)), m.group(2)
    top, common = git(root, "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-common-dir").decode().splitlines()
    if not os.path.samefile(top, root):
        raise Refusal(f"{root.as_posix()} is not the root of its git checkout ({top}). Next: correct the path in the tag")
    head = git.tree(spec_check.HeadTree, root)
    name = next((p.split("/")[2] for p in head.files if p.lower().startswith(f"docs/work/{name.lower()}/")), name)
    return Item(root, f"docs/work/{name}", common, round_folder(common, name)), head


def round_folder(common_dir: str, item_id: str) -> Path:
    """Contracts C6: one folder per item and repo; the worktrees of a repo share its common directory."""
    key = os.path.normcase(Path(common_dir).resolve())
    return STATE / f"{item_id}-{hashlib.sha256(key.encode('utf-8')).hexdigest()[:8]}"


# ---------------------------------------------------------------- the one design round (contracts C6)

def check_round(git: Git, item: Item, head: spec_check.GitTree, mode: loop.Mode, call: Call, review: loop.Review,
                event: dict) -> None:
    opened = read_json(item.folder / "round.json")
    owner = review_record.readme_facts(head, item.rel).get("owner")
    filed = [r for r in review_record.tree_records(head, item.rel, owner)
             if r.cls == "design" and r.fm.get("item_status", "draft") == "draft"]
    answer = ("Next: answer its findings by hand in `## Review answers`, then run `python ~/.claude/scripts/loop_move.py "
              f"--item {item.rel}`")
    if len(filed) >= review.rounds:
        raise Refusal(f"the design round of `{item.rel}` is on record ({filed[-1].name}). {answer}")
    if mode.before_round:
        if opened:
            raise Refusal(f"the design round of `{item.rel}` is open on {opened['content'][7:15]}. {answer}")
        return
    index = git.tree(spec_check.IndexTree, item.root)
    try:
        content = review_record.content_hash(index, item.rel)
        committed = review_record.content_hash(head, item.rel) == content
    except review_record.HashError as e:
        raise Refusal(f"the item cannot be hashed: {e}. Next: commit the complete draft, then send the review") from e
    if opened and opened["content"] != content:
        raise Refusal(f"the design round of `{item.rel}` already ran on {opened['content'][7:15]}, and the item is now "
                      f"{content[7:15]}. {answer}")
    if not committed:
        raise Refusal(f"the staged `{item.rel}` differs from HEAD. Next: commit the draft, then send the review")
    if not call.launch:
        if not opened:
            raise Refusal(f"no design round of `{item.rel}` is open. Next: send a new reviewer")
        return
    needed = lenses_of(head, item.rel)
    if call.tag.lens not in needed:
        raise Refusal(f"`{item.rel}` does not need the lens `{call.tag.lens}`. Next: send {', '.join(sorted(needed))}")
    commit = git(item.root, "rev-parse", "HEAD").decode().strip()
    claim(item, call.tag.lens, content, commit, review.retries_per_lens, event, answer)


def lenses_of(head: spec_check.GitTree, rel: str) -> frozenset[str]:
    text = head.read(f"{rel}/README.md") or ""
    try:
        v3 = work_item_schema.read_v3(text)
    except work_item_schema.V3Refusal as e:
        raise Refusal(f"the front matter of `{rel}` is invalid: {e}. Next: correct and commit it") from e
    if v3 is None or v3.size is None:
        return loop.required_lenses(None, [], [])
    count = spec_v3.ac_count(text, v3)
    if count is None:
        raise Refusal(f"the criteria table of `{rel}` cannot be read, so its size is unknown. Next: correct and commit it")
    flags = spec_v3.effective_flags(v3, spec_v3.live_of(head.read("CLAUDE.md")))
    return loop.required_lenses(loop.size_of(loop.SizeCounts(**v3.size), flags, count), flags, v3.surfaces)


def claim(item: Item, lens: str, content: str, commit: str, retries: int, event: dict, answer: str) -> None:
    """Open the round if nobody has, then take the next free place of the lens. Nothing is rewritten or deleted, so two
    hooks at once cannot both win a place: the loser of a link counts again."""
    session = {"v": 1, "opened": stamp(), "session_id": event.get("session_id")}
    item.folder.mkdir(parents=True, exist_ok=True)
    place(item.folder / "round.json", {**session, "item": item.rel.rsplit("/", 1)[1], "common_dir": item.common_dir,
                                       "content": content, "commit": commit})
    opened = read_json(item.folder / "round.json")
    if opened["content"] != content:
        raise Refusal(f"the design round of `{item.rel}` already ran on {opened['content'][7:15]}. {answer}")
    attempt = {**session, "tool": event.get("tool_name"), "tool_use_id": event.get("tool_use_id"), "transcript": launcher(event)}
    n = taken = 0
    while True:                                         # ends: each turn either passes one existing file or returns
        n += 1
        earlier = read_json(item.folder / f"{lens}-{n}.json")
        if earlier is None:
            if place(item.folder / f"{lens}-{n}.json", attempt):
                return
            earlier = read_json(item.folder / f"{lens}-{n}.json")
        taken += not never_started(earlier)
        if taken > retries:
            raise Refusal(f"the lens `{lens}` of `{item.rel}` was sent and its {retries} retry is used. {answer}")


def launcher(event: dict) -> str | None:
    """The transcript that will hold this launch's result: the session's own, or the launching subagent's."""
    if not event.get("transcript_path"):
        return None
    if agent := event.get("agent_id"):
        return str(session_folder(event) / "subagents" / f"agent-{agent}.jsonl")
    return event["transcript_path"]


def never_started(attempt: dict) -> bool:
    """Whether the launch failed before its agent started (B3): its result is an error and no agent carries its id. Read from
    what Claude Code 2.1.358 writes (evidence/track-b/probe.md); anything unclear keeps the place taken."""
    launch, transcript = attempt.get("tool_use_id"), Path(attempt.get("transcript") or "")
    if not launch or not transcript.is_file():
        return False
    metas = transcript.parent if transcript.parent.name == "subagents" else transcript.with_suffix("") / "subagents"
    if any(launch in p.read_text(encoding="utf-8", errors="replace") for p in metas.glob("agent-*.meta.json")):
        return False
    with transcript.open(encoding="utf-8", errors="replace") as lines:
        for text in lines:
            if launch in text and '"tool_result"' in text:
                parts = json.loads(text).get("message", {}).get("content")
                for part in parts if isinstance(parts, list) else []:
                    if isinstance(part, dict) and part.get("tool_use_id") == launch:
                        return part.get("is_error") is True
    return False


# ---------------------------------------------------------------- files

def stamp() -> str:
    return review_record.now().strftime(review_record.TIME_FORMAT)


def read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except ValueError as e:
        raise Refusal(f"{path} is not valid JSON: {e}") from e


def place(path: Path, data: dict) -> bool:
    """Build the file under a temporary name and link it; False when the name is taken."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        os.link(tmp, path)
        return True
    except FileExistsError:
        return False
    finally:
        tmp.unlink(missing_ok=True)


def read_log() -> list[dict]:
    try:
        text = (STATE / "dispatch.jsonl").read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    found = []
    for line in text.splitlines():
        try:
            found.append(json.loads(line))
        except ValueError:
            continue                                    # a line cut short by a crash is no launch record
    return [x for x in found if isinstance(x, dict)]


def append_log(line: dict) -> None:
    """One line, under a lock the system releases if this process dies: parallel launches run their hooks at once."""
    STATE.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + LOG_WAIT_S
    with (STATE / "dispatch.lock").open("ab") as lock:
        while True:
            try:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError as e:
                if time.monotonic() > deadline:
                    raise OSError(f"{STATE / 'dispatch.lock'} stayed locked for {LOG_WAIT_S:g} s") from e
                time.sleep(0.02)
        with (STATE / "dispatch.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(line, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- the one entry point

def dispatch_problem(event: dict) -> str | None:
    """None when the dispatch may go (its place is claimed and its line logged), else the refusal. With `loop.from` null
    every problem is logged as `would-refuse` and the answer is None; only an unreadable config still refuses."""
    try:
        config = loop.load_config()
    except loop.ContractError as e:
        return f"refused: {e}"
    line = {"v": 1, "at": stamp(), "mode": None, "agent": None, "item": None, "session_id": event.get("session_id"),
            "tool_use_id": event.get("tool_use_id")}
    reason = None
    try:
        judge(event, config, line)
    except Refusal as e:
        reason = f"refused: {e}."
    except Exception as e:                              # boundary: what cannot be judged is a refusal that names itself
        reason = f"refused: the dispatch check failed ({type(e).__name__}: {e})."
    enforced = config.loop.from_ is not None
    if reason and enforced:
        return reason
    line |= {"outcome": "would-refuse", "reason": reason} if reason else {"outcome": "allowed"}
    try:
        append_log(line)
    except OSError as e:
        if enforced:
            return f"refused: the dispatch log cannot be written ({e})."
        print(f"dispatch log not written: {e}", file=sys.stderr)
    return None
