---
id: terminal-keymap-ad
type: feature
standard: 3
tier: T1
risk: []
status: spec-locked
baseline: {hash: "sha256:41b1f8e9f9a37c282defa3020e163ff70fcd8c24caa311189d1aec8ce7817cc1", date: "2026-12-31"}
touches: [harness]
layers: {architecture: none, component: none, functional: none, data: none}
created: "2026-12-30"
owner: harness
---
# A and D are the left / right pair for panes and tabs

```mermaid
flowchart LR
  K[Key press] -->|Alt+A / Alt+D| P[Previous / next pane]
  K -->|Alt+Shift+A / Alt+Shift+D| T[Previous / next tab]
  K -->|Alt+Shift+W / Alt+Shift+S| M[Move tab left / right]
```

## Purpose

Owner, 2026-12-30: A and D should be the main control for every left / right move in WezTerm. Tabs switched on `Alt+W` / `Alt+S`, a second pair to remember; they now switch on `Alt+Shift+A` / `Alt+Shift+D`. Moving a tab stays on `Alt+Shift+W` / `Alt+Shift+S` (owner, same day, after trying `Alt+Shift+A` / `D` for it).

Reuse: searched `~/.claude/terminal.lua`, `keymap.txt` and `tests/keymap.tests.ps1` for the tab bindings: found the `config.keys` rows, the cheat-sheet rows and the live-config tests; extending them. No new file besides this work item.

## Goals and non-goals

Goal: one pair of letters for left / right, with the modifier choosing pane or tab. Non-goal: the dormant Zellij config in `~/dotfiles`, and workspace cycling (`Alt+[` / `Alt+]`).

```mermaid
stateDiagram-v2
  [*] --> Pane: Alt+A / Alt+D
  [*] --> Tab: Alt+Shift+A / Alt+Shift+D
  Tab --> Tab: Alt+Shift+W / Alt+Shift+S moves it
```

## Behaviour

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | Goals | the live `terminal.lua` is read | `Alt+A` / `Alt+D` switch panes, `Alt+Shift+A` / `Alt+Shift+D` switch tabs, `Alt+Shift+W` / `Alt+Shift+S` move the tab, and `Alt+W` / `Alt+S` are unbound | a tab switch is on W or S, or any of the six bindings is missing | `tests/keymap.tests.ps1` |
| AC-2 | Goals | the conflict checker runs on the live config and cheat sheet | no stolen key, no duplicate, and the cheat sheet matches the config | the checker exits 1 | `tests/keymap.tests.ps1` |

## Outcomes

| Dimension | Level | Row or n/a reason | AC |
|---|---|---|---|
| success | L3 | The six bindings are in the live config and WezTerm loads it | AC-1 |
| invalid input | L3 | A binding left on W or S for tab switching fails the live-config test | AC-1 |
| dependency fails | L2 | A global hook that steals a key is caught by the conflict checker | AC-2 |
| timeout | L1 | No new call | - |
| crash mid-step | L1 | A key binding keeps no state | - |
| concurrent actor | L1 | One WezTerm process reads the config | - |
| duplicate or replay | L3 | A combo bound twice fails the checker | AC-2 |
| arrival channel | L1 | The keyboard is the only caller | - |
| performance or cost | L1 | No new work per key press | - |
| security | L1 | No new input or command | - |
| data and compatibility | L2 | `Alt+W` / `Alt+S` stop switching tabs; the cheat sheet shows the new keys | AC-1 |
| operability | L3 | `Alt+/` shows the new rows | AC-2 |

## Assumptions

| Assumption | Observed | If violated |
|---|---|---|
| No other software hooks `Alt+Shift+A` or `Alt+Shift+D` globally | owner pressed the keys live 2026-12-30 and approved ("looks good"); `wezterm show-keys` lists both | flag: add the thief to the reserved table in `scripts/check-keymap-conflicts.ps1` and pick another modifier |
