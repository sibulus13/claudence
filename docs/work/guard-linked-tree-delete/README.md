---
id: guard-linked-tree-delete
type: bugfix
status: draft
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
  C[Shell command] --> W[Walk its segments: cd, variables, loops]
  W --> D{Recursive delete of a tree?}
  D -->|no| A[Allow]
  D -->|yes| S[Scan tree/node_modules and one level down, bounded]
  S -->|link pointing outside the tree| X[Deny, name the links and the safe command]
  S -->|none, or links inside the tree| A
  S -->|cannot read the path| N[Allow, note in the guard log]
```

## References

### Local

| Source (file:line) | Status (working / partial / broken) | What it shows | Decision (extract / wrap / replace / ignore) + reason |
|---|---|---|---|
| C:/Users/Michael/.claude/hooks/guard.py:80 | broken | the 2026-10-28 rule denied `git worktree remove` while the worktree's node_modules held links, but read the path literally: a shell variable (`../wt-pr$n` in a `for` loop) and a `cd` earlier in the same command made it look in a folder that does not exist | replace: one command walker resolves `cd`, variables and loops for every delete form |
| C:/Users/Michael/.claude/hooks/guard.py:1 | partial | `init_targets` already walks command segments for the `git init` rule | extract: the walker becomes `command_segments` and serves both rules |
| C:/Users/Michael/.claude/tests/test_guard.py:334 | working | the incident command and every delete form as hook-level tests | extract: the regression cases live here |

### Web

| Source (URL) | Date checked | What it shows | Decision |
|---|---|---|---|
| n/a: the fault was reproduced locally from the incident command | - | no outside source was needed | - |

## Operating envelope

| Assumption | How it is observed (not hoped) | If violated |
|---|---|---|
| The PreToolUse hook runs for subagent tool calls as well as the main session | hooks/guard.py:1 denied a subagent's own edit of the guard on 2026-12-05, and earlier transcripts show it firing in subagents | refuse: a rule that cannot reach subagents needs another layer; report it |
| A dangerous link lives in `<tree>/node_modules`, an `@scope` under it, or `<tree>/*/node_modules` | AC-1 replays the 2026-12-05 command; both incidents (2026-10-28, 2026-12-05) were npm `file:` junctions at `node_modules/<name>` | flag: a junction elsewhere in a tree is not caught; listed under Known limits |
| The scan finishes well inside the hook's timeout | AC-3 covers the path the scan cannot read; a real run on live folders took 0.05 to 0.17 s per decision against a 2 s budget and entry caps (`python -m pytest tests/test_guard.py -q` runs in about 12 s for 139 cases) | flag: on expiry the command is allowed and a note is logged |

## Root cause

The 2026-10-28 rule parsed the delete target as literal text and resolved it against the event's working folder. On 2026-12-05 an agent ran `cd <repo> && for n in 32 35 36; do git worktree remove ../wt-pr$n || git worktree remove --force ../wt-pr$n; done`. The rule looked for `../wt-pr$n/node_modules` relative to the wrong folder, found nothing and allowed it. Git then followed the `node_modules/<lib>` junction that `npm install` had created and deleted the shared library's contents, including its `.git`. The rule also covered only `git worktree remove`, not `rm -r` or `Remove-Item -Recurse`, which follow links the same way.

## Observed vs expected

- **Observed:** on 2026-12-05 at 01:01 local the shared library folder was emptied by the command above; the guard allowed it and the agent reported that no hook blocked anything. Against the old guard, the test of that command fails with `assert None == 'deny'`.
- **Expected:**
  - **Delete forms:** `rm -r` in any flag spelling, `Remove-Item -Recurse` and its aliases, `rmdir /s` and `rd /s` (PowerShell or `cmd /c`), and `git worktree remove` in every path form are checked.
  - **Path reading:** a `cd` earlier in the command, `NAME=value` variables, `for` loops over literals, globs, `bash -c` and MSYS paths are resolved before the scan.
  - **Deny:** when the tree holds a node_modules link that points outside the tree, the command is denied and the message names the links and the safe command (`cmd /c rmdir "<link>"` without `/s`, which removes only the link).
  - **Allow:** a tree with no such links, a tree whose links all point inside it (a pnpm layout), deleting the link itself, and prose that merely mentions a delete.
  - **Unreadable path:** the command is allowed and a note goes to stderr and the guard log (the hook rules require failing open with a record).

## Acceptance criteria

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | - | the 2026-12-05 command (a `cd`, then a `for` loop running `git worktree remove ../wt-pr$n` with a `--force` fallback) on worktrees whose node_modules holds a junction to an outside folder | denied | allowed | tests/test_guard.py |
| AC-2 | - | each delete form and path form listed under Expected, on a tree holding an outside link (top level, under an `@scope`, one level down); then the same forms on a tree with no links, with links pointing inside the tree, on the link itself, and inside a quoted commit message | every first-group case is denied and its message names the link and the `rmdir` without `/s` command; every second-group case is allowed | a first-group case is allowed, a message lacks the link or the safe command, or a second-group case is denied | tests/test_guard.py |
| AC-3 | - | `rm -rf $UNKNOWN_DIR/build`, a target the guard cannot resolve | allowed, with a note written to the guard log | denied, or allowed with no note | tests/test_guard.py |

## Gate plan

| Risk | Kind (deterministic / qualitative) | Check | Blocking / advisory |
|---|---|---|---|
| the guard stops denying a link-following delete, or denies an ordinary delete | deterministic | python -m pytest tests/test_guard.py -q | blocking |
| the guard itself breaks and blocks every command | deterministic | one real command through the live hook after the change (run 2026-12-05: a delete of a test tree holding a junction was denied; after removing the link with `cmd /c rmdir` the delete went through and the junction's target kept its file) | blocking |

## Known limits

Not covered: recursive deletes inside scripts or tools (`find -delete`, `rimraf`, `shutil.rmtree`), a junction directly under a tree that is not in a node_modules folder, and PowerShell `$x = ...` assignments (a glob still catches `prefix$var`).

## Build amendments

| Stage | Found | Change |
|---|---|---|
| implement | denying on any node_modules link would refuse the delete of every pnpm repo, whose top-level entries are junctions into its own `.pnpm` folder | deny only when a link points outside the tree being deleted |
| implement | the hook tests wrote to the real guard log | tests point `CLAUDE_GUARD_LOG` at a temp file |
