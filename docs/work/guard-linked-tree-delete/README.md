---
id: guard-linked-tree-delete
type: bugfix
status: spec-locked
touches: [harness]
layers:
  architecture: none
  component: none
  functional: none
  data: none
created: "2026-12-05"
owner: harness
lifecycle: false
---
# A recursive delete followed a node_modules link and emptied a shared library, past the existing guard rule

```mermaid
flowchart TD
  C[Shell command] --> W[Walk its segments: cd, NAME=value, export, for-in words, xargs, script blocks]
  W --> D{Recursive delete of a tree?}
  D -->|no| A[Allow]
  D -->|git worktree remove| G[Resolve the target, scan tree/node_modules and one level down, bounded]
  G -->|link pointing outside the tree| X[Deny, name the links and the safe command]
  G -->|target unknown: variable, pipe, xargs, network path, timeout, parse error| U[Deny, ask for a literal path]
  G -->|none, or links inside the tree| A
  D -->|rm -r, Remove-Item -Recurse, rmdir /s| S[Same resolve and scan]
  S -->|outside link, or target unknown, or the scan raised| N[Allow, note in the guard log]
  S -->|none| A
```

## References

### Local

| Source (file:line) | Status (working / partial / broken) | What it shows | Decision (extract / wrap / replace / ignore) + reason |
|---|---|---|---|
| C:/Users/Michael/.claude/hooks/guard.py:80 | broken | the 2026-10-28 rule denied `git worktree remove` while the worktree's node_modules held links, but read the path literally: a shell variable (`../wt-pr$n` in a `for` loop) and a `cd` earlier in the same command made it look in a folder that does not exist | replace: one command walker resolves `cd`, variables and loops for every delete form |
| C:/Users/Michael/.claude/hooks/guard.py:1 | partial | `init_targets` already walks command segments for the `git init` rule | extract: the walker becomes `command_segments` and serves both rules |
| C:/Users/Michael/.claude/tests/test_guard.py:325 | working | the incident command and every delete form as hook-level tests | extract: the regression cases live here |

### Web

| Source (URL) | Date checked | What it shows | Decision |
|---|---|---|---|
| n/a: the fault was reproduced locally from the incident command | - | no outside source was needed | - |

## Operating envelope

| Assumption | How it is observed (not hoped) | If violated |
|---|---|---|
| The PreToolUse hook runs for subagent tool calls as well as the main session | hooks/guard.py:1 denied a subagent's own edit of the guard on 2026-12-05, and earlier transcripts show it firing in subagents | refuse: a rule that cannot reach subagents needs another layer; report it |
| A dangerous link lives in `<tree>/node_modules`, an `@scope` under it, or `<tree>/*/node_modules` | AC-1 replays the 2026-12-05 command; both incidents (2026-10-28, 2026-12-05) were npm `file:` junctions at `node_modules/<name>` | flag: a junction elsewhere in a tree is not caught; listed under Known limits |
| The scan finishes well inside the hook's timeout | AC-3 covers the path the scan cannot read; a real run on live folders took 0.05 to 0.17 s per decision against a 2 s budget and entry caps; a network (UNC) target is not scanned at all (`python -m pytest tests/test_guard.py -q` runs in about 12 s for 152 cases) | flag: on expiry `git worktree remove` is denied and any other delete is allowed with a note logged |

## Root cause

The 2026-10-28 rule parsed the delete target as literal text and resolved it against the event's working folder. On 2026-12-05 an agent ran `cd <repo> && for n in 32 35 36; do git worktree remove ../wt-pr$n || git worktree remove --force ../wt-pr$n; done`. The rule looked for `../wt-pr$n/node_modules` relative to the wrong folder, found nothing and allowed it. Git then followed the `node_modules/<lib>` junction that `npm install` had created and deleted the shared library's contents, including its `.git`. A loop or pipe can also hand git the whole path (`for d in ../wt-pr32 ../wt-pr35; do git worktree remove $d`, `| xargs git worktree remove`, `ForEach-Object { git worktree remove $_ }`), which a literal reading can never resolve.

Which tools follow a junction was measured on 2026-12-05 on scratch junctions (git 2.39.0.windows.2, Git Bash, PowerShell 5.1.26100): `git worktree remove --force` emptied the junction's target; Git Bash `rm -rf`, `cmd /c rd /s /q` and `Remove-Item -Recurse -Force` each removed the tree and the junction and left the target's file in place. So only `git worktree remove` is the danger; the other forms are watched, not blocked.

