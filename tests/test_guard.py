"""Acceptance tests for ~/.claude/hooks/guard.py: one case per always/never rule (HARNESS_AUDIT.md §3),
plus the allow cases that must stay allowed. Runs the hook as Claude Code does: JSON on stdin.

    python -m pytest ~/.claude/tests/test_guard.py -q
"""
from __future__ import annotations

import _winapi
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

CLAUDE_HOME = Path(__file__).resolve().parents[1]
# GUARD_HOOK points the suite at a proposed copy of the hook (a subagent may not edit hooks/); default: the real one.
HOOK = Path(os.environ.get("GUARD_HOOK") or CLAUDE_HOME / "hooks" / "guard.py")
CWD = "D:/repo"
GUARD_LOG = Path(tempfile.mkdtemp(prefix="guard-test-")) / "guard.log"   # never the real ~/.claude/logs
# The hook imports scripts/fleet_paths; git is on PATH so a rule that runs git completes instead of crashing.
ENV = {"PATH": "", "SYSTEMROOT": "C:/Windows", "PYTHONPATH": str(CLAUDE_HOME / "scripts")}
GIT_DIR = str(Path(shutil.which("git") or "git").parent)


def hook(tool: str, tool_input: dict, **extra: object) -> dict | None:
    event = {"tool_name": tool, "tool_input": tool_input, "cwd": CWD, "permission_mode": "default", **extra}
    out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True,
                         timeout=30, env={**ENV, "PATH": GIT_DIR, "CLAUDE_GUARD_LOG": str(GUARD_LOG)})
    assert out.returncode == 0, out.stderr          # a crash is not an allow decision
    return json.loads(out.stdout)["hookSpecificOutput"] if out.stdout.strip() else None


def run(tool: str, tool_input: dict, **extra: object) -> str | None:
    out = hook(tool, tool_input, **extra)
    return out["permissionDecision"] if out else None


@pytest.mark.parametrize("cmd", [
    "git commit --no-verify -m x",
    "git push --force origin main",
    "git stash",
    "python3 script.py",
    "schtasks /create /tn x /tr notepad.exe",
    "git clone https://github.com/x/newrepo D:/repo/newrepo",
    "git clone https://github.com/x/newrepo D:/repo/AI/newrepo",
    "echo v | vercel env add KEY production",
    "pnpm build",
    "python -m pytest -q",
])
def test_always_never_rules_are_denied(cmd: str) -> None:
    assert run("Bash", {"command": cmd}) == "deny"


@pytest.mark.parametrize("cmd", [
    "git commit -m 'feat: x'",
    # regression 2026-10-25: a commit message that merely mentions the flag was blocked
    'git commit -q -m "feat: deny --no-verify and git stash in hooks"',
    # regression 2026-10-25: a heredoc writing a doc that mentions pytest was blocked as a long command
    "cat > notes.md <<'EOF'\n| rules | pytest and pnpm build |\nEOF\necho ok",
    "git push --force-with-lease origin feature",
    "git stash list",
    "python -m pytest tests/test_x.py -q",
    "git clone https://github.com/x/newrepo D:/repo/SaaS/newrepo",
    "wscript.exe //B //Nologo D:\\repo\\x\\scripts\\run-hidden.vbs; Register-ScheduledTask -TaskName t",
    "Unregister-ScheduledTask -TaskName t -Confirm:$false",
])
def test_normal_commands_stay_allowed(cmd: str) -> None:
    assert run("Bash", {"command": cmd}) is None


def test_worktree_remove_denied_while_node_modules_holds_a_link(tmp_path: Path) -> None:
    # regression 2026-10-28: removal followed node_modules/meter (a junction) and deleted the linked repo
    target = tmp_path / "target"
    target.mkdir()
    (tmp_path / "wt" / "node_modules").mkdir(parents=True)
    cmd = f'git worktree remove --force "{tmp_path / "wt"}"'
    assert run("Bash", {"command": cmd}) is None
    _winapi.CreateJunction(str(target), str(tmp_path / "wt" / "node_modules" / "meter"))  # what npm `file:` makes
    assert run("Bash", {"command": cmd}) == "deny"


