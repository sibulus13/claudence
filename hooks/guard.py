"""PreToolUse guard: the owner's always/never rules, enforced in code instead of prose.

Reads the hook JSON on stdin; prints a permissionDecision JSON (deny or ask) with the reason, or nothing
(allow). Registered in ~/.claude/settings.json for Bash|PowerShell|Write|Edit|MultiEdit|mcp__* tools.
With --dispatch it judges Agent|SendMessage|Workflow calls instead (scripts/loop_dispatch.py), under its own entry.
Design: $FLEET_DOCS/HARNESS_AUDIT.md §3. Tests: ~/.claude/tests/test_guard.py.
Unattended runs (Foreman workers in bypassPermissions, scheduled jobs that set CLAUDE_UNATTENDED=1)
skip the interactive-only rule (background long commands).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from fnmatch import fnmatch
from itertools import islice, takewhile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from fleet_paths import REPO_ROOT  # noqa: E402  (one owner of the repo-tree root)

LEGACY_CATEGORIES = {"ai", "bot", "data"}
FLEET_DOCS_NAME = "docs"
SHELL_TOOLS = {"Bash", "PowerShell"}
EDIT_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
GOVERNANCE = re.compile(r"(/|\\)(CLAUDE\.md|AGENTS\.md)$|(/|\\)memory(/|\\)|(/|\\)\.claude(/|\\)settings[^/\\]*\.json$|"
                        r"(/|\\)\.claude(/|\\)(agents|hooks|rules|output-styles)(/|\\)", re.I)
# The same governance paths anywhere inside a shell command, and a command that writes (redirect, in-place edit,
# move/copy/delete, an interpreter one-liner): together they are a subagent editing governance through the shell.
GOVERNANCE_IN_SHELL = re.compile(r"(/|\\)(CLAUDE|AGENTS)\.md\b|(/|\\)memory(/|\\)|\.claude(/|\\)settings[^/\\\s]*\.json|"
                                 r"\.claude(/|\\)(agents|hooks|rules|output-styles)\b", re.I)
SHELL_WRITE = re.compile(r"\bsed\s+-i|\b(mv|cp|rm|rmdir|tee|touch|truncate)\b|"
                         r"\b(Set-Content|Add-Content|Out-File|Remove-Item|Move-Item|Copy-Item|New-Item)\b|"
                         r"\b(python|node|perl|ruby)\b[^|;&]*\s-[ce]\b|\.write_text\(|writeFileSync|open\([^)]*['\"][wa]",
                         re.I)
# A redirect is judged by its target: null and stream merges write nothing, and only a governance or relative target
# (relative after a `cd`) can reach governance. Work item: docs/work/guard-write-target/.
NULL_REDIRECT = re.compile(r"\d?>{1,2}\s*(/dev/null|\$null|NUL)\b|\d?>&\d", re.I)
REDIRECT_TARGET = re.compile(r"(?<![<>=!])>{1,2}\s*(\"[^\"]+\"|'[^']+'|[^\s;|&]+)")
ABSOLUTE_PATH = re.compile(r"^[\"']?(?:[A-Za-z]:[\\/]|/|~|\$)")


def writes_governance(raw: str) -> bool:
    """A shell command that could change a governance file."""
    if not GOVERNANCE_IN_SHELL.search(raw):
        return False
    text = NULL_REDIRECT.sub(" ", raw)
    if SHELL_WRITE.search(text):
        return True
    return any(GOVERNANCE_IN_SHELL.search(t) or not ABSOLUTE_PATH.match(t) for t in REDIRECT_TARGET.findall(text))


LONG_RUNNERS = re.compile(r"\b(pnpm|npm|yarn)\s+(run\s+)?(build|test)\b|\bnext\s+build\b|\bplaywright\s+test\b|"
                          r"\bvitest\b(?!\s+\S*\.(test|spec)\.)|\bpytest\b|\bnpm\s+test\b")
PYTEST_TARGET = re.compile(r"\.py\b|::|/|\\")
QUOTED = re.compile(r"\"(?:\\.|[^\"\\])*\"|'[^']*'")
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\s*\1\s*(?=\n|$)", re.S)
SINGLE_TEST = re.compile(r"\S+\.(test|spec)\.[cm]?[jt]sx?\b|\btest_\w+\.py\b|::")


def decide(kind: str, reason: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": kind,
                                   "permissionDecisionReason": reason}}


def unattended(event: dict) -> bool:
    return event.get("permission_mode") == "bypassPermissions" or os.environ.get("CLAUDE_UNATTENDED") == "1"


def staged_env_files(cwd: str) -> list[str]:
    r = subprocess.run(["git", "-C", cwd, "diff", "--cached", "--name-only"], capture_output=True, text=True,
                       timeout=10)
    return [f for f in r.stdout.splitlines() if re.search(r"(^|/)\.env(\.[^/]+)?$", f) and "example" not in f]


def has_pnpm_lock(cwd: str) -> bool:
    p = Path(cwd)
    return any((d / "pnpm-lock.yaml").exists() for d in [p, *p.parents])


def bad_repo_target(path: Path) -> bool:
    try:
        rel = path.resolve().relative_to(REPO_ROOT.resolve())
    except ValueError:
        return False
    parts = [x.lower() for x in rel.parts]
    if not parts:
        return False
    if parts == [FLEET_DOCS_NAME]:
        return False  # the private fleet docs repo lives at <root>/docs
    return len(parts) == 1 or parts[0] in LEGACY_CATEGORIES or (parts[0] == "web" and parts[1:2] != ["personal"])


# --- Where a git init / clone will create a repo (docs/work/fix-guard-init-branch) ---------------------------------
# Value options that take a separate argument, from git-scm.com/docs/git, git-init and git-clone (checked 2026-11-02).
GIT_GLOBAL_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix",
                    "--attr-source"}
# Words that put the next word in command position (shell keywords and pass-through launchers).
LEADING_WORDS = {"then", "do", "else", "elif", "if", "while", "until", "{", "}", "!", "time", "env", "exec", "nohup",
                 "sudo", "command"}
# Launchers that take their own options and one value before the command they run (coreutils manuals, 2026-12-05).
LAUNCHERS = {"timeout": {"-k", "--kill-after", "-s", "--signal"}, "nice": {"-n", "--adjustment"},
             "stdbuf": {"-i", "-o", "-e"}, "ionice": {"-c", "-n", "-p"}}
LAUNCHER_POSITIONAL = {"timeout": 1}   # timeout takes a duration before the command
PS_HERE_STRING = re.compile(r"@(['\"])\r?\n.*?\r?\n\1@", re.S)
OPEN, CLOSE = "\0open", "\0close"   # subshell / block boundaries: a cd inside does not leak out
INIT_VALUE = {"-b", "--initial-branch", "--template", "--separate-git-dir", "--object-format", "--ref-format"}
CLONE_VALUE = {"-o", "--origin", "-b", "--branch", "-u", "--upload-pack", "-c", "--config", "-j", "--jobs",
               "--reference", "--reference-if-able", "--separate-git-dir", "--depth", "--template", "--filter",
               "--shallow-since", "--shallow-exclude", "--server-option", "--bundle-uri", "--revision", "--ref-format"}
SEP = "\0sep"   # a command separator token, never a real argument
WRITE = "\0write"   # an output redirect outside quotes; its target is the next token
CD_WORDS = {"cd", "pushd", "set-location", "sl", "chdir"}
WRAPPERS = {"bash": ("-c", "bash"), "sh": ("-c", "bash"), "pwsh": ("-c", "powershell"),
            "powershell": ("-c", "powershell"), "cmd": ("/c", "powershell")}
GIT_INIT_OR_CLONE = re.compile(r"\bgit(\.exe)?\b.*\b(init|clone)\b", re.S)


class Unresolvable(Exception):
    """The guard cannot tell where a git init or clone would create a repo: the caller denies."""


def shell_tokens(cmd: str, shell: str) -> list[str]:
    """Split by the calling shell's rules: Bash escapes with a backslash, PowerShell (and cmd) with a backtick and keep
    backslashes literal. Separators outside quotes become SEP. Raises ValueError on an unbalanced quote."""
    esc = "\\" if shell == "bash" else "`"
    tokens: list[str] = []
    buf: list[str] = []
    started = False
    quote = None
    i = 0

    def flush() -> None:
        nonlocal buf, started
        if buf or started:
            tokens.append("".join(buf))
        buf, started = [], False

    while i < len(cmd):
        c = cmd[i]
        if quote == "'":
            if c == "'" and shell != "bash" and cmd[i + 1:i + 2] == "'":
                buf.append("'")
                i += 1
            elif c == "'":
                quote = None
            else:
                buf.append(c)
        elif quote == '"':
            if c == '"':
                quote = None
            elif c == esc and i + 1 < len(cmd):
                nxt = cmd[i + 1]
                if shell == "bash" and nxt not in '"\\$`\n':
                    buf.append(c)              # bash keeps a backslash that escapes nothing inside double quotes
                else:
                    buf.append(nxt)
                    i += 1
            else:
                buf.append(c)
        elif c in "'\"":
            quote, started = c, True
        elif c == esc and i + 1 < len(cmd):
            buf.append(cmd[i + 1])
            started = True
            i += 1
        elif c in " \t\r":
            flush()
        elif c == ">":
            if not started and ("".join(buf).isdigit() or buf == ["*"]):
                buf = []                   # the stream number of `2>file`
            flush()
            i += cmd[i + 1:i + 2] in (">", "|")
            if merge := re.match(r"&\s*[\d-]", cmd[i + 1:]):
                i += merge.end()           # `2>&1` joins streams and writes no file
            else:
                tokens.append(WRITE)
        elif c in "()":
            flush()
            tokens.append(OPEN if c == "(" else CLOSE)
        elif c in "\n;&|":
            flush()
            if not tokens or tokens[-1] != SEP:
                tokens.append(SEP)
        else:
            buf.append(c)
        i += 1
    if quote:
        raise ValueError("unbalanced quote")
    flush()
    return tokens


def resolve_dir(cwd: Path | None, arg: str, shell: str = "bash") -> Path | None:
    """`arg` as a directory seen from `cwd`. None when it cannot be on this drive (not judged); raises Unresolvable when
    it depends on something unknown (a variable, `-`, `~`, or a relative path from an unknown directory)."""
    if not arg or arg in ("-", "~") or arg.startswith("~/") or "$" in arg or "%" in arg:
        raise Unresolvable(f"directory `{arg or '(home)'}` is not known statically")
    if shell == "bash" and (msys := re.match(r"^(?:/mnt)?/([A-Za-z])(/.*|$)", arg)):
        arg = f"{msys.group(1).upper()}:{msys.group(2) or '/'}"   # Git Bash / WSL drive form: /d/repo is D:/repo
    m = re.match(r"^([A-Za-z]):(?![\\/])(.*)$", arg)   # drive-relative, e.g. D:repobad
    if m:
        if cwd is None:
            raise Unresolvable(f"`{arg}` is relative to an unknown directory")
        if cwd.drive.upper() != f"{m.group(1).upper()}:":
            return None
        arg = m.group(2)
    p = Path(arg)
    if not p.is_absolute():
        if cwd is None:
            raise Unresolvable(f"`{arg}` is relative to an unknown directory")
        p = cwd / p
    return Path(os.path.normpath(p))


def take_options(args: list[str], value_opts: set[str]) -> list[str]:
    """Drop options and their values (attached, separate, clustered short ones, unique long prefixes); return the
    positionals. A long prefix of two or more value options is ambiguous: Unresolvable."""
    positionals: list[str] = []
    longs = sorted(o for o in value_opts if o.startswith("--"))
    shorts = {o[1] for o in value_opts if len(o) == 2}
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            positionals += args[i + 1:]
            break
        if a.startswith("--"):
            name = a.split("=", 1)[0]
            if "=" not in a:
                hits = [name] if name in value_opts else [o for o in longs if o.startswith(name)]
                if len(hits) > 1:
                    raise Unresolvable(f"`{name}` is an ambiguous option")
                if hits:
                    i += 1             # its value is the next argument
        elif a.startswith("-") and len(a) > 1:
            for k, ch in enumerate(a[1:], start=1):
                if ch in shorts:
                    if k == len(a) - 1:
                        i += 1         # `-qb main`: the value is the next argument; `-bmain`: it is attached
                    break
        else:
            positionals.append(a)
        i += 1
    return positionals


def clone_dir(url: str) -> str:
    tail = re.split(r"[/\\:]", url.rstrip("/\\"))[-1]
    return re.sub(r"\.git$", "", tail)


# --- Recursive deletes that would follow links (docs/work/guard-linked-tree-delete) ---------------------------------
# Incidents 2026-10-28 and 2026-12-05: deleting a worktree followed the npm `file:` junction node_modules/meter into
# D:/repo/Lib/meter and emptied that repo, .git included. On 2026-12-05 the command was
# `cd <repo> && for n in ...; do git worktree remove ../wt-pr$n || git worktree remove --force ../wt-pr$n; done`:
# the old rule read `../wt-pr$n` literally, from the event's cwd, found nothing and allowed it.
# Measured 2026-12-05 on scratch junctions (git 2.39.0, PowerShell 5.1): `git worktree remove` emptied the junction's
# target; Git Bash `rm -rf`, `cmd /c rd /s /q` and `Remove-Item -Recurse` removed only the junction. So git is denied,
# also when its target cannot be told (as git init is); the other forms are allowed with a note in the guard log.
LINK_SCAN_SECONDS = 2.0      # whole scan budget per command, inside the hook's 15 s timeout
MAX_CHILDREN = 500           # <tree>/* entries looked at for a nested node_modules
MAX_NM_ENTRIES = 5000        # entries read from one node_modules or @scope
MAX_MATCHES = 50             # paths one variable or wildcard target may expand to
DELETE_HINT = re.compile(r"\b(rm|remove-item|rmdir|rd|del|erase|ri|worktree)\b", re.I)
GIT_REMOVE = "git worktree remove"
GIT_REMOVE_TEXT = re.compile(r"\bworktree\s+remove\b")
PIPED = "\0piped"            # a delete target that arrives through a pipe or xargs: never known statically
PS_DELETE = {"remove-item", "rm", "del", "erase", "rd", "rmdir", "ri"}
PS_TARGET_OPTS = {"-path", "-literalpath", "-lp", "-pspath"}
PS_VALUE_OPTS = {"-filter", "-include", "-exclude", "-credential", "-stream"}
XARGS_VALUE = {"-I", "-n", "-P", "-L", "-d", "-E", "-s", "-a"}
CMD_SWITCH = re.compile(r"/{1,2}[A-Za-z]")
VARIABLE = re.compile(r"\$\{(\w+)\}|\$(\w+)|\$\([^)]*\)|\$env:\w+|%\w+%", re.I)
WILDCARD = re.compile(r"[*?\[]")


def bind(assigned: dict[str, list[str]], name: str, values: list[str]) -> None:
    """Record what a variable holds; a value that is itself computed makes the variable unknown."""
    if any("$" in v or "`" in v for v in values):
        assigned.pop(name, None)
    else:
        assigned[name] = values


def command_segments(cmd: str, cwd: str, shell: str = "bash", depth: int = 0):
    """Yield (words, directory, shell, assigned) for each simple command in `cmd`, following cd/pushd/popd, subshells,
    PowerShell script blocks, xargs and one level of bash -c / pwsh -Command / cmd /c. directory is None when unknown;
    assigned maps each variable known so far (NAME=value, export, `for NAME in <words>`) to its values. An output
    redirect comes first, as a command of its own: [WRITE, target].
    Raises ValueError on an unbalanced quote."""
    tokens = shell_tokens(PS_HERE_STRING.sub("''", HEREDOC.sub("<<HEREDOC", cmd)), shell)
    here: Path | None = Path(cwd) if cwd else None
    stack: list[Path | None] = []
    assigned: dict[str, list[str]] = {}
    loops: list[tuple[str, list[str] | None]] = []     # per open for loop: its variable and its value after done
    segments: list[list[str]] = [[]]
    for t in tokens:
        if t in (SEP, OPEN, CLOSE):
            segments.append([t] if t != SEP else [])
        elif shell == "powershell" and (t.startswith("{") or t.endswith("}")) and not t.startswith(("${", "@{")):
            if t.startswith("{"):                       # a script block (ForEach-Object { ... }) runs its own commands
                segments.append([])
            if body := t.strip("{}"):
                segments[-1].append(body)
            if t.endswith("}"):
                segments.append([])
        else:
            segments[-1].append(t)
    for seg in segments:
        if seg and seg[0] == OPEN:
            stack.append(here)
            seg = seg[1:]
        elif seg and seg[0] == CLOSE:
            here = stack.pop() if stack else here
            seg = seg[1:]
        for op, target in zip(seg, seg[1:]):
            if op == WRITE:
                yield [WRITE, target], here, shell, dict(assigned)
        seg = [a for i, a in enumerate(seg) if not re.match(r"^\d?<", a) and a != WRITE
               and not (i > 0 and (seg[i - 1] == WRITE or re.fullmatch(r"\d?<+&?", seg[i - 1])))]
        while seg and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", seg[0]) or seg[0].lower() in LEADING_WORDS):
            if "=" in seg[0] and seg[0].lower() not in LEADING_WORDS:
                name, value = seg[0].split("=", 1)
                bind(assigned, name, [value])
            seg = seg[1:]
        if not seg:
            continue
        word = re.split(r"[\\/]", seg[0])[-1].lower().removesuffix(".exe")
        while word in LAUNCHERS:                       # timeout 60 git ...: git is the command
            i, positional = 1, LAUNCHER_POSITIONAL.get(word, 0)
            while i < len(seg) and seg[i].startswith("-"):
                i += 2 if seg[i] in LAUNCHERS[word] else 1
            seg = seg[i + positional:]
            while seg and seg[0].lower() in LEADING_WORDS:
                seg = seg[1:]
            word = re.split(r"[\\/]", seg[0])[-1].lower().removesuffix(".exe") if seg else ""
        if not seg:
            continue
        if word == "for" and len(seg) > 1:
            words = seg[3:] if seg[2:3] == ["in"] else ["$@"]
            loops.append((seg[1], words[-1:] or assigned.get(seg[1])))   # bash keeps the last word after done
            bind(assigned, seg[1], words)
            continue
        if word == "done":
            if loops:
                name, after = loops.pop()
                assigned.pop(name, None)
                if after is not None:
                    assigned[name] = after
            continue
        if word in ("export", "read"):
            for a in seg[1:]:
                if word == "export" and "=" in a:
                    name, value = a.split("=", 1)
                    bind(assigned, name, [value])
                elif word == "read" and not a.startswith("-"):
                    assigned.pop(a, None)              # read assigns from input: unknown from here on
            continue
        if word == "xargs":
            i, repl = 1, None
            while i < len(seg) and seg[i].startswith("-"):
                if seg[i].startswith("-I") and len(seg[i]) > 2:
                    repl = seg[i][2:]
                if seg[i] in XARGS_VALUE and i + 1 < len(seg):
                    repl = seg[i + 1] if seg[i] == "-I" else repl
                    i += 1
                i += 1
            seg = [PIPED if repl and repl in a else a for a in seg[i:]] + ([] if repl else [PIPED])
            if len(seg) < 2:
                continue
            word = re.split(r"[\\/]", seg[0])[-1].lower().removesuffix(".exe")
        if word in CD_WORDS:
            args = [a for a in seg[1:] if a.lower() not in ("-path", "-literalpath", "/d")]
            if word == "pushd":
                stack.append(here)
            try:
                here = resolve_dir(here, args[0] if args else "", shell)
            except Unresolvable:
                here = None
            continue
        if word == "popd":
            here = stack.pop() if stack else None
            continue
        if word in WRAPPERS and depth == 0:
            flag, inner_shell = WRAPPERS[word]
            lowered = [a.lower() for a in seg]
            for f in (flag, "-command", "//c"):
                if f in lowered and lowered.index(f) + 1 < len(seg):
                    i = lowered.index(f) + 1
                    rest = seg[i:]                      # cmd /c "one quoted string" is itself the command line
                    inner = " ".join(f'"{a}"' if " " in a else a for a in rest) if word == "cmd" and len(rest) > 1 \
                        else rest[0]
                    yield from command_segments(inner, str(here) if here else cwd, inner_shell, 1)
                    break
            continue
        yield seg, here, shell, dict(assigned)


def git_args(args: list[str], where: Path | None, shell: str) -> tuple[list[str], Path | None]:
    """git's global options skipped and -C followed: (the subcommand and its arguments, the directory or None)."""
    rest = args
    while rest and rest[0].startswith("-"):
        opt = rest[0].split("=", 1)[0]
        if opt in GIT_GLOBAL_VALUE and "=" not in rest[0] and len(rest) > 1:
            if opt == "-C":
                try:
                    where = resolve_dir(where, rest[1], shell)
                except Unresolvable:
                    where = None
            rest = rest[2:]
        else:
            rest = rest[1:]
    return rest, where


