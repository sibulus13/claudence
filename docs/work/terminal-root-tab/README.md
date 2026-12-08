---
id: terminal-root-tab
type: feature
standard: 3
tier: T1
risk: []
status: spec-locked
touches: [harness]
layers: {architecture: none, component: none, functional: none, data: none}
created: "2026-12-08"
owner: harness
---
# Alt+O can open the repo root itself as a second tab beside Nexus

```mermaid
flowchart TD
  O[Alt+O launcher] -->|git walk + EXTRA_PROJECTS + the root record| C[Choices]
  C -->|pick Repo, id = root path| M[make_tab, title '.']
  M -->|title '.' maps to the root in tab_dir| S[save_session]
  S -->|tab titles| J[session.json]
  S -->|layout under key '.'| R[repos.json workspaces]
  J -->|on gui-startup, '.' restores in the plain root path| G[Root tab with its panes and sessions]
  R --> G
```

## Purpose

Owner, 2026-12-08: the fuzzy opener should also open the repo directory itself, so a second repo-root tab can sit beside the `Nexus` home tab.

Before: `discover_repos` lists directories with a `.git` child plus `EXTRA_PROJECTS`. The repo root has neither, so Alt+O never offered it. A root tab also needs its own identity: a tab's title keys its saved layout, so a second tab titled `Nexus` would share the home tab's layout.

Reuse: searched `~/.claude/terminal.lua` for the launcher and tab identity: found `discover_repos`, `launch_repo`, `tab_dir`, `REPO_ALIASES` and the restore loop in `gui-startup`; extending them. No new function.

## Goals and non-goals

Goal: one launcher entry, `Repo  ·  .`, opens a tab in the repo root that is saved and restored like any repo tab, with its own layout and Claude sessions. Non-goal: pinning the root with Alt+P (it still reports "Not inside" the root), and telling two root tabs opened from the launcher apart (they share the title `.`, as two tabs of one repo already do).

```mermaid
stateDiagram-v2
  [*] --> Listed: Alt+O
  Listed --> Open: pick Repo
  Open --> Saved: autosave, focus change or close
  Saved --> Open: restart within the session age limit
```

## Behaviour

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | Goals | Alt+O is opened and the root entry is picked | the launcher lists the root under the identity `.`, and the pick is resolved by its id before the outside-the-root branch | the entry is missing, or the pick is handled as an outside-the-root extra | `tests/launcher.tests.ps1` |
| AC-2 | Goals | a root tab is open at an autosave, and at the next start | `tab_dir` and the restore loop both give it the plain root path, and the live tab is in `session.json` with its layout | it is saved or restored as `<root>/.`, or is missing from the session | `tests/launcher.tests.ps1`, `tests/run-layout-tests.ps1` |

## Outcomes

| Dimension | Level | Row or n/a reason | AC |
|---|---|---|---|
| success | L3 | The root tab opens from Alt+O and is saved | AC-1 |
| invalid input | L3 | The root is not under the root, so the pick is resolved by its id first and is never opened as an outside-the-root extra | AC-1 |
| dependency fails | L2 | A missing transcript falls back to `claude --continue`, as for every tab | - |
| timeout | L1 | No new call | - |
| crash mid-step | L1 | No new state beyond the existing session files | - |
| concurrent actor | L1 | One WezTerm process writes the files | - |
| duplicate or replay | L2 | Two root tabs share the title `.` and one saved layout, as two tabs of one repo do | - |
| arrival channel | L1 | The launcher is the only caller | - |
| performance or cost | L1 | One table insert per Alt+O | - |
| security | L1 | No new input or command | - |
| data and compatibility | L3 | The home tab keeps the title `Nexus` and its saved layout | AC-2 |
| operability | L3 | The live check reports the root tab | AC-2 |

## Assumptions

| Assumption | Observed | If violated |
|---|---|---|
| A tab titled `.` is saved by the 30 s autosave like any repo tab | live run 2026-12-08: Alt+O, typed `Repo`, Enter; `wezterm cli list` showed tab `.` with two panes at `PS D:\repo>`, `session.json` listed `.`, and `tests/run-layout-tests.ps1` passed for it | flag: the live layout test fails with the tab's title |
| A trailing `/.` on the directory changes Claude's project slug | `transcript_exists` in `terminal.lua` replaces only `:`, `/`, `\` and space | keep: the pane falls back to `claude --continue` |
| The restore loop behaves at startup as the source reads | not run: a restart ends the owner's live sessions | flag: owner pilot, at the next restart |
