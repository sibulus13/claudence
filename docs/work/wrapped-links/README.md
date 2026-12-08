---
id: wrapped-links
type: feature
standard: 3
tier: T1
risk: []
status: draft
touches: [harness]
layers: {architecture: none, component: none, functional: none, data: none}
created: "2026-12-07"
owner: harness
---
# A link broken over two terminal rows opens as the whole link

```mermaid
flowchart TD
  C[Click on half a link] -->|matched text| O[open-uri in terminal.lua]
  O -->|pane rows + clicked half| J[wrap_joins in pathlink.lua]
  J -->|whole-link candidates| O
  O -->|file that exists| V[open-in-vscode.ps1]
  O -->|web link cut at the wrap width| B[browser]
```

## Purpose

Owner, 2026-12-07: a link that wraps in the terminal is no longer clickable, or opens a cut-off target. Claude Code breaks a long path or web address with a real line break, so each WezTerm hyperlink rule sees only half of it.

Before: clicking either half opens nothing or the wrong target. After: clicking the half that WezTerm underlines opens the whole link.

Reuse: the existing `open-uri` handler and `pathlink.lua`; no new hyperlink rule and no second handler.

## Goals and non-goals

Goal: the underlined half of a wrapped link opens the whole target. Non-goal: underlining a half that matches no hyperlink rule (the first half of a file path with no extension, the second half of a web address); the other half of the same link stays clickable.

```mermaid
stateDiagram-v2
  [*] --> Clicked
  Clicked --> Whole: the target exists as clicked
  Clicked --> Joined: a join with the neighbouring row is a real file, or a web link reached the wrap width
  Clicked --> AsBefore: no join qualifies
  Whole --> [*]
  Joined --> [*]
  AsBefore --> [*]
```

## Behaviour

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | Purpose | rows where a file path continues on the next row; the second half is clicked | the candidate is the previous row's last word plus the clicked half | the join is missing or takes more than one word | `tests/pathlink.test.lua` |
| AC-2 | Purpose | rows where a web address ends its row; that half is clicked | the candidate is the clicked half plus the next row's first word, with and without trailing punctuation, and carries the broken row | a join is missing or the row is not returned | `tests/pathlink.test.lua` |
| AC-3 | States | the clicked text sits mid-row, is absent, or the rows are nil | no candidate | a candidate is offered | `tests/pathlink.test.lua` |

## Outcomes

| Dimension | Level | Row or n/a reason | AC |
|---|---|---|---|
| success | L3 | The clicked half yields the whole link | AC-1 |
| invalid input | L3 | No match or nil rows yields nothing and the old behaviour runs | AC-3 |
| dependency fails | L2 | Reading the pane's rows is wrapped in pcall; a failure falls back to the old behaviour | - |
| timeout | L1 | One in-memory scan of at most 2000 rows, no call | - |
| crash mid-step | L1 | Nothing is written | - |
| concurrent actor | L1 | Each click reads its own pane | - |
| duplicate or replay | L1 | Each click is computed fresh | - |
| arrival channel | L1 | The WezTerm open-uri event is the only caller | - |
| performance or cost | L2 | A file join is tested with one io.open per candidate | - |
| security | L2 | A file join opens only when the file exists; a web join only when the row reached the widest row | - |
| data and compatibility | L2 | A link that is whole as clicked opens exactly as before | - |
| operability | L2 | The comments above `wrap_joins` and `wrapped_links` state the rule and its limit | - |

## Assumptions

| Assumption | Observed | If violated |
|---|---|---|
| Claude Code breaks a long word with a real line break and indents the continuation | owner report 2026-12-07; replies in this terminal | flag: if it soft-wraps, WezTerm already joins the rows and this code never fires |
| A web address cut by wrapping ends on a row as wide as the widest row in the pane | not measured on a live click | flag: the join is skipped and the cut link opens as before; compare against the pane's wrap width instead |
| `pane:get_lines_as_text(2000)` covers the row that was clicked | WezTerm docs | keep: a click further up in scrollback opens as before |