def init_targets(cmd: str, cwd: str, shell: str = "bash") -> list[Path]:
    """Every directory a git init or clone in `cmd` would create a repo in, in order. Raises Unresolvable when that
    cannot be told; the guard denies then. Known limits: docs/work/fix-guard-init-branch/README.md § Known limits."""
    try:
        segments = list(command_segments(cmd, cwd, shell))
    except ValueError as e:
        if GIT_INIT_OR_CLONE.search(PS_HERE_STRING.sub("''", HEREDOC.sub("<<HEREDOC", cmd))):
            raise Unresolvable(str(e)) from e
        return []
    found: list[Path] = []
    for seg, here, sh, _ in segments:
        if re.split(r"[\\/]", seg[0])[-1].lower().removesuffix(".exe") != "git":
            continue
        rest, where = git_args(seg[1:], here, sh)
        if not rest or rest[0] not in ("init", "clone"):
            continue
        sub, args = rest[0], rest[1:]
        if "-h" in args or "--help" in args:
            continue                     # prints usage, creates nothing
        pos = take_options(args, INIT_VALUE if sub == "init" else CLONE_VALUE)
        if sub == "init":
            target = pos[0] if pos else "."
        elif pos:
            target = pos[1] if len(pos) > 1 else clone_dir(pos[0])
        else:
            continue
        if "$" in target or "%" in target:
            continue                     # Known limits: a shell variable in a target is not judged
        if where is None and not re.match(r"^(?:[A-Za-z]:[\\/]|/)", target):
            raise Unresolvable("the working directory is not known statically")
        resolved = resolve_dir(where, target, sh)
        if resolved is not None:
            found.append(resolved)
    return found