def test_long_command_allowed_in_background_and_unattended() -> None:
    assert run("Bash", {"command": "pnpm build", "run_in_background": True}) is None
    assert run("Bash", {"command": "pnpm build"}, permission_mode="bypassPermissions") is None


def test_subagent_cannot_edit_governance_but_parent_can() -> None:
    target = {"file_path": "C:/Users/Michael/.claude/CLAUDE.md", "old_string": "a", "new_string": "b"}
    assert run("Edit", target, agent_id="sub-1") == "deny"
    assert run("Edit", target) is None


@pytest.mark.parametrize("cmd", [
    "sed -i 's/a/b/' C:/Users/M/.claude/projects/D--repo/memory/note.md",
    "rm C:/Users/M/.claude/projects/D--repo/memory/old.md",
    "python -c \"open('C:/Users/M/.claude/CLAUDE.md','w')\"",
    "echo x >> D:/repo/Lib/meter/CLAUDE.md",
])
def test_subagent_cannot_write_governance_through_shell(cmd: str) -> None:
    assert run("Bash", {"command": cmd}, agent_id="sub-1") == "deny"
    assert run("Bash", {"command": cmd}) is None


def test_subagent_can_read_governance_through_shell() -> None:
    assert run("Bash", {"command": "grep -n hook C:/Users/M/.claude/projects/D--repo/memory/MEMORY.md"},
               agent_id="sub-1") is None


# guard-write-target/AC-1
@pytest.mark.parametrize("cmd", [
    "sed -n 1,5p C:/Users/M/.claude/agents/README.md 2>/dev/null",
    "cat D:/repo/Lib/meter/CLAUDE.md 2>&1 | head -5",
    "grep -n x C:/Users/M/.claude/rules/shell.md > C:/tmp/out.txt",
])
def test_subagent_read_of_governance_is_not_a_write(cmd: str) -> None:
    assert run("Bash", {"command": cmd}, agent_id="sub-1") is None


# guard-write-target/AC-2, guard-write-target/MNC-1
@pytest.mark.parametrize("cmd", [
    "echo x > C:/Users/M/.claude/rules/shell.md",
    "echo x >> \"D:/repo/Lib/meter/CLAUDE.md\"",
    "cd C:/Users/M/.claude/hooks; echo x > guard.py",
    "cat a.md 2>/dev/null > C:/Users/M/.claude/agents/README.md",
])
def test_subagent_redirect_into_governance_is_denied(cmd: str) -> None:
    assert run("Bash", {"command": cmd}, agent_id="sub-1") == "deny"


# notion-prompt-removal/AC-1, notion-prompt-removal/MNC-1
def test_notion_writes_never_prompt() -> None:
    for name in ("update-page", "create-view", "delete-pages", "move-pages"):
        assert run(f"mcp__plugin_Notion_notion__notion-{name}", {}) is None


def _bad_repo_target(path: str) -> bool:
    out = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import guard; "
                          "from pathlib import Path; print(guard.bad_repo_target(Path(sys.argv[2])))",
                          str(HOOK.parent), path], capture_output=True, text=True, timeout=30,
                         env=ENV)
    return out.stdout.strip() == "True"


def test_repo_root_docs_is_allowed():
    """fleet-docs-home/AC-8: the fleet docs repo may live at D:/repo/docs."""
    assert not _bad_repo_target("D:/repo/docs")
    assert not _bad_repo_target("D:/repo/Docs")
    assert not _bad_repo_target("D:/repo/docs/x")


@pytest.mark.parametrize("name", ["foo", "docs2", "ai", "web"])
def test_other_bare_root_names_stay_denied(name):
    """fleet-docs-home/AC-9: only the single name docs is exempt; the root itself is still not a target."""
    assert _bad_repo_target(f"D:/repo/{name}")
    assert not _bad_repo_target("D:/repo")


# ---------------------------------------------------------------- fix-guard-init-branch (2026-11-02)