## Observed vs expected

- **Observed:** on 2026-12-05 at 01:01 local the shared library folder was emptied by the command above; the guard allowed it and the agent reported that no hook blocked anything. Against the old guard, the test of that command fails with `assert None == 'deny'`.
- **Expected:**
  - **Path reading:** a `cd` earlier in the command, `NAME=value` and `export NAME=value`, `for NAME in <words>` (each word substituted in turn), globs, `bash -c` and MSYS paths are resolved before the scan. A variable set by `read`, a `$(...)`, an `xargs` or pipeline input, a PowerShell `$_`, and a network (UNC) path stay unknown.
  - **`git worktree remove`** (the one form measured to follow junctions): denied when the tree holds a node_modules link pointing outside it (the message names the links and `cmd /c rmdir "<link>"` without `/s`), and denied when its target stays unknown (the message asks for a literal path), as the `git init` rule does. Allowed for a tree with no such link, links that all point inside it (a pnpm layout), the link itself, and prose that merely mentions it.
  - **`rm -r`, `Remove-Item -Recurse`, `rmdir /s` / `rd /s`** (measured not to follow): never denied by this rule; an outside link, an unknown target, a pipeline target, or an input the scan cannot handle writes a note to stderr and the guard log, and the hook goes on to its other rules.

## Acceptance criteria

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | - | `git worktree remove` named through the shell: the 2026-12-05 command (a `cd`, then `for n in 32 35 36` over `../wt-pr$n` with a `--force` fallback), a `for d in <paths>` loop holding the whole path, `export WT=..`, `NAME=value`, `while read p`, `\| xargs` (with and without `-I{}`), PowerShell `ForEach-Object { ... $_ }`, `$(...)` and a network path, with a worktree whose node_modules holds a junction to an outside folder; then a loop and a `NAME=value` over worktrees with no such link | every first-group case is denied, naming the link when the target resolved and asking for a literal path when it did not; the second group is allowed | a first-group case is allowed, or a second-group case is denied | tests/test_guard.py |
| AC-2 | - | `git worktree remove` in every literal path form (quoted, `-f`, `--force --force`, `-C`, after `cd`, MSYS, PowerShell, `bash -c`, a glob) on a tree holding an outside link at the top level, under an `@scope` or one level down; then on a tree with no links, with links pointing inside it, on the link itself, prose (`echo`), and a quoted commit message | every first-group case is denied and its message names the link and the `rmdir` without `/s` command; every second-group case is allowed with the hook exiting 0 | a first-group case is allowed, a message lacks the link or the safe command, a second-group case is denied, or the hook exits non-zero | tests/test_guard.py |
| AC-3 | - | `rm -r` (every flag spelling), `Remove-Item -Recurse` and its aliases, and `rmdir /s` / `rd /s` on a tree holding an outside link; `rm -rf $UNKNOWN_DIR/build`; `Get-ChildItem <tree> \| Remove-Item -Recurse`; `\| xargs rm -rf`; a network path; and `rm -rf "x*/C:"; python3 x.py`, whose glob raises | each is allowed by this rule with a note in the guard log naming the outside link or saying "not inspected" (the network path within 2 s), the hook exits 0, and the later `python3` rule still denies | any of them is denied by this rule, has no note, takes 2 s or more, or the hook exits non-zero | tests/test_guard.py |

## Gate plan