def delete_targets(seg: list[str], here: Path | None, shell: str) -> list[tuple[str, str, Path | None]]:
    """(form, target, directory it is relative to) for each tree a recursive delete in this command would remove."""
    word = re.split(r"[\\/]", seg[0])[-1].lower().removesuffix(".exe")
    args = seg[1:]
    if word == "git":
        rest, where = git_args(args, here, shell)
        pos = [a for a in rest[2:] if not a.startswith("-")]
        return [(GIT_REMOVE, pos[0] if pos else PIPED, where)] if rest[:2] == ["worktree", "remove"] else []
    if word in ("rd", "rmdir") and any(CMD_SWITCH.fullmatch(a) and a.lower().endswith("s") for a in args):
        return [("rmdir /s", a, here) for a in args if not CMD_SWITCH.fullmatch(a)]
    if word == "rm" and shell == "bash":
        cut = args.index("--") if "--" in args else len(args)
        flags, pos = args[:cut], [a for a in args[:cut] if not a.startswith("-")] + args[cut + 1:]
        recursive = any(re.fullmatch(r"-[A-Za-z]*[rR][A-Za-z]*", a) or a == "--recursive" for a in flags)
        return [("rm -r", a, here) for a in pos] if recursive else []
    if word in PS_DELETE and shell == "powershell":
        names = [a.lower().split(":", 1)[0] for a in args]
        if not any(len(n) > 1 and n.startswith("-") and "-recurse".startswith(n) for n in names):
            return []
        targets, i = [], 0
        while i < len(args):
            n = names[i]
            if n in PS_TARGET_OPTS:
                value = args[i].split(":", 1)[1] if ":" in args[i] else (args[i + 1] if i + 1 < len(args) else "")
                targets += value.split(",")
                i += 1 if ":" in args[i] else 2
                continue
            if n in PS_VALUE_OPTS:
                i += 2
                continue
            if not n.startswith("-"):
                targets += args[i].split(",")
            i += 1
        return [("Remove-Item -Recurse", t, here) for t in [t for t in targets if t] or [PIPED]]
    return []