def _targets(cmd: str, cwd: str, shell: str = "bash") -> list[str] | str:
    """init_targets as POSIX strings, or 'UNRESOLVABLE' when the guard cannot resolve the command."""
    code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import guard\n"
            "try:\n"
            "    print(json.dumps([p.as_posix() for p in guard.init_targets(sys.argv[2], sys.argv[3], sys.argv[4])]))\n"
            "except guard.Unresolvable:\n"
            "    print(json.dumps('UNRESOLVABLE'))\n")
    out = subprocess.run([sys.executable, "-c", code, str(HOOK.parent), cmd, cwd, shell], capture_output=True,
                         text=True, timeout=30, env=ENV)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _decision(cmd: str, cwd: str, tool: str = "Bash") -> str | None:
    return run(tool, {"command": cmd}, cwd=cwd)


@pytest.mark.parametrize("cmd", [
    "git init -b main D:/repo/Lib/x", "git init --initial-branch main D:/repo/Lib/x", "git init -qb main D:/repo/Lib/x",
    "git init -bmain D:/repo/Lib/x", "git init --template D:/t D:/repo/Lib/x", "git init --shared D:/repo/Lib/x",
    "git init -- D:/repo/Lib/x"])
def test_init_option_values_are_not_targets(cmd):
    """fix-guard-init-branch/AC-1"""
    assert _targets(cmd, "D:/repo") == ["D:/repo/Lib/x"]
    assert _decision(cmd, "D:/repo") != "deny"


@pytest.mark.parametrize("cmd", [
    "git clone --branch dev https://h/r.git", "git clone --bra dev https://h/r.git", "git clone -c a=b https://h/r.git",
    "git clone https://h/r.git --depth 1"])
def test_clone_values_are_skipped_and_the_root_denied(cmd):
    """fix-guard-init-branch/AC-2"""
    assert _targets(cmd, "D:/repo") == ["D:/repo/r"]
    assert _decision(cmd, "D:/repo") == "deny"


@pytest.mark.parametrize("cmd", [
    "git -C D:/repo init junk", "git -c k=v --git-dir D:/g init D:/repo/junk", "cd D:/repo && git init junk",
    "cd D:/repo; git init junk", "cd D:/repo\ngit init junk", "git -C .. init junk"])
def test_working_directory_changes_are_followed(cmd):
    """fix-guard-init-branch/AC-3"""
    assert _targets(cmd, "D:/repo/Lib") == ["D:/repo/junk"]
    assert _decision(cmd, "D:/repo/Lib") == "deny"


def test_chained_dash_c_applies_left_to_right():
    """fix-guard-init-branch/AC-3"""
    assert _targets("git -C D:/repo -C Lib init x", "D:/repo/Lib") == ["D:/repo/Lib/x"]


def test_every_segment_is_judged():
    """fix-guard-init-branch/AC-4"""
    assert _targets("cd D:/repo/Lib && git init x", "D:/repo") == ["D:/repo/Lib/x"]
    assert _decision("git init D:/repo/Lib/x && git init D:/repo/bad", "D:/repo") == "deny"
    assert _decision("cd $X && git init y", "D:/repo") == "deny"


@pytest.mark.parametrize("cmd", ["git init -b main", "git init"])
def test_an_init_at_the_fleet_root_is_denied(cmd):
    """fix-guard-init-branch/AC-5 (bad_repo_target('D:/repo') stays False: test_other_bare_root_names_stay_denied)"""
    assert _targets(cmd, "D:/repo") == ["D:/repo"]
    assert _decision(cmd, "D:/repo") == "deny"


@pytest.mark.parametrize("cmd", [
    'git commit -m "git init D:/repo/x"', "cat > notes.txt <<'EOF'\ngit init D:/repo/x\nEOF",
    "echo git init D:/repo/x"])
def test_prose_is_not_an_init(cmd):
    """fix-guard-init-branch/AC-6"""
    assert _targets(cmd, "D:/repo/Lib") == []