| Risk | Kind (deterministic / qualitative) | Check | Blocking / advisory |
|---|---|---|---|
| the guard stops denying a link-following delete, or denies an ordinary delete | deterministic | python -m pytest tests/test_guard.py -q | blocking |
| the guard itself breaks and blocks every command | deterministic | one real command through the live hook after the change (run 2026-12-05 against the fix-round copy, JSON on stdin, on a scratch git worktree whose node_modules/meter is a junction: the incident loop, `xargs` and `ForEach-Object` forms were denied, `rm -rf` and a piped `Remove-Item -Recurse` were allowed with notes, `rm -rf "x*/C:"; python3 x.py` exited 0 with a note and the `python3` denial, and the junction's target kept its file; the live-hook run is due after the patch is applied) | blocking |

## Known limits

Not covered: a here-document fed to a shell (`bash <<X`), an alias, a function body or a variable that holds the command name (`G=git; $G worktree remove`), a launcher outside the listed ones (`timeout`, `nice`, `stdbuf`, `ionice`, `env`, `nohup`, `time`, `sudo`, `command`, `exec`), recursive deletes inside scripts or tools (`find -delete`, `rimraf`, `shutil.rmtree`), a junction directly under a tree that is not in a node_modules folder, a link under `<tree>/<child>/node_modules` when `<child>` is past the first 500 entries of the tree (a note is logged that the rest was not inspected), and a link deeper than `<tree>/*/node_modules`. PowerShell `$x = ...` assignments and `foreach ($x in ...)` are not read: for `git worktree remove` the target is then unknown and denied, for the other forms only noted. The tool measurement behind D1 is one machine on one day (git 2.39.0, PowerShell 5.1); a newer git, PowerShell 7 or another `rm` may behave differently and is not re-measured by the guard.

## Build amendments

| Stage | Change or discovery | Why (what exposed it) | Test |
|---|---|---|---|
| implement | deny only when a link points outside the tree being deleted | denying on any node_modules link would refuse the delete of every pnpm repo, whose top-level entries are junctions into its own `.pnpm` folder | tests/test_guard.py::test_deletes_without_an_outside_link_stay_allowed |
| implement | tests point `CLAUDE_GUARD_LOG` at a temp file | the hook tests wrote to the real guard log | none: test harness only, no hook behaviour |
| qa | D1, loosens: `rm -r`, `Remove-Item -Recurse` and `rmdir /s` are no longer denied on an outside link; they are allowed with a note. `git worktree remove` is denied on an outside link and also when its target is unknown | real delete behaviour per tool, measured 2026-12-05 on scratch junctions: `git worktree remove --force` emptied the target; Git Bash `rm -rf`, `cmd /c rd /s /q` and PowerShell 5.1 `Remove-Item -Recurse -Force` left it intact. Denying them would block `rm -rf node_modules` in any npm repo with a `file:` dependency for no protection | tests/test_guard.py::test_other_recursive_deletes_of_a_linked_tree_are_allowed_with_a_note, tests/test_guard.py::test_a_worktree_named_by_a_loop_variable_or_pipe_is_resolved_or_denied |
| qa | D2: `for NAME in <words>` substitutes each word, `export NAME=value` is read, `read NAME` makes NAME unknown, `xargs` and a pipeline into `Remove-Item` mark the target unknown, PowerShell `{ ... }` script blocks are walked as commands | a loop variable holding the whole path (`for d in ../wt-pr32 ../wt-pr35; do git worktree remove --force $d`) was allowed: a target starting with a variable was treated as unreadable and allowed (review finding 1) | tests/test_guard.py::test_a_worktree_named_by_a_loop_variable_or_pipe_is_resolved_or_denied, tests/test_guard.py::test_a_resolved_loop_over_worktrees_without_links_is_allowed |
| qa | `Get-ChildItem <tree> \| Remove-Item -Recurse` (no target word) writes a note | it was allowed with no note: no target was found, so nothing was inspected (review finding 3) | tests/test_guard.py::test_an_uninspectable_delete_is_allowed_with_a_logged_note |
| qa | every exception in this rule is caught at the rule boundary and per target, logged, and the other rules still run | `rm -rf "x*/C:"` raised NotImplementedError from the glob; the hook exited 1 and skipped every later rule (review finding 4) | tests/test_guard.py::test_an_input_that_breaks_the_scan_is_noted_and_later_rules_still_run |
| qa | the test helper fails on a non-zero hook exit and puts git on the hook's PATH | the commit-message allow case passed only because the hook crashed: with PATH empty, `staged_env_files` could not find git (review finding 5) | tests/test_guard.py::test_a_commit_message_that_mentions_a_delete_is_a_real_allow |
| qa | a network (UNC) target is not scanned: denied for `git worktree remove`, noted for the rest | a UNC target took 2.78 s against the 2 s budget (review finding 7) | tests/test_guard.py::test_an_uninspectable_delete_is_allowed_with_a_logged_note |
| review 2 | `timeout`, `nice`, `stdbuf` and `ionice` put the next word in command position | `timeout 60 git worktree remove <linked>` was allowed; the fleet rule gives every subprocess a timeout, so the wrapper is a common arrival channel | none: tightens AC-1 |
| review 2 | `cmd /c "one quoted string"` is read as a command line | the string was re-quoted whole, so git was never seen as the command | none: tightens AC-1 |
| review 2 | a loop variable keeps its last word after `done` | the walker restored the value from before the loop; bash does not | none: tightens AC-1 |
