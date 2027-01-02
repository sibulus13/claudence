---
id: agent-session
type: feature
standard: 3
tier: T1
risk: []
status: spec-locked
baseline: {hash: "sha256:c047605c747655a36f1a0521c2cc2bcc4cc8619b06e08fb171dd44bc7bd39c72", date: "2027-01-02"}
touches: [harness]
layers: {architecture: none, component: none, functional: none, data: none}
created: "2027-01-02"
owner: harness
---
# A skill starts and stops named headed Claude sessions in the WezTerm tab "🤖 io"

```mermaid
flowchart TD
  S["/agent-session up name"] --> L[wezterm cli list]
  L -->|no tab titled 🤖 io| N[spawn a tab in the caller's window, title it 🤖 io]
  L -->|tab exists| P[split its largest pane along the longer side]
  N --> C["claude -n name --remote-control name 'Read the brief ...'"]
  P --> C
  C --> R[record name and pane in state/agent-sessions.json]
  D["/agent-session down name"] -->|pane still in the agents tab| K[kill that pane, drop the record]
```

## Purpose

Owner, 2027-01-02: a skill that dispatches a new headed agent session with a name, Remote Control on by default, in a pane of a WezTerm tab (made when missing; first called `agents`, renamed `🤖 io` by the owner the same day), so the lifecycle of headed sessions can be started and stopped from a session. Use cases: a topic that leaves the main thread, a second agent to confer with, an implementation started elsewhere.

Reuse: searched `~/.claude/scripts/`, `~/.claude/skills/`, `~/.claude/agents/` and Cortex `agents/` for a session starter: found `scripts/open-workspace.ps1`, which opens one WezTerm workspace per project with `claude --continue` and a shell. It holds a different unit (a project workspace, unnamed session, no stop, no Remote Control), so none fit; `scripts/agent_session.py` is new and shares no role with it. No persona is added: the new session is a plain Claude session.

## Goals and non-goals

Goal: one command starts a named session in the agents tab with a brief, one lists the live ones, one stops a named one. Non-goals: arranging the panes in a grid, restoring these sessions after a terminal restart, choosing a model or permission mode, and messaging the session (that is `SendMessage`).

```mermaid
stateDiagram-v2
  [*] --> Running: up
  Running --> [*]: down, or the session exits and its pane closes
```

## Behaviour

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | Goals | `up` with no tab titled `🤖 io`, and with one | none: a tab is spawned in the caller's window and titled `🤖 io`; one: its largest pane is split along its longer side and no pane is moved | a second agents tab is made, or `--move-pane-id` is used | `tests/test_agent_session.py` |
| AC-2 | Goals | `up <name>` with and without a brief and `--no-rc` | `claude` starts in the given folder with `-n <name>`, `--remote-control <name>` unless `--no-rc`, and a first prompt naming the brief; a name that is not a lower-case slug or a missing brief is refused before any terminal call | the session is unnamed, Remote Control is off by default, or a bad name reaches the command line | `tests/test_agent_session.py` |
| AC-3 | Goals | `up` of a live name; `down`; `status`; a record whose pane is gone or now sits in another tab | a live name is refused; `down` kills only that session's pane; `status` lists live sessions; a stale record kills nothing | a pane outside the agents tab is killed | `tests/test_agent_session.py` |
| AC-4 | Goals | the terminal refuses the split, the largest pane is under twice 60 columns or 15 rows, a call hangs, the command line gets a bad name | each is a named failure with exit 1, nothing is recorded, and every call has a 15 s limit | a failure is silent or waits for ever | `tests/test_agent_session.py` |

## Outcomes

| Dimension | Level | Row or n/a reason | AC |
|---|---|---|---|
| success | L3 | A named session runs in the agents tab | AC-1 |
| invalid input | L3 | Bad name and missing brief are refused before any call | AC-2 |
| dependency fails | L3 | A refusal by the terminal is reported in its own words | AC-4 |
| timeout | L3 | Every terminal call ends after 15 s | AC-4 |
| crash mid-step | L2 | A pane spawned but not recorded stays open and is closed by hand; nothing else is left | - |
| concurrent actor | L1 | Two sessions starting the same name at the same moment could both start; rare, and visible | - |
| duplicate or replay | L3 | A live name is refused | AC-3 |
| arrival channel | L1 | The command line is the only caller | - |
| performance or cost | L1 | Two or three terminal calls per start | - |
| security | L3 | The name is a fixed slug pattern and every argument is passed as a list, never through a shell | AC-2 |
| data and compatibility | L1 | One new state file, not tracked by git | - |
| operability | L3 | `status` lists what runs | AC-3 |

## Assumptions

| Assumption | Observed | If violated |
|---|---|---|
| `wezterm cli` spawn and split-pane are safe from an outside process | 2027-01-02: the crash of that day came from `split-pane --move-pane-id` run inside the terminal's own handler (`docs/2027-01-02-wezterm-crash-in-terminal-selftest-rca.md`); `scripts/open-workspace.ps1` has used plain spawn and split since 2026 | flag: stop using the skill and record the crash |
| `wezterm cli list` prints UTF-8 (pane titles hold emoji) | first real run 2027-01-02 failed reading it as cp1252; now read as UTF-8, with a test | flag: the list cannot be read and `up` fails with a named error |
| The tab title `🤖 io` renders and survives the command line | 2027-01-02: `wezterm cli list` returns the title unchanged and `wezterm ls-fonts --text` maps the emoji to Noto Color Emoji; the owner's eye is the last check | flag: change the `TAB` constant |
| The new session starts in the caller's folder | owner 2027-01-02, after the first run was started in `~/.claude` and lost the fleet rules | keep: `--cwd` overrides |
| `claude -n <name> --remote-control <name>` is accepted together | `claude --help` on 2.1.358 lists both; first real run 2027-01-02 | flag: drop `-n` or pass only `--remote-control` |
| Taste rows applied: "lifecycle from design" and "smallest complete change" fit this work | one instance per name, a stop control, and the pane closes when the session ends | keep: the rows are advice, not a runtime condition |