@pytest.mark.parametrize("cmd,tool,target,denied", [
    ('git init "D:/repo/bad"', "Bash", "D:/repo/bad", True),
    ('git init "D:/repo/Lib/my proj"', "Bash", "D:/repo/Lib/my proj", False),
    ('bash -c "git init D:/repo/bad"', "Bash", "D:/repo/bad", True),
    ('pwsh -Command "git init D:/repo/bad"', "PowerShell", "D:/repo/bad", True)])
def test_quoted_and_wrapped_targets_are_read(cmd, tool, target, denied):
    """fix-guard-init-branch/AC-6"""
    assert _targets(cmd, "D:/repo/Lib", tool.lower()) == [target]
    assert (_decision(cmd, "D:/repo/Lib", tool) == "deny") is denied


def test_unparseable_inits_are_denied_and_other_commands_untouched():
    """fix-guard-init-branch/AC-7"""
    assert _targets('git init "D:/repo/bad', "D:/repo/Lib") == "UNRESOLVABLE"
    assert _targets("git clone --b dev https://h/r.git", "D:/repo/Lib") == "UNRESOLVABLE"
    assert _decision('git init "D:/repo/bad', "D:/repo/Lib") == "deny"
    assert _targets('echo "it\'s fine', "D:/repo/Lib") == []


@pytest.mark.parametrize("cmd,cwd,tool,target,denied", [
    (r"git init D:\repo\bad", "D:/repo", "Bash", "D:/repo/repobad", True),
    (r"git init D:\repo\bad", "D:/repo/Lib", "Bash", "D:/repo/Lib/repobad", False),
    (r"git init D:\repo\bad", "D:/repo/Lib", "PowerShell", "D:/repo/bad", True),
    (r'git init "D:\repo\bad"', "D:/repo/Lib", "Bash", "D:/repo/bad", True),
    (r'git init "D:\repo\Lib\x y"', "D:/repo/Lib", "PowerShell", "D:/repo/Lib/x y", False)])
def test_backslash_paths_follow_the_calling_shell(cmd, cwd, tool, target, denied):
    """fix-guard-init-branch/AC-8"""
    assert _targets(cmd, cwd, tool.lower()) == [target]
    assert (_decision(cmd, cwd, tool) == "deny") is denied


# ---------------------------------------- fix-guard-init-branch, code review round 1 regressions (2026-11-02)

@pytest.mark.parametrize("cmd,tool", [
    ('for d in */; do git -C "$d" pull; done', "Bash"), ('git -C "$(pwd)" status', "Bash"),
    ("git -C $DIR log --oneline", "Bash"), ("git status; git -C $x log", "Bash"), ("git -C ~ status", "Bash"),
    ("git -C $env:USERPROFILE status", "PowerShell"), ("cd $X && git -C sub status", "Bash")])
def test_dash_c_with_an_unknown_directory_is_fine_for_other_subcommands(cmd, tool):
    """fix-guard-init-branch/AC-3 (code review R1: only an init or clone needs the directory)"""
    assert _decision(cmd, "D:/repo/Lib/telefi", tool) != "deny"


@pytest.mark.parametrize("cmd", [
    "git commit -m @'\nfix: git init handling doesn't break\n'@",
    "$msg = @'\nthe guard's git init rule\n'@\ngit commit -m $msg",
    'Set-Content f.md @"\nnote: "don\'t" git init here\n"@'])
def test_powershell_here_strings_are_prose(cmd):
    """fix-guard-init-branch/AC-6 (code review R2)"""
    assert _targets(cmd, "D:/repo/Lib", "powershell") == []
    assert _decision(cmd, "D:/repo/Lib", "PowerShell") != "deny"


@pytest.mark.parametrize("cmd,tool", [
    ("if true; then git init D:/repo/bad; fi", "Bash"), ("for d in a b; do git init D:/repo/bad; done", "Bash"),
    ("{ git init D:/repo/bad; }", "Bash"), ("env git init D:/repo/bad", "Bash"), ("time git init D:/repo/bad", "Bash"),
    ("if ($true) { git init D:/repo/bad }", "PowerShell")])
def test_keywords_before_git_still_count_as_command_position(cmd, tool):
    """fix-guard-init-branch/AC-6 (code review F1)"""
    assert _targets(cmd, "D:/repo/Lib", tool.lower()) == ["D:/repo/bad"]