def substitute(text: str, assigned: dict[str, list[str]]) -> list[str]:
    """`text` with each variable replaced by every value it holds. Raises Unresolvable for an unknown variable."""
    m = VARIABLE.search(text)
    if not m:
        return [text]
    values = assigned.get(m.group(1) or m.group(2) or "")
    if values is None:
        raise Unresolvable(f"`{m.group(0)}` is not known statically")
    out = [t for v in values for t in substitute(text[:m.start()] + v + text[m.end():], assigned)]
    if len(out) > MAX_MATCHES:
        raise Unresolvable(f"it expands to more than {MAX_MATCHES} paths")
    return out


def expand(target: str, base: Path | None, shell: str, assigned: dict[str, list[str]]) -> list[Path]:
    """The paths `target` names: known variables substituted, wildcards globbed one directory listing at a time, at
    most MAX_MATCHES. Raises Unresolvable when it cannot be told."""
    if target == PIPED:
        raise Unresolvable("the paths come from a pipe or xargs")
    paths: list[Path] = []
    for text in substitute(target, assigned):
        resolved = resolve_dir(base, text, shell)
        if resolved is None:
            continue
        if str(resolved).startswith("\\\\"):
            raise Unresolvable("a network (UNC) path is not scanned: one listing can outlast the hook's budget")
        if not WILDCARD.search(str(resolved)):
            paths.append(resolved)
            continue
        parts = resolved.parts
        k = next(i for i, p in enumerate(parts) if WILDCARD.search(p))
        if k < 2:
            raise Unresolvable("a wildcard at the drive root")
        paths += islice(Path(*parts[:k]).glob(str(Path(*parts[k:]))), MAX_MATCHES + 1)
        if len(paths) > MAX_MATCHES:
            raise Unresolvable(f"it matches more than {MAX_MATCHES} paths")
    return paths


