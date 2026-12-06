---
id: statusline-short-row
type: feature
standard: 3
tier: T1
risk: []
status: spec-locked
touches: [harness]
layers: {architecture: none, component: none, functional: none, data: none}
created: "2026-12-06"
owner: harness
---
# The status line is one short row, coloured only where attention is needed

```mermaid
flowchart TD
  S[Claude Code stdin: model, effort, duration, context] -->|JSON each refresh| P[statusline.ps1]
  C[telemetry/cumulative.json] -->|retro due| P
  H[helm-status.json in the working folder] -->|blockers| P
  P -->|one dim row, alerts coloured| B[status bar of each session]
```

## Purpose

Owner, 2026-12-06: with two or more sessions side by side the status line is truncated. Keep the session's name, the model and effort, the time since it started, and how far the context is toward the auto-compact limit. Colours stay neutral except for a value that needs attention.

Before: `FB5.2 H  12 Prompts  2 Overrides/16%  3 Add/Alt/25%  |  ctx 62%  $4.52  3h 54m  /` plus a task row, blocker rows and a next row. After: `prio · FB5.2 H · 2h14m · ctx 62%` plus blocker rows only.

Reuse: the same `statusline.ps1`; no second script. The plan-usage time series it writes for Foreman and Cortex is kept unchanged.

## Goals and non-goals

Goal: a row short enough to read whole in a half-width pane. Non-goal: changing the telemetry the hooks record (prompt and friction counts still go to the state files; `/retrospect` reads them there).

```mermaid
stateDiagram-v2
  [*] --> Dim: context under 70% of the limit
  Dim --> Yellow: 70% or more
  Yellow --> Red: 90% or more
  Red --> [*]: compaction
```

## Behaviour

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | Purpose | stdin with a session name, Fable 5.2, effort high, 134 minutes, 45% of the window used | the row reads `prio · FB5.2 H · 2h14m · ctx 45%` | a part is missing, reordered or another part is added | `tests/test_statusline.py` |
| AC-2 | States | context under 70% of the limit | the row carries no yellow or red before or on the context value | a healthy value is coloured | `tests/test_statusline.py` |
| AC-3 | States | 72% and 94% used | the context value is yellow at 72% and red at 94% | either is dim | `tests/test_statusline.py` |
| AC-4 | Purpose | stdin that is not JSON | exit 0, nothing on stderr, no context value | an error reaches the bar | `tests/test_statusline.py` |

## Outcomes

| Dimension | Level | Row or n/a reason | AC |
|---|---|---|---|
| success | L3 | The row shows the four parts in one line | AC-1 |
| invalid input | L3 | Unreadable stdin prints an empty row, not an error | AC-4 |
| dependency fails | L2 | A missing or half-written telemetry or helm file is skipped for that refresh | - |
| timeout | L1 | It reads three small local files and makes no call | - |
| crash mid-step | L1 | The only write is one appended telemetry line | - |
| concurrent actor | L2 | Sessions share only the append-only plan-usage file, as before | - |
| duplicate or replay | L1 | Each refresh is computed fresh | - |
| arrival channel | L1 | Claude Code is the only caller | - |
| performance or cost | L2 | One PowerShell start per refresh, as before, with fewer file reads | - |
| security | L1 | No secrets read or written | - |
| data and compatibility | L3 | Colour appears only at the thresholds | AC-3 |
| operability | L2 | The header comment of the script documents the layout and colours | - |

## Assumptions

| Assumption | Observed | If violated |
|---|---|---|
| `context_window.used_percentage` is measured against the session's auto-compact window, not the model's full window | live stdin 2026-12-06: 156,831 tokens, `context_window_size` 1,000,000, `used_percentage` 39 (a 400k limit) | flag: the value under-reads; compute it from `total_input_tokens` over the configured window instead |
| stdin carries `session_name` and `cost.total_duration_ms` | live stdin 2026-12-06, Claude Code 2.1.337 | keep: the name is left out; uptime falls back to the session's telemetry state file |