def test_msys_drive_paths_are_judged():
    """fix-guard-init-branch/AC-8 (code review F2)"""
    assert _targets("git init /d/repo/bad", "D:/repo/Lib") == ["D:/repo/bad"]


@pytest.mark.parametrize("cmd", ["git init D:/repo/Lib/$NAME", "git clone https://x/$R.git"])
def test_variable_targets_are_not_judged(cmd):
    """fix-guard-init-branch/AC-4 (code review F3: Known limits lists shell variables in a target)"""
    assert _targets(cmd, "D:/repo/Lib") == []


@pytest.mark.parametrize("cmd", ["git init --help", "git init -h"])
def test_help_creates_no_repo(cmd):
    """fix-guard-init-branch/AC-5 (code review H1)"""
    assert _targets(cmd, "D:/repo") == []


def test_a_subshell_cd_does_not_leak():
    """fix-guard-init-branch/AC-4 (code review H2)"""
    assert _targets("(cd D:/repo && git status); git init newrepo", "D:/repo/Lib") == ["D:/repo/Lib/newrepo"]


def test_another_drive_is_not_judged():
    """fix-guard-init-branch/AC-8 (code review T1)"""
    assert _targets("git init C:x", "D:/repo/Lib") == []


# ---------------------------------------------------------------- guard-linked-tree-delete (2026-12-05)
# Incident 2026-12-05: `git worktree remove ../cortex-wt-pr$n` in a loop, after `cd <repo>`, deleted the target of the
# npm `file:` junction node_modules/meter. The 2026-10-28 rule read the path literally (`$n`, from the event cwd).
# Measured 2026-12-05 (git 2.39.0, PowerShell 5.1): only `git worktree remove` emptied a junction's target; Git Bash
# `rm -rf`, `cmd rd /s /q` and `Remove-Item -Recurse` removed the junction alone. So git is denied, the rest noted.

@pytest.fixture
def linked(tmp_path: Path) -> dict:
    """<tmp>/Lib/meter (the link target) and <tmp>/Assistant/{cortex, wt-pr32, wt-pr35} with wt-pr32/node_modules/meter
    a junction to it, as `npm install` of a `file:` dependency makes on Windows; wt-pr35 has no link."""
    target = tmp_path / "Lib" / "meter"
    target.mkdir(parents=True)
    (target / "package.json").write_text("{}")
    (tmp_path / "Assistant" / "cortex").mkdir(parents=True)
    (tmp_path / "Assistant" / "wt-pr35" / "node_modules" / "x").mkdir(parents=True)
    wt = tmp_path / "Assistant" / "wt-pr32"
    (wt / "node_modules").mkdir(parents=True)
    _winapi.CreateJunction(str(target), str(wt / "node_modules" / "meter"))
    return {"root": tmp_path, "wt": wt, "repo": tmp_path / "Assistant" / "cortex", "target": target}


def _fill(template: str, linked: dict) -> str:
    wt = linked["wt"]
    return template.format(p=wt.as_posix(), w=str(wt), parent=wt.parent.as_posix(), repo=linked["repo"].as_posix(),
                           msys="/" + wt.drive[0].lower() + wt.as_posix()[2:])


def _noted(tool: str, cmd: str, **extra: object) -> tuple[dict | None, str]:
    """The hook's output and the guard-log lines this one run added."""
    before = GUARD_LOG.read_text(encoding="utf-8") if GUARD_LOG.exists() else ""
    out = hook(tool, {"command": cmd}, **extra)
    return out, (GUARD_LOG.read_text(encoding="utf-8") if GUARD_LOG.exists() else "")[len(before):]


# guard-linked-tree-delete/AC-1
def test_the_incident_command_is_denied(linked):
    """guard-linked-tree-delete/AC-1: the 2026-12-05 command, verbatim apart from the paths."""
    cmd = (f"cd {linked['repo'].as_posix()} && for n in 32 35 36; do git worktree remove ../wt-pr$n || "
           f"git worktree remove --force ../wt-pr$n; rm -f ../npmlog-pr$n.txt; done; git worktree list")
    assert run("Bash", {"command": cmd}) == "deny"