def is_link(p: Path) -> bool:
    return p.is_symlink() or p.is_junction()


def outside_links(tree: Path, deadline: float) -> list[str]:
    """Links in <tree>/node_modules, <tree>/*/node_modules (and their @scopes), or in <tree> when it is a node_modules,
    whose target is outside <tree>: `git worktree remove` follows them and deletes the target."""
    if is_link(tree) or not tree.is_dir():
        return []                        # deleting a link itself removes only the link
    root = os.path.normcase(os.path.realpath(tree))
    dirs = [tree / "node_modules", *([tree] if tree.name.lower() == "node_modules" else [])]
    children = list(islice(tree.iterdir(), MAX_CHILDREN + 1))
    if len(children) > MAX_CHILDREN:
        log_note(f"recursive-delete check: {tree} has more than {MAX_CHILDREN} entries; the rest not inspected")
    for child in children[:MAX_CHILDREN]:
        if time.monotonic() > deadline:
            raise TimeoutError(f"link scan over {LINK_SCAN_SECONDS} s")
        if child.name.lower() != "node_modules" and not is_link(child) and (child / "node_modules").is_dir():
            dirs.append(child / "node_modules")
    found = []
    for nm in dirs:
        if is_link(nm) or not nm.is_dir():
            continue
        entries = list(islice(nm.iterdir(), MAX_NM_ENTRIES))
        entries += [q for d in entries if d.name.startswith("@") and not is_link(d) and d.is_dir()
                    for q in islice(d.iterdir(), MAX_NM_ENTRIES)]
        for p in entries:
            if time.monotonic() > deadline:
                raise TimeoutError(f"link scan over {LINK_SCAN_SECONDS} s")
            target = os.path.normcase(os.path.realpath(p)) if is_link(p) else ""
            if target and target != root and not target.startswith(root.rstrip(os.sep) + os.sep):
                found.append(str(p))
    return found


def log_note(note: str) -> None:
    """Fail-open notes: to stderr and to ~/.claude/logs/guard.log (CLAUDE_GUARD_LOG overrides, for tests)."""
    line = f"{datetime.now().isoformat(timespec='seconds')} {note}"
    print(line, file=sys.stderr)
    path = Path(os.environ.get("CLAUDE_GUARD_LOG") or Path(__file__).resolve().parents[1] / "logs" / "guard.log")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass                             # stderr above still carries the note


def unknown_worktree(target: str, why: str) -> dict:
    return decide("deny", f"Cannot check the worktree `{target.replace(PIPED, '<pipe>')}` for node_modules links "
                          f"({why}); `git worktree remove` follows them and deletes their targets. Pass the worktree as "
                          "a literal path (no unknown variable, pipe or xargs), or first remove its links with "
                          "`cmd /c rmdir \"<link>\"` without /s.")


def linked_delete_denial(event: dict) -> dict | None:
    """`git worktree remove` of a tree whose node_modules links point outside it, or whose path cannot be told: deny.
    Other recursive deletes (rm -r, Remove-Item -Recurse, rmdir /s) removed only the link when measured: a found link
    or an unreadable path is written to the guard log and the command allowed."""
    raw = (event.get("tool_input") or {}).get("command") or ""
    if not DELETE_HINT.search(raw):
        return None
    shell = "powershell" if event.get("tool_name") == "PowerShell" else "bash"
    deadline = time.monotonic() + LINK_SCAN_SECONDS
    try:
        jobs = [(form, target, base, sh, assigned)
                for seg, here, sh, assigned in command_segments(raw, event.get("cwd") or os.getcwd(), shell)
                for form, target, base in delete_targets(seg, here, sh)]
    except Exception as e:               # rule boundary: no command text may stop the rules after this one
        if GIT_REMOVE_TEXT.search(raw):
            return unknown_worktree(raw[:200], f"command not parsed: {e}")
        log_note(f"recursive-delete check: command not parsed ({type(e).__name__}: {e}), not inspected: {raw[:300]}")
        return None
    for form, target, base, sh, assigned in jobs:
        try:
            links = [link for tree in expand(target, base, sh, assigned) for link in outside_links(tree, deadline)]
        except Exception as e:           # boundary per target: unknown path, OSError, timeout, a glob it rejects
            if form == GIT_REMOVE:
                return unknown_worktree(target, str(e))
            log_note(f"recursive-delete check: {form} `{target.replace(PIPED, '<pipe>')}` not inspected "
                     f"({type(e).__name__}: {e}); allowed: {raw[:300]}")
            continue
        if links and form == GIT_REMOVE:
            return decide("deny", f"This recursive delete would follow links into their targets and delete them: "
                                  f"{', '.join(links[:3])}. Remove each link first, which deletes only the link: "
                                  "`cmd /c rmdir \"<link>\"` without /s (from Bash `cmd //c rmdir \"<link>\"`), or "
                                  "`rm <link>` for a symlink. Then remove the worktree.")
        if links:
            log_note(f"recursive-delete check: {form} `{target}` holds links pointing outside it "
                     f"({', '.join(links[:3])}); allowed, as {form} removed only the link when measured: {raw[:300]}")
    return None


