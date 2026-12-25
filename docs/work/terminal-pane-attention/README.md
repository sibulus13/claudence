---
id: terminal-pane-attention
type: feature
standard: 3
tier: T2
risk: [removal]
status: shipped
touches: [harness]
layers: {architecture: none, component: none, functional: none, data: none}
created: "2026-12-15"
owner: harness
---
# A finished session lights its own pane, until that pane gets focus

```mermaid
flowchart TD
  S[Claude Code Stop or permission event] -->|payload with background_tasks| N[notify-attention.ps1]
  N -->|flag file per pane, unless sub-agents still run| F[workspaces/attention/pane-N.json]
  F -->|read each tick| D[attention.lua decide and tint_plan]
  D -->|tab dot, pane tint, clear on focus| T[terminal.lua]
```

## Purpose

Owner, 2026-12-15: when a session has finished its output and has no sub-agents still running, light up that pane to get attention, and stop as soon as that pane is focused.

Before: the finished session's tab got an amber dot, which cleared after the tab had been in front for 5 seconds, whichever pane was focused; the dot also appeared while background sub-agents were still working. After: the pane itself is tinted dark amber as well, both clear the moment that pane has focus, and a stop with sub-agents in flight raises nothing.

Reuse: searched `~/.claude` for the attention role: found `attention.lua`, `terminal.lua` and `telemetry/notify-attention.ps1`; extending all three, no second mechanism.

## Goals and non-goals

Goal: in a tab split into several panes, see which pane is waiting, and have the signal mean "waiting on you". Non-goal: a sound, a Windows toast, or holding the signal for background shell commands.

```mermaid
stateDiagram-v2
  [*] --> Quiet
  Quiet --> Held: stop with sub-agents running
  Held --> Quiet: session runs its next turn
  Quiet --> Lit: stop with nothing running, or a permission request
  Lit --> Quiet: its pane gets focus
  Lit --> Quiet: pane closed, or 12 hours old
```

## Behaviour

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | Purpose | a flag for a pane in the active tab while another pane of that tab has focus, or while the window is not focused | the tab and the pane stay flagged, nothing is removed | the flag clears because the tab is in front, or while the owner is in another app | `tests/attention.test.lua` |
| AC-2 | Purpose | a flag whose pane is the focused pane of a focused window | the flag is removed on that tick | it waits for a dwell | `tests/attention.test.lua` |
| AC-3 | States | Stop payload with a sub-agent, workflow or teammate task whose status is running or unknown | no flag file is written | the pane lights up while agents still work | `tests/test_notify_attention.py` |
| AC-4 | States | Stop payload with no tasks, a finished sub-agent or only a running shell task; or a permission request while a sub-agent runs | the flag file is written | the signal is lost or a permission request is held | `tests/test_notify_attention.py` |
| AC-5 | Purpose | panes flagged now against panes tinted before | only newly flagged panes are tinted, and panes no longer flagged are reset | the escape is re-sent every tick, or a tint is left behind | `tests/attention.test.lua` |
| AC-6 | States | Stop payload with a running shell or monitor task and no running agent | the flag file is written with `not_before` 120 seconds ahead, and the status bar ignores it until then | the pane lights up at once while a script the session waits for still runs, or a long-running server holds the signal for ever | `tests/test_notify_attention.py` |
| AC-7 | States | a new turn starts in a flagged session (the owner's prompt, or a finished task waking it) | the pane's flag file is removed | the pane stays lit while the agent is working again | `tests/test_notify_attention.py` |
| AC-8 | States | Stop payload with a running shell or monitor task whose description starts with `job:` or with `service:` | `job:` writes no flag (held like an agent); `service:` writes the flag with no delay | a long script lights the pane before it ends, or a server delays or hides the signal | `tests/test_notify_attention.py` |

## Outcomes

| Dimension | Level | Row or n/a reason | AC |
|---|---|---|---|
| success | L3 | The waiting pane is tinted and its tab dotted until it is focused | AC-2 |
| invalid input | L3 | A payload without `background_tasks` raises the flag as before | AC-4 |
| dependency fails | L1 | An unreadable flag file is skipped for that tick, as before | - |
| timeout | L1 | Local file reads only | - |
| crash mid-step | L1 | After a config reload the first tick resets every pane that has no flag, so a tint cannot outlive a reload | - |
| concurrent actor | L1 | One flag file per pane; sessions never share one | - |
| duplicate or replay | L3 | A repeated stop overwrites the same file; the tint is applied once per transition | AC-5 |
| arrival channel | L1 | Hooks are the only writers | - |
| performance or cost | L3 | One escape per transition, not per tick | AC-5 |
| security | L1 | No secrets read or written | - |
| data and compatibility | L3 | Flag file format unchanged; the 5-second dwell on the tab is removed, and a stop is no longer signalled while sub-agents run | AC-2 |
| operability | L1 | Header comments in `attention.lua` and `terminal.lua` state the rules | - |

## Approach

Baseline: the tab dot with a 5-second dwell on the tab, raised on every stop.

| Dimension | A: keep the tab dot, add the pane number to the tab title | B: recommended (tint the pane background, clear on pane focus, hold while agents run) | C: a Windows toast per stop |
|---|---|---|---|
| Shows which pane | - a number to look up | + the pane itself changes | - names a repo, not a pane |
| Stops when attended | 0 tab dwell | + pane focus | - needs a click to dismiss |
| Build complexity | + | 0 one escape per transition | - a second channel |
| Reversibility | + | + three files | + |

Chosen: **B**.

## Probe

[Probe of 2026-12-15](evidence/2026-12-15-probe.md): a sample flag in the live terminal survived under the new rule where the old dwell would have removed it, and the stop payload handling was probed on PowerShell 5.1.

## Assumptions

| Assumption | Observed | If violated |
|---|---|---|
| The Stop payload carries `background_tasks`, each with `type` and `status` | hooks reference, read 2026-12-15 through a summarising fetch; no live payload captured yet | keep: without the field the flag is raised as before; an unknown status holds the signal |
| A held stop is followed by another turn when the last sub-agent reports back, and that turn's Stop raises the flag | Claude Code behaviour seen in sessions, not a documented guarantee | flag: a session could finish silently; add a SubagentStop hook that raises the flag when no tasks remain |
| `pane:inject_output` with OSC 11 changes a local pane's default background, and OSC 111 puts it back | owner saw the tint and its clear on focus in the pilot, 2026-12-15 | flag: fall back to marking the pane in the tab title |
| Claude Code's screen redraws use the default background, so the tint stays visible | not checked | flag: same fallback |

## Pilot

Owner, 2026-12-15, after one live run in the real terminal: "Looks good, lets mark this done". The tint showed and cleared on focus (owner rule 2026-11-28).