@pytest.mark.parametrize("tool,template,why", [
    ("Bash", "cd {repo} && for d in ../wt-pr32 ../wt-pr35; do git worktree remove --force $d; done", "linked"),
    ("Bash", "cd {repo} && for d in ../wt-pr35 ../wt-pr32; do git worktree remove $d; done", "linked"),
    ("Bash", "cd {repo} && export WT=.. && git worktree remove --force $WT/wt-pr32", "linked"),
    ("Bash", "cd {repo}; W=../wt-pr32; git worktree remove ${{W}}", "linked"),
    ("Bash", "cd {repo} && git worktree list --porcelain | while read p; do git worktree remove $p; done", "literal"),
    ("Bash", "cd {repo} && ls -d ../wt-* | xargs git worktree remove --force", "literal"),
    ("Bash", "cd {repo} && ls -d ../wt-* | xargs -I{{}} git worktree remove {{}}", "literal"),
    ("PowerShell", "cd {repo}; Get-ChildItem ..\\wt-* | ForEach-Object {{ git worktree remove $_ }}", "literal"),
    ("PowerShell", "cd {repo}; Get-ChildItem ..\\wt-* | % {{git worktree remove --force $_.FullName}}", "literal"),
    ("Bash", "cd {repo} && git worktree remove $(ls -d ../wt-*)", "literal"),
    ("Bash", "git worktree remove //nonexistent.invalid/share/wt", "literal"),
])
# guard-linked-tree-delete/AC-1
def test_a_worktree_named_by_a_loop_variable_or_pipe_is_resolved_or_denied(linked, tool, template, why):
    """guard-linked-tree-delete/AC-1 (review finding 1): loop words and NAME=value are substituted; a target still
    unknown (read, xargs, ForEach-Object, $(...), a network path) is denied with a request for a literal path."""
    out = hook(tool, {"command": _fill(template, linked)})
    assert out and out["permissionDecision"] == "deny", template
    assert ("meter" if why == "linked" else "literal path") in out["permissionDecisionReason"], out


@pytest.mark.parametrize("template", [
    "cd {repo} && for d in ../wt-pr35 ../absent; do git worktree remove $d; done",
    "cd {repo} && W=../wt-pr35 && git worktree remove --force $W",
])
# guard-linked-tree-delete/AC-1
def test_a_resolved_loop_over_worktrees_without_links_is_allowed(linked, template):
    """guard-linked-tree-delete/AC-1: expansion resolves the target; it is not a blanket denial of variables."""
    assert run("Bash", {"command": _fill(template, linked)}) is None


@pytest.mark.parametrize("tool,template", [
    ("Bash", 'git worktree remove "{p}"'), ("Bash", "git worktree remove -f {p}"),
    ("Bash", "git worktree remove --force --force {p}"), ("Bash", "git -C {repo} worktree remove ../wt-pr32"),
    ("Bash", "cd {repo}; git worktree remove ../wt-pr32"), ("Bash", "git worktree remove {msys}"),
    ("PowerShell", "git worktree remove --force {w}"), ("Bash", 'bash -c "git worktree remove {p}"'),
    ("Bash", "git worktree remove {parent}/wt-pr3*"),
])
# guard-linked-tree-delete/AC-2
def test_git_worktree_remove_of_a_tree_with_an_outside_link_is_denied(linked, tool, template):
    """guard-linked-tree-delete/AC-2: every path form; the message names the link and the rmdir-without-/s command."""
    out = hook(tool, {"command": _fill(template, linked)})
    assert out and out["permissionDecision"] == "deny", template
    reason = out["permissionDecisionReason"]
    assert "meter" in reason and "rmdir" in reason and "without /s" in reason, reason