# --- The gate of the enforced loop: who may write it, and the ways around it (docs/work/enforced-loop AC-12) --------
LIVE = Path(__file__).resolve().parents[1]      # the harness this guard runs from: ~/.claude
HOME = LIVE.parent.as_posix()                   # the home folder, for `~`, $HOME and $USERPROFILE
PROTECTED = (("contracts",), ("scripts",), ("skills",), ("playbooks",), ("git-hooks",), ("state", "loop"))
PIPED_FROM = re.compile(r"(\.claude[\\/]+)?\b(?:contracts|scripts|skills|playbooks|git-hooks|state[\\/]+loop)[\\/][^;&\n]*\|\s*xargs\b", re.I)
PROTECTED_TEXT = re.compile(r"\.claude[\\/]+(contracts|scripts|skills|playbooks|git-hooks|state[\\/]+loop)\b", re.I)
HOME_WORD = re.compile(r"(?<![\w./\\~$-])~(?=[\\/\s\"';&|)]|$)|\$\{?(?:env:)?(?:HOME|USERPROFILE)\b\}?|%USERPROFILE%", re.I)
HEREDOC_BODY = re.compile(r"([^\n]*)<<-?\s*['\"]?(\w+)['\"]?([^\n]*)\n(.*?)\n\s*\2\s*(?=\n|$)", re.S)
ASSIGNMENT = re.compile(r"(?:^|[;&|\n({]|\bexport\s)\s*\$?([A-Za-z_]\w*)\s?=\s?(?:\"([^\"$`]*)\"|'([^']*)'|([^\s;&|\"'$`()]+))"
                        r"(?=\s*(?:[;&\n]|$))")
INTERPRETER = re.compile(r"\b(python|node|perl|ruby)\b", re.I)
STRING = re.compile(r"(['\"])([^'\"\n]*)\1")
# A file call around a string literal: what follows `'path'` in open('path','w') and Path('path').write_text(), and what
# comes before it in writeFileSync('path'), shutil.copy(x, 'path') and [IO.File]::WriteAllText('path').
CODE_WRITES_AFTER = re.compile(r"\s*,\s*(mode\s*=\s*)?['\"][rb]?[wax+]|\)\s*\.(write_|unlink|rename|replace|touch|mkdir|open\(\s*['\"][wax])")
CODE_WRITES_BEFORE = re.compile(r"(writeFile\w*|appendFile\w*|WriteAll\w*|rmtree|remove|unlink\w*|rmSync|rename\w*|move|makedirs|"
                                r"mkdir\w*|copy\w*\([^()]*,)\s*\(?\s*r?$", re.I)
DELETERS = {"rm", "rmdir", "unlink", "shred", "rd", "del", "erase", "ri", "remove-item"}
WRITERS = DELETERS | {"touch", "truncate", "tee", "mkdir", "set-content", "sc", "add-content", "ac", "clear-content", "clc",
                      "out-file", "new-item", "ni", "tee-object", "rename-item", "rni", "ren"}
MOVERS = {"mv", "move", "move-item", "mi"}
COPIERS = MOVERS | {"cp", "copy", "copy-item", "cpi", "install", "ln", "rsync"}
PS_PATHS = ("-path", "-literalpath", "-filepath")
PS_SWITCHES = {"-force", "-recurse", "-append", "-nonewline", "-passthru", "-noclobber", "-whatif", "-confirm"}
GIT_TREE_WRITES = {"merge", "pull", "am", "rebase", "cherry-pick", "revert", "checkout", "switch", "restore", "apply", "reset",
                   "clean", "rm", "mv"}
COMMIT_VALUE = {"--message", "--file", "--author", "--date", "--reuse-message", "--reedit-message", "--fixup", "--squash",
                "--template", "--cleanup", "--trailer", "--pathspec-from-file"}
SKIPPED_BY_ENV = {"commit", "merge"}


def readable(raw: str) -> str:
    """The command with heredoc bodies removed, the home folder spelled out, and each variable set once to plain text
    replaced by it, so that `D=~/.claude; cd $D` can be followed."""
    # the pattern is quadratic on one long line, so it runs only when there is a heredoc to find
    text = HOME_WORD.sub(HOME, HEREDOC_BODY.sub(r"\1<<HEREDOC\3", raw) if "<<" in raw else raw)
    found = [(m[0], m[1] or m[2] or m[3]) for m in ASSIGNMENT.findall(text)]
    for name, value in found:
        if [n for n, _ in found].count(name) == 1:
            text = re.sub(rf"\$(?:{name}\b|\{{{name}\}})", lambda _, v=value: v, text)
    return text


def in_gate(path: Path, tree: bool) -> bool:
    """Whether `path` (wildcards allowed) is in a protected folder; with `tree` also when it holds one, as `rm -r` needs."""
    try:
        parts = Path(os.path.realpath(path)).relative_to(LIVE).parts
    except ValueError:
        return tree and LIVE.is_relative_to(path)
    return any(all(fnmatch(name, part.lower()) for name, part in zip(folder, parts)) and (tree or len(parts) >= len(folder))
               for folder in PROTECTED)


def checkout_of(where: Path) -> Path:
    return next((p for p in (where, *where.parents) if p == LIVE or (p / ".git").exists()), where)


def git_written(args: list[str], here: Path | None, shell: str) -> list[tuple[str, Path | None, bool]]:
    rest, where = git_args(args, here, shell)
    if not rest or rest[0] not in GIT_TREE_WRITES:
        return []
    sub, opts = rest[0], rest[1:]
    if (sub == "apply" and {"--check", "--stat", "--numstat", "--summary"} & set(opts)) or \
       (sub == "reset" and not {"--hard", "--merge", "--keep"} & set(opts)) or \
       (sub == "clean" and any(re.fullmatch(r"-\w*n\w*|--dry-run", o) for o in opts)):
        return []                        # these only report, or only touch the index
    paths = opts[opts.index("--") + 1:] if "--" in opts else [o for o in opts if not o.startswith("-")]
    if "--" not in opts and sub not in ("restore", "rm", "mv") and not (
            sub == "checkout" and where and all((where / p).exists() for p in paths)):
        paths = []                       # branch names, not files: the whole checkout changes
    return [(p, where, True) for p in paths] or [(str(checkout_of(where)) if where else "-", where, True)]


def powershell_written(word: str, args: list[str]) -> list[str]:
    named, free, i = {}, [], 0
    while i < len(args):
        name, colon, value = args[i].partition(":")
        if not name.startswith("-"):
            free.append(args[i])
        elif name.lower() not in PS_SWITCHES:
            if not colon and i + 1 < len(args):
                i, value = i + 1, args[i + 1]
            named[name.lower()] = value
        i += 1
    source = next((named[p] for p in PS_PATHS if p in named), None) or (free.pop(0) if free else "")
    if word in COPIERS:
        into = next((v for k, v in named.items() if len(k) > 2 and "-destination".startswith(k)), None) or "".join(free[:1])
        arrival = f"{into}/{re.split(r'[\\/]', source)[-1]}"
        return [into, arrival, *(source.split(",") if word in MOVERS else [])] if into else []
    return [p for text in [source, *(free if word in DELETERS else [])] for p in text.split(",")]


