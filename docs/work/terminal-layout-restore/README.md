---
id: terminal-layout-restore
type: feature
standard: 3
tier: T1
risk: []
status: shipped
touches: [harness]
layers: {architecture: none, component: none, functional: none, data: none}
created: "2026-12-08"
owner: harness
---
# A WezTerm restart brings back every tab, every pane and each pane's Claude session

```mermaid
flowchart TD
  T[Open tabs and panes in WezTerm] -->|rectangles + foreground program, every 30 s| S[save_session in terminal.lua]
  H[record-pane-session.ps1, SessionStart hook] -->|pane id to session id| S
  S -->|split tree per tab| R[repos.json workspaces]
  S -->|tab titles, active tab| J[session.json]
  J -->|on gui-startup| G[restore in terminal.lua]
  R --> G
  G -->|spawn, split, claude --resume id| N[Same tabs, panes and sessions]
```

## Purpose

Owner, 2026-12-08: check that a restart resumes the same layouts and reopens each pane's named Claude session. The check on the live terminal (a `Nexus` home tab with three Claude sessions side by side, a `Life` tab with one) found `session.json` holding `"tabs":[]`: a restart would have restored nothing.

Symptom: after a restart the home tab and any top-level repo tab come back empty or not at all, a third pane is lost, and a Claude pane can come back as a bare shell or as the wrong conversation.

Reproduce: open three Claude sessions in the home tab and one in a tab titled `Life`, wait 30 s, read `~/.claude/session.json` and `~/.claude/repos.json`.

Causes, each observed on the live terminal:

1. `save_session` skipped every tab whose title has no `/`, which is the home tab and every top-level repo.
2. Only the first two panes of a tab were saved and restored.
3. The pane-to-session binding was rejected when the hook's recorded directory differed from the tab's directory. The hook records the session's current directory, which moves when the agent works in a subfolder.
4. A pane was recognised as Claude by process name only, which reads `powershell` while Claude runs a tool.

Reuse: searched `~/.claude` for layout or session persistence: found `save_session`, `make_tab` and `pane_resume_cmd` in `terminal.lua`; extending them. The new pure logic goes in `layout.lua`, the same split as `attention.lua` and `pathlink.lua`.

## Goals and non-goals

Goal: any layout WezTerm can produce by splitting is saved and replayed, for repo tabs and the home tab. Non-goal: restoring scrollback, tabs outside the repo root, untitled tabs, or more than one window.

```mermaid
stateDiagram-v2
  [*] --> Live: tabs open
  Live --> Saved: autosave, focus change or close
  Saved --> Live: next autosave
  Saved --> Restored: restart within the session age limit
  Saved --> Home: restart after the limit
  Restored --> Live
  Home --> Live
```

## Behaviour

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | Cause 2 | the live home tab: three Claude columns of 72, 78 and 60 cells | save then restore gives three columns within one cell, each with its own session command | a pane is missing, resized or holds another pane's command | `tests/layout.test.lua` |
| AC-2 | Cause 1 | the live `Life` tab: one Claude pane | it is restored as one unsplit pane with its session command | it is split, or skipped | `tests/layout.test.lua` |
| AC-3 | Cause 2 | a pane beside two stacked panes, and a 2x2 grid | save then restore reproduces each rectangle within one cell | any rectangle differs | `tests/layout.test.lua` |
| AC-4 | Goals | a recipe saved before this change (`left`, `right`, `split`) or no recipe | it restores as before: one optional split, default 60/40 | an old recipe restores as a single pane or errors | `tests/layout.test.lua` |
| AC-5 | Causes 1, 3, 4 | the terminal as it is open now | every repo tab and the home tab are in `session.json`, and each pane bound to a Claude session is saved as `claude --resume` of that session | a tab is missing or a session is not in the saved layout | `tests/run-layout-tests.ps1` |

## Outcomes

| Dimension | Level | Row or n/a reason | AC |
|---|---|---|---|
| success | L3 | The live layout round-trips | AC-1 |
| invalid input | L3 | Overlapping rectangles (a zoomed pane) keep the last unzoomed recipe; no cut means one pane | AC-3 |
| dependency fails | L2 | A missing binding or transcript falls back to `claude --continue` | - |
| timeout | L1 | No call; file reads only | - |
| crash mid-step | L2 | The recipe is rewritten whole on the next save | - |
| concurrent actor | L1 | One WezTerm process writes the files | - |
| duplicate or replay | L2 | An unchanged layout is not rewritten | AC-1 |
| arrival channel | L1 | The terminal is the only caller | - |
| performance or cost | L2 | One directory read per tab per 30 s save | - |
| security | L2 | A session id is still accepted only when it is `[%w-]+` | - |
| data and compatibility | L3 | Old recipes still restore | AC-4 |
| operability | L3 | The live check reports each tab | AC-5 |

## Assumptions

| Assumption | Observed | If violated |
|---|---|---|
| WezTerm only makes panes by splitting one in two, so a straight cut always separates them | `wezterm cli list` 2026-12-08: columns at 0, 73 and 152 with one-cell dividers | keep: the tab restores as one pane with the first command |
| A session's transcript lives under the directory Claude was launched in | three live home-tab sessions have transcripts under `projects/D--repo` while the hook recorded subfolders | flag: the pane falls back to `claude --continue` |
| The restore path behaves at startup as it does in the test's stand-in pane | owner pilot 2026-12-08 12:50: one restart brought back `Nexus` with its three named sessions and `Life` with its session (`wezterm cli list`); the `Nexus` columns read 72, 68 and 70 cells afterwards against 72, 78 and 60 captured earlier that day | flag: column widths can drift when the splits are made before the window is maximized |

## Review follow-ups (code review 2026-12-30, `reviews/2026-12-30-code-6721b1e1.md`)

| # | Finding | State | Test |
|---|---|---|---|
| 1 | The SessionStart hook deleted a pane's session binding after 7 days even while the pane was open, so a long-open Claude pane was saved as `claude --continue` | fixed 2026-12-30: a binding is deleted only when it is old and its pane is closed; unknown open panes delete nothing (`scripts/pane-session-reap.ps1`) | `tests/test-pane-session-reap.ps1` (4 checks; 2 fail against the old age-only rule) |
| 2 | The live check skipped unbound panes and still printed a pass | fixed 2026-12-30: a pane saved as `claude --continue` is a `LIVE FAIL` | `tests/run-layout-tests.ps1`, live part |
| 3 | Layouts are keyed by tab title, so two tabs of one repo restore the same sessions | open; accepted in `terminal-root-tab`, not addressed here | none |
| 4 | Pane fractions are rounded to 2 decimals; a port drifted up to 3 cells at width 212, AC-1 allows one | open | none |

Known state after the fix: the `Life` tab has one Claude pane whose binding was already deleted; the live check fails for it until Claude is restarted in that pane.