@pytest.mark.parametrize("where", ["scoped", "one-down"])
# guard-linked-tree-delete/AC-2
def test_links_under_a_scope_or_one_level_down_count(tmp_path, where):
    """guard-linked-tree-delete/AC-2: <tree>/node_modules/@scope/x and <tree>/*/node_modules/x"""
    target = tmp_path / "outside"
    target.mkdir()
    tree = tmp_path / "tree"
    nm = {"scoped": tree / "node_modules" / "@acme", "one-down": tree / "pkg" / "node_modules"}[where]
    nm.mkdir(parents=True)
    _winapi.CreateJunction(str(target), str(nm / "meter"))
    assert run("Bash", {"command": f"git worktree remove --force {tree.as_posix()}"}) == "deny"


@pytest.mark.parametrize("tool,template", [
    ("Bash", "git worktree remove --force {plain}"), ("Bash", "git worktree remove {inside}"),
    ("Bash", "rm -f {p}/node_modules/meter"), ("PowerShell", "cmd /c rmdir {w}\\node_modules\\meter"),
    ("Bash", 'MSYS_NO_PATHCONV=1 cmd /c rmdir "{w}\\node_modules\\meter"'),
    ("Bash", "git worktree remove {p}/node_modules/meter"), ("Bash", "echo git worktree remove {p}"),
    ("Bash", "ls -R {p}"), ("Bash", "git worktree remove {deep}"),
])
# guard-linked-tree-delete/AC-2
def test_deletes_without_an_outside_link_stay_allowed(linked, tool, template):
    """guard-linked-tree-delete/AC-2: no link; a link into the tree itself (pnpm's .pnpm layout); the link alone;
    prose; and a link deeper than the bounded scan (<tree>/a/b/node_modules) is not judged."""
    root = linked["root"]
    plain = root / "plain"
    (plain / "node_modules" / "x").mkdir(parents=True)
    inside = root / "pnpmish"
    (inside / "node_modules" / ".pnpm" / "x").mkdir(parents=True)
    _winapi.CreateJunction(str(inside / "node_modules" / ".pnpm" / "x"), str(inside / "node_modules" / "x"))
    deep = root / "deep"
    (deep / "a" / "b" / "node_modules").mkdir(parents=True)
    _winapi.CreateJunction(str(linked["target"]), str(deep / "a" / "b" / "node_modules" / "meter"))
    cmd = template.format(plain=plain.as_posix(), inside=inside.as_posix(), deep=deep.as_posix(),
                          p=linked["wt"].as_posix(), w=str(linked["wt"]))
    assert run(tool, {"command": cmd}) is None, cmd


# guard-linked-tree-delete/AC-2
def test_a_commit_message_that_mentions_a_delete_is_a_real_allow(linked):
    """guard-linked-tree-delete/AC-2 (review finding 5): the hook completes (exit 0, no output); it does not crash."""
    cmd = _fill('git commit -m "git worktree remove {p}; rm -rf {p}"', linked)
    assert hook("Bash", {"command": cmd}, cwd=str(linked["root"])) is None


@pytest.mark.parametrize("tool,template", [
    ("Bash", "rm -rf {p}"), ("Bash", "rm -r {p}"), ("Bash", "rm -Rf {p}"), ("Bash", "rm --recursive --force {p}"),
    ("Bash", "cd {parent} && rm -rf wt-pr32"), ("Bash", "S={parent}; rm -rf $S/wt-pr32"),
    ("Bash", 'cmd //c rd /s /q "{w}"'), ("Bash", 'MSYS_NO_PATHCONV=1 cmd /c rmdir /s /q "{w}"'),
    ("PowerShell", "Remove-Item -Recurse -Force {p}"), ("PowerShell", "Remove-Item -LiteralPath '{p}' -Recurse"),
    ("PowerShell", "rm -r -fo {p}"), ("PowerShell", "rd /s {w}"), ("Bash", 'bash -c "rm -rf {p}"'),
    ("Bash", "for d in a b; do rm -rf {parent}/wt-*; done"), ("Bash", "rm -rf {p}/node_modules"),
])
# guard-linked-tree-delete/AC-3
def test_other_recursive_deletes_of_a_linked_tree_are_allowed_with_a_note(linked, tool, template):
    """guard-linked-tree-delete/AC-3 (D1): these forms removed only the junction when measured, so no denial; the
    outside link is still written to the guard log."""
    out, note = _noted(tool, _fill(template, linked))
    assert out is None, template
    assert "meter" in note and "outside" in note, note