def written(seg: list[str], here: Path | None, shell: str) -> list[tuple[str, Path | None, bool]]:
    """(path, directory it is relative to, whether the tree below it goes too) for each path this command writes."""
    word, args = re.split(r"[\\/]", seg[0])[-1].lower().removesuffix(".exe"), seg[1:]
    if seg[0] == WRITE:
        return [(args[0], here, False)]
    if word == "git":
        return git_written(args, here, shell)
    if word == "patch":
        return [] if any(re.match(r"-o|--output|--dry-run", a) for a in args) else [(".", here, True)]
    if shell == "powershell" and word in WRITERS | COPIERS:
        return [(p, here, word in DELETERS | MOVERS) for p in powershell_written(word, args) if p]
    if word in WRITERS:
        return [(a, here, word in DELETERS) for a in args if not a.startswith("-")]
    if word in COPIERS:
        into = next((a.split("=", 1)[1] if "=" in a else b for a, b in zip(args, [*args[1:], ""])
                     if a == "-t" or a.startswith("--target-directory")), None)
        pos = [a for a in args if not a.startswith("-") and a != into]
        if into is None and len(pos) > 1:
            into = pos.pop()
        if into is None:
            return []
        arrivals = [(f"{into}/{re.split(r'[\\/]', a.rstrip('/'))[-1]}", here, True) for a in pos]
        return [(into, here, False), *arrivals, *((a, here, True) for a in pos if word in MOVERS)]
    if word in ("sed", "perl", "ruby") and any(re.match(r"-[a-zA-Z]*i|--in-place", a) for a in args):
        scripted = any(re.match(r"-\w*[ef]$|--(expression|file)", a) for a in args)
        pos = take_options(args, {"-e", "-f", "--expression", "--file"} if word == "sed" else {"-e"})
        return [(a, here, False) for a in (pos if scripted else pos[1:])]
    if word == "find":
        runs = next((args[i + 1] for i, a in enumerate(args[:-1]) if a in ("-exec", "-execdir")), "")
        if "-delete" in args or runs in WRITERS | MOVERS or (runs == "sed" and "-i" in args):
            return [(a, here, True) for a in takewhile(lambda a: not a.startswith("-"), args)]
    return []


def code_writes_gate(code: str) -> bool:
    """A file call in inline code whose path is a literal in a protected folder."""
    for m in STRING.finditer(code):
        path = m.group(2).replace("\\\\", "\\")
        if re.match(r"[A-Za-z]:[\\/]", path) and in_gate(Path(path), False) and \
           (CODE_WRITES_AFTER.match(code, m.end()) or CODE_WRITES_BEFORE.search(code[:m.start()])):
            return True
    return False


def writes_gate(event: dict) -> bool:
    """A shell command that writes to a protected folder of the live harness. What cannot be told is noted and allowed: the
    rule is against an accident, and a reviewer must be able to run and read the gate."""
    raw = (event.get("tool_input") or {}).get("command") or ""
    shell = "powershell" if event.get("tool_name") == "PowerShell" else "bash"
    text = readable(raw)
    named = bool(PROTECTED_TEXT.search(text))
    code = [m.group(4) for m in HEREDOC_BODY.finditer(raw) if INTERPRETER.search(m.group(1))] if "<<" in raw else []
    if shell == "powershell":
        code.append(text)
    try:
        for seg, here, sh, assigned in command_segments(text, event.get("cwd") or os.getcwd(), shell):
            if INTERPRETER.match(re.split(r"[\\/]", seg[0])[-1]):
                code += [b for a, b in zip(seg, seg[1:]) if a in ("-c", "-e")]
            for target, base, tree in written(seg, here, sh):
                try:
                    if PIPED in target:
                        raise Unresolvable("the paths come from a pipe")
                    paths = [resolve_dir(base, t, sh) for t in substitute(target, assigned)]
                except Unresolvable as e:
                    in_live = base is not None and checkout_of(base) == LIVE
                    if PIPED in target and any(in_live or m.group(1) for m in PIPED_FROM.finditer(text)):
                        return True        # `grep -l x <gate>/* | xargs sed -i ...`
                    if named:
                        log_note(f"gate check: `{target.replace(PIPED, '<pipe>')}` not judged ({e}); allowed: {raw[:300]}")
                    continue
                if any(p and in_gate(p, tree) for p in paths):
                    return True
    except Exception as e:               # rule boundary: no command text may stop the rules after this one
        if named and SHELL_WRITE.search(text):
            return True
        if named:
            log_note(f"gate check: command not parsed ({type(e).__name__}: {e}); allowed: {raw[:300]}")
    return any(code_writes_gate(HOME_WORD.sub(HOME, c)) for c in code)


def commit_skips_hooks(args: list[str]) -> bool:
    """`git commit` arguments that hold -n or --no-verify as an option, not as the value of another one."""
    i = 0
    while i < len(args) and args[i] != "--":
        a = args[i]
        if a.startswith("--no-veri"):
            return True
        if a in COMMIT_VALUE:
            i += 1
        elif re.match(r"-[A-Za-z]", a):
            for k, letter in enumerate(a[1:], start=1):
                if letter == "n":
                    return True
                if letter in "mFcCt":
                    i += k == len(a) - 1     # `-m x`: the value is the next argument; `-mx`: it is attached
                    break
                if letter in "uS":           # an optional value, attached only: `-uno`
                    break
        i += 1
    return False


def gate_bypass(event: dict, unquoted: str) -> bool:
    """A git command that runs without the commit gate: commit -n, SKIP=<hook>, -c core.hooksPath."""
    raw = (event.get("tool_input") or {}).get("command") or ""
    skip = False
    try:
        for seg, _, _, assigned in command_segments(readable(raw), event.get("cwd") or os.getcwd(),
                                                    "powershell" if event.get("tool_name") == "PowerShell" else "bash"):
            if m := re.match(r"\$env:SKIP(=.*)?$", seg[0], re.I):
                skip = bool((m.group(1) or "".join(seg[1:])).strip("= "))
            if re.split(r"[\\/]", seg[0])[-1].lower().removesuffix(".exe") != "git":
                continue
            rest, _ = git_args(seg[1:], None, "bash")
            before = seg[1:len(seg) - len(rest)]
            if any(re.match(r"(--config-env=)?core\.hookspath\b", a, re.I) for a in before):
                return True
            if rest and rest[0] in SKIPPED_BY_ENV and (skip or any(assigned.get("SKIP", []))):
                return True
            if rest and rest[0] == "commit" and commit_skips_hooks(rest[1:]):
                return True
    except Exception as e:               # rule boundary, as above
        if re.search(r"\bgit\b[^|;&\n]*\bcommit\b", unquoted):
            log_note(f"commit check: command not parsed ({type(e).__name__}: {e}): {raw[:300]}")
        return bool(re.search(r"\bgit\b[^|;&\n]*\bcommit\b[^|;&\n#]*\s-a?nm?\b", unquoted))
    return False


