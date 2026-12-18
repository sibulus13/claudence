---
id: wrapped-links
type: feature
standard: 3
tier: T1
risk: []
status: building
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

Goal: the underlined half of a wrapped link opens the whole target. Non-goals: underlining a half that matches no hyperlink rule (the first half of a file path with no extension, the second half of a web address), where the other half of the same link stays clickable; a link broken over three or more rows; a cut web link that shares its first row with other words. Those open cut, as before.

```mermaid
stateDiagram-v2
  [*] --> Clicked
  Clicked --> Whole: the target exists as clicked
  Clicked --> Joined: a join with the neighbouring row is a real file, or a web link alone on a full-width row is too long for one row
  Clicked --> AsBefore: no join qualifies
  Whole --> [*]
  Joined --> [*]
  AsBefore --> [*]
```

## Behaviour

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | Purpose | rows where a file path continues on the next row; the second half is clicked, or only part of either half is underlined (a prefix of the first row's last word such as `C:/Users/x/.claude`, where `.claude` reads as an extension, or a suffix of the second row's first word such as `README.md`) | the candidate is the previous row's last word plus the next row's first word up to the end of the clicked text. For a path with spaces in it (on one row, or cut at a space by the wrap; the start up to its first loose space is clicked, or the file name at its end) the candidates reach from the clicked text to each later file ending and from each earlier drive letter to the clicked text, with the row break read as a space and as nothing, one group per place the text is seen, and text inside a longer name is skipped | the join is missing or takes more than one word; for a path with spaces, the whole path is not among the candidates or two places share a group | `tests/pathlink.test.lua` |
| AC-2 | Purpose | rows where a web address ends its row; that half is clicked | the candidate is the clicked half plus the next row's first word, with and without trailing punctuation, and carries the broken row | a join is missing or the row is not returned | `tests/pathlink.test.lua` |
| AC-4 | States | a web link ends a full-width row of prose, or is followed by a new paragraph, or its row is short, or it is longer than one row and alone on a full-width row | only the last case is trusted as a join | a complete link gets the next row's first word appended | `tests/pathlink.test.lua` |
| AC-5 | States | a link alone on an indented full-width row whose join with a short unindented next word still fits on one row; and a pane narrower in content than its column count | no join in either case | a join is trusted | `tests/pathlink.test.lua` |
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
| security | L3 | A file join opens only when the file exists; a web join only when wrapping must have cut the link | AC-4 |
| data and compatibility | L2 | A file link that exists as clicked opens exactly as before; a complete web link is not joined (AC-4), except one that alone fills a row to within one column | - |
| operability | L2 | The comments above `wrap_joins` and `wrapped_links` state the rule and its limit | - |

## Assumptions

| Assumption | Observed | If violated |
|---|---|---|
| Claude Code breaks a long word with a real line break and indents the continuation | owner report 2026-12-07; replies in this terminal | flag: if it soft-wraps, WezTerm already joins the rows and this code never fires |
| A web address cut by wrapping sits alone on a row as wide as the widest row in the pane, and Claude Code moves a word that fits onto the next row whole | four live panes read with `wezterm cli get-text` 2026-12-07: the widest row is the full-width rule line; a 65-character path in a 69-column pane was moved whole | flag: the wrap width is taken from the pane's column count, not from the rows, so a pane whose rows never reach it (a shell printing one link) joins nothing; a cut link then opens cut as before |
| `get_lines_as_text` trims each row, which removes blank rows, so the next row can belong to a new paragraph | WezTerm source, lua-api-crates/mux/src/pane.rs lines 222-236 at 8a8cf6a7 | keep: AC-4 rejects the join for a link that fits on one row |
| `pane:get_lines_as_text(2000)` covers the row that was clicked, scrollback included | WezTerm source, same lines | keep: a click further up in scrollback opens as before |
| Taste rows applied: show the real target, least new code (`$FLEET_DOCS/TASTE.md`) | read 2026-12-07 | keep: the rows are standing preferences |
| Pilot: the owner clicks a wrapped file link in a live pane and confirms it opens whole | owner, 2026-12-07: "mark the link click piece as working, closed" | keep: confirmed for a file link; a wrapped web link was not piloted and rests on AC-4 and AC-5 only |

## Build amendments

| Stage | Change or discovery | Why (what exposed it) | Test |
|---|---|---|---|
| qa | AC-1 widened after the lock: the clicked text is looked for inside the row's last or first word | owner report 2026-12-07: only `C:/Users/x/.claude` and `README.md` were underlined on a wrapped path, and the first click opened the folder | tests/pathlink.test.lua (wrap_joins forward from a prefix, backward from a suffix) |
| qa | a join opens only when every real-file candidate names the same file, and a relative click tries the pane's folder and its parents first | code review 2026-12-07: a click does not say which row it came from, so a bare `README.md` click opened an older wrapped path's README | tests/pathlink.test.lua (sole, shared start yields both wrapped paths) |
| qa | Claude Code's full-screen view gives WezTerm no scrollback, so only the rows on screen are scanned | `wezterm cli get-text` on the live pane 2026-12-07 | none: observation |
| qa | precedence for a relative click: the wrapped-path join when the clicked name is on screen exactly once; else a file at the pane's folder, a parent or `~/.claude`; else the join; else the fuzzy search | code review of 56d9064 (verdict block): the direct lookup also checks `~/.claude`, whose README.md always exists, so the piloted click opened the wrong README. Replayed through the real handler with the reviewer's harness: the four pilot clicks open the wrapped path, the bare README.md printed elsewhere opens the local one | tests/pathlink.test.lua (occurrences) |
| qa | AC-1 widened again: a path with spaces. The first path rule no longer needs a file ending and lets a folder name hold single spaces when a later slash on the row closes it; `span_candidates` rebuilds the rest and `spaced_file` opens the longest candidate that is a real file, when every place the text is seen names one file. Media endings joined the bare-name rule so the second row is clickable. A match that names no file opens its first word | owner report 2026-12-17: three clip paths under `E:/Content/Bike/` with spaces opened nothing. Claude Code wrapped each at a space and `wrap_joins` glues one word to one word. Replayed on the rows read from the live pane against the real files: all six halves resolve; `E:/Content/Bike/26`, shared by two paths, resolves to nothing. A wrapped spaced path was not yet clicked by the owner | tests/pathlink.test.lua (span_candidates, 7 checks) |
| qa | AC-1: a file URL is decoded before it is opened (`%20` becomes a space), so a markdown link to a path with spaces, which Claude Code prints as a real hyperlink that survives any wrap, opens the file | owner report 2026-12-18: a spaced path cut over three rows still did not open, because the candidates read every row break of one path the same way; not yet clicked by the owner | tests/pathlink.test.lua (file_url_path) |
| qa | AC-1: a percent-encoded file URL printed as plain text has no spaces, so its rows glue back exactly; the candidates are also tried percent-decoded, and a drive path right after `file:///` is not skipped as text inside a longer name | owner report 2026-12-18: Claude Code prints a markdown link as text plus the address in brackets, not as a real hyperlink, so both test links opened cut; replayed on the live pane rows against the real file, not yet clicked by the owner | tests/pathlink.test.lua (span_candidates inside a file URL) |
| qa | open: the handler is never told which row was clicked, so two on-screen uses of one name stay a guess. The reviewer rated this an approach question (emit OSC 8 links, or stop joining bare file names); not decided, the item stays `building` | same review | none: open decision |