@pytest.mark.parametrize("tool,cmd,says", [
    ("Bash", "rm -rf $UNKNOWN_DIR/build", "not inspected"),
    ("PowerShell", "Get-ChildItem C:/nowhere/wt | Remove-Item -Recurse -Force", "not inspected"),
    ("Bash", "ls -d ../wt-* | xargs rm -rf", "not inspected"),
    ("Bash", "rm -rf //nonexistent.invalid/share/wt", "network"),
])
# guard-linked-tree-delete/AC-3
def test_an_uninspectable_delete_is_allowed_with_a_logged_note(tool, cmd, says):
    """guard-linked-tree-delete/AC-3 (review findings 3, 7): unknown, pipeline and network targets are noted, fast."""
    start = time.monotonic()
    out, note = _noted(tool, cmd)
    assert out is None
    assert time.monotonic() - start < 2.0, "a network path must not be scanned"
    assert says in note, note


# guard-linked-tree-delete/AC-3
def test_an_input_that_breaks_the_scan_is_noted_and_later_rules_still_run():
    """guard-linked-tree-delete/AC-3 (review finding 4): the glob of `x*/C:` raised NotImplementedError, the hook
    exited 1 and skipped every later rule. Now: a note, and the python3 rule after it still denies."""
    out, note = _noted("Bash", 'rm -rf "x*/C:"; python3 x.py')
    assert out and out["permissionDecision"] == "deny" and "python3" in out["permissionDecisionReason"], out
    assert "not inspected" in note, note


@pytest.mark.parametrize("tool,template", [
    ("Bash", "cd {repo} && timeout 60 git worktree remove --force ../wt-pr32"),
    ("Bash", "cd {repo} && timeout -k 5 60s git worktree remove ../wt-pr32"),
    ("Bash", "cd {repo} && timeout --signal=KILL 2m git worktree remove ../wt-pr32"),
    ("Bash", "cd {repo} && stdbuf -o0 git worktree remove ../wt-pr32"),
    ("Bash", "cd {repo} && nice -n 10 git worktree remove ../wt-pr32"),
    ("Bash", "cd {repo} && nohup timeout 60 git worktree remove ../wt-pr32"),
    ("Bash", 'cd {repo} && cmd //c "git worktree remove ..\\wt-pr32"'),
    ("PowerShell", 'cd {repo}; cmd /c "git worktree remove ..\\wt-pr32"'),
    ("Bash", "cd {repo} && d=../wt-pr35; for d in ../wt-pr32; do :; done; git worktree remove $d"),
])
# guard-linked-tree-delete/AC-1
def test_a_worktree_removal_behind_a_launcher_or_a_quoted_cmd_is_denied(linked, tool, template):
    """guard-linked-tree-delete/AC-1 (second review): timeout, nice and stdbuf put the next word in command position;
    cmd /c "one quoted string" is read as a command line; a loop variable keeps its last value after done."""
    out = hook(tool, {"command": _fill(template, linked)})
    assert out and out["permissionDecision"] == "deny", template


@pytest.mark.parametrize("template", [
    "cd {repo} && timeout 60 git worktree remove ../wt-pr35",
    "cd {repo} && timeout 60 git status",
    "timeout 5 python -c 'print(1)'",
])
# guard-linked-tree-delete/AC-2
def test_a_launcher_in_front_of_a_safe_command_stays_allowed(linked, template):
    """guard-linked-tree-delete/AC-2: reading through a launcher does not deny what was allowed without it."""
    assert run("Bash", {"command": _fill(template, linked)}) is None


# ---------------------------------------------------------------- enforced-loop: cited, not built yet

@pytest.mark.xfail(strict=True, raises=AssertionError, reason="not built: the guard rule for git commit -n (track B)")
def test_ac12_enforced_loop_commit_n_is_denied() -> None:
    # enforced-loop/AC-12: placeholder, not the criterion's test
    assert run("Bash", {"command": "git commit -n -m x"}) == "deny"