GATE_DENIAL = ("Subagents never write contracts/, scripts/, skills/, playbooks/, git-hooks/ or state/loop/ of the live harness "
               "(~/.claude): work in a worktree and return the change to the parent session. Running and reading are fine.")


def check_shell(event: dict) -> dict | None:
    ti = event.get("tool_input") or {}
    # Quoted text (commit messages, echo strings) is data, not flags: match rules against the rest only.
    raw = ti.get("command") or ""
    if event.get("agent_id") and writes_governance(raw):
        return decide("deny", "Subagents never edit governance (CLAUDE.md, memory, settings, agents, hooks, rules), "
                              "including through the shell: return the proposed change to the parent session.")
    cmd = QUOTED.sub("''", HEREDOC.sub("<<HEREDOC", raw))
    cwd = event.get("cwd") or os.getcwd()
    if re.search(r"\bgit\b[^|;&]*\b(commit|push|merge|rebase)\b[^|;&]*--no-verify", cmd):
        return decide("deny", "--no-verify is never allowed: fix the failing hook instead.")
    if gate_bypass(event, cmd):
        return decide("deny", "No commit without its hooks (commit -n, SKIP=, -c core.hooksPath): fix the failing hook instead.")
    if event.get("agent_id") and writes_gate(event):
        return decide("deny", GATE_DENIAL)
    if re.search(r"\bgit\b[^|;&]*\bpush\b[^|;&]*(\s--force(?!-with-lease)\b|\s-f\b)[^|;&]*\b(main|master)\b", cmd) or \
       re.search(r"\bgit\b[^|;&]*\bpush\b[^|;&]*\+(main|master)\b", cmd):
        return decide("deny", "Never force-push main/master.")
    if re.search(r"\bgit\b[^|;&]*\bstash\b(?!\s+(list|show)\b)|--autostash", cmd):
        return decide("deny", "No git stash: commit to a branch or use a worktree (stash loses work in shared checkouts).")
    if denial := linked_delete_denial(event):
        return denial
    if re.search(r"\bpython3\b", cmd) and event.get("tool_name") == "Bash":
        return decide("deny", "Use `python`, not `python3`, on this machine.")
    if re.search(r"(^|[;&|]\s*)(npm\s+(i|install|add)\b|yarn(\s+add)?\b)", cmd) and has_pnpm_lock(cwd):
        return decide("deny", "This repo uses pnpm (pnpm-lock.yaml present): use pnpm, not npm/yarn.")
    if re.search(r"\|\s*vercel\s+env\s+add\b", cmd):
        return decide("deny", "Piping into `vercel env add` from PowerShell corrupts values: pass the value via a file or --value.")
    if re.search(r"\bgit\b[^|;&]*\bcommit\b", cmd) and (bad := staged_env_files(cwd)):
        return decide("deny", f"Refusing to commit secrets: {', '.join(bad)} is staged. Unstage it.")
    if re.search(r"\bRegister-ScheduledTask|New-ScheduledTaskAction|schtasks(\.exe)?\s+/create", cmd, re.I) and \
       not re.search(r"run[-_]hidden\.vbs|pythonw(\.exe)?", cmd, re.I):
        return decide("deny", "Scheduled tasks must run hidden: action = wscript.exe //B //Nologo <repo>\\scripts\\run-hidden.vbs "
                              "<program> (or pythonw.exe). Then smoke it: Start-ScheduledTask + LastTaskResult 0.")
    try:
        targets = init_targets(ti.get("command") or "", cwd, "powershell" if event.get("tool_name") == "PowerShell" else "bash")
    except Unresolvable as e:
        return decide("deny", f"Cannot tell where this git init/clone would create a repo ({e}). Use a literal absolute "
                              "path in a theme folder (D:/repo/<Theme>/<repo>).")
    for target in targets:
        if target == Path(os.path.normpath(REPO_ROOT)) or bad_repo_target(target):
            return decide("deny", f"New repos go in a theme folder (D:/repo/<Finance|Factory|SaaS|Assistant|Lib|Experiment>/...), "
                                  f"not {target}.")
    if not unattended(event) and not ti.get("run_in_background") and LONG_RUNNERS.search(cmd):
        m = re.search(r"\bpytest\b(.*)", cmd)
        single = SINGLE_TEST.search(cmd) or (m and PYTEST_TARGET.search(m.group(1).split("|")[0]))
        if not single:
            return decide("deny", "Long command: rerun it with run_in_background: true (owner rule). A single test "
                                  "file or node id may run in the foreground.")
    return None


def check(event: dict) -> dict | None:
    tool = event.get("tool_name") or ""
    if tool in SHELL_TOOLS:
        return check_shell(event)
    if tool in EDIT_TOOLS and event.get("agent_id"):
        path = (event.get("tool_input") or {}).get("file_path") or ""
        if GOVERNANCE.search(path):
            return decide("deny", "Subagents never edit governance (CLAUDE.md, memory, settings, agents, hooks, rules): "
                                  "return the proposed change to the parent session.")
        target = path or (event.get("tool_input") or {}).get("notebook_path") or ""
        if target and in_gate(Path(event.get("cwd") or os.getcwd()) / target, False):
            return decide("deny", GATE_DENIAL)
    return None


def dispatch() -> int:
    """`--dispatch`: may this Agent, SendMessage or Workflow call go (docs/work/enforced-loop)? Any failure is a refusal. The
    loop modules load only here, so a broken one cannot take the shell and edit rules down with it."""
    try:
        import loop_dispatch
        try:
            event = json.loads(sys.stdin.buffer.read())      # bytes: the event is UTF-8, sys.stdin may not be
        except ValueError:
            event = None
        reason = loop_dispatch.dispatch_problem(event if isinstance(event, dict) else {})
    except (Exception, SystemExit) as e:                     # boundary: a crash or a quiet exit would be an allow
        reason = f"refused: the dispatch check could not run ({type(e).__name__}: {e}). Next: mend scripts/loop_dispatch.py."
    if reason:
        print(json.dumps(decide("deny", reason)))
    return 0


def main() -> int:
    if "--dispatch" in sys.argv[1:]:
        return dispatch()
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0  # malformed input: let the harness decide rather than block every tool
    out = check(event)
    if out:
        print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
