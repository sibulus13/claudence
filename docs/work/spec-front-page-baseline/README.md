---
id: spec-front-page-baseline
type: feature
status: draft
touches: [harness]
layers:
  architecture: modified
  component: modified
  functional: modified
  data: modified
created: "2026-12-22"
owner: edna
lifecycle: true
---

# Spec front page and frozen baseline: every item opens with seven views, and its first approved version is kept unchanged beside the current one

## Overview

```mermaid
flowchart LR
  E[designer] --> I[item]
  I --> B[baseline]
  B -->|copy, hash| I
  I -->|files| C[checker]
  C -->|errors| G[gate]
```

**What changes.** A work item's README becomes a front page: up to seven views (overview, call chains, function
designs, data schema, state machine, user workflow, milestones and status), each one diagram and one table, each
ending with a link to its detail. At the first lock a command copies the item into `baseline/` and records its hash
and date; that copy is never edited. The live files are the current copy: they list every later change, and the
progress of each milestone and AC. The checker and the commit gate enforce both, for items created from the ship day
on; every existing item keeps passing unchanged. This item uses the layout itself.

**I read your words as follows (intent, please confirm or correct):**

1. "The spec" is the multi-file v2 item. v3 single-README items get the baseline and the change table now, the views later.
2. "Freezing of the initial spec" happens once, at the first lock; a reopen keeps it.
3. "Another copy for the current progress" is the live files; there is no third folder.
4. The back-linked assumptions, trade-offs, patterns and sources move to a new `rationale.md`.
5. The Progress table replaces the 2026-12-19 Milestones table: one table.

Owner questions: none (every choice is reversible). The owner's words are under Purpose.

Detail: [architecture.md](architecture.md)

## Call chains

```mermaid
flowchart LR
  H[hash + review] --> T[baseline --item]
  T -->|killed| T
  T --> K[commit: gate + checker]
  K -->|frozen file edited| X[refused]
  K --> L[locked]
```

| Path | Calls in order | Ends in |
|---|---|---|
| normal | `review_record.py hash`, `write`, `baseline`; `git commit`; `spec_gate` runs `spec_check` (CK-55, CK-56) and `required_records` | locked, baseline committed |
| crash and resume | `baseline` killed before the rename; run again: deletes the temp folder, copies, renames | baseline staged; a kill after the rename refuses and names the manual fix |
| failure | builder commits an edit of `baseline/`; `spec_gate.baseline_problem` | refused: frozen at hash8; `spec_check` also reports CK-55 |

Detail: [architecture.md](architecture.md#call-chains)

## Function designs

| Function | Inputs | Output | Writes | Fails how |
|---|---|---|---|---|
| `review_record.take_baseline` | repo root, item folder, today | hash, written paths | `baseline/`, the README `baseline:` line, the git index | refuses: unstaged, baseline exists, cannot hash, git timeout |
| `review_record.baseline_diff` | tree, item folder | unified diff text | nothing | refuses: no baseline line |
| `review_record.content_hash` (changed) | tree, item folder | `sha256:` digest | nothing | HashError, as today; two `baseline:` lines |
| `spec_check.ck50` .. `ck54` | item, report | findings | nothing | warnings at draft, errors from spec-locked |
| `spec_check.ck55` .. `ck57` | item, report | findings | nothing | errors; CK-55 names the changed file |
| `spec_gate.baseline_problem` | staged changes, index tree | reason or none | nothing | refuses the commit |

Detail: [components.md](components.md#interface)

## Data schema

```mermaid
erDiagram
  WORK_ITEM ||--o| BASELINE : "frozen at first lock"
  WORK_ITEM ||--o{ CHANGE_ROW : "after lock"
  WORK_ITEM ||--|{ PROGRESS_ROW : "per M and AC"
```

| Object | Field | Type | Required | Written by |
|---|---|---|---|---|
| README frontmatter | `baseline.hash` | `sha256:` + 64 hex | yes, once taken | `review_record.py baseline` |
| README frontmatter | `baseline.date` | quoted `YYYY-MM-DD` string | yes, once taken | `review_record.py baseline` |
| baseline folder | every hashed file | bytes as staged | yes, once taken | `review_record.py baseline` |
| Changes since baseline row | Date, Kind, Stage, Change, Why, Who asked, Test | text; Kind and Stage enums | yes, one per change | whoever changes the spec |
| Progress row | Step, Done when, Window, Status, Evidence, Audit | text; Status enum | yes, one per M and AC | designer, then builder and owner |
| headings contract | `frontPageFrom` | date string | yes | the builder, at ship |

Detail: [data.md](data.md#schema)

## State machine

```mermaid
stateDiagram-v2
  draft --> locked: baseline taken
  locked --> draft: reopen, kept
  locked --> building: rows per change
  building --> shipped: all passing
```

| State | Entered when | Leaves to |
|---|---|---|
| draft | created; or reopened | locked |
| locked | design pass and baseline in one commit | draft, building |
| building | first source commit | shipped |
| shipped | gate green, audits closed | killed only |

Detail: [architecture.md](architecture.md#lifecycle)

## User workflow

```mermaid
flowchart LR
  O[owner] --> V[views]
  V -->|approved| F[baseline/]
  V -->|changed| C[Changes]
  C --> D[diff]
  V --> A[approve]
```

The owner reads the front page alone. The frozen first version: [baseline/README.md](baseline/README.md) (taken at lock).

Detail: [functional.md](functional.md#frnfr-delta)

## Milestones and status

| Step | Done when | Window | Status | Evidence | Audit |
|---|---|---|---|---|---|
| M1 | tooling and standard text landed; AC-1 to AC-15 green; this item's own README passes CK-50..CK-54 | 2026-12-23, half a day | not started | - | pending |
| M2 | the first real item locks with a baseline and a front page (default: `D:/repo/Lib/weaver/docs/work/node-lifecycle/`, opt-in); the owner opens its front page and its `diff` | by 2026-12-31 | not started | - | pending |
| AC-1 | - | - | not started | - | - |
| AC-2 | - | - | not started | - | - |
| AC-3 | - | - | not started | - | - |
| AC-4 | - | - | not started | - | - |
| AC-5 | - | - | not started | - | - |
| AC-6 | - | - | not started | - | - |
| AC-7 | - | - | not started | - | - |
| AC-8 | - | - | not started | - | - |
| AC-9 | - | - | not started | - | - |
| AC-10 | - | - | not started | - | - |
| AC-11 | - | - | not started | - | - |
| AC-12 | - | - | not started | - | - |
| AC-13 | - | - | not started | - | - |
| AC-14 | - | - | not started | - | - |
| AC-15 | - | - | not started | - | - |

Known blockers: none for M1. M2 waits for a real item to reach its lock. Review date: 2027-01-05. Stop rule: if M1 is
not green by 2026-12-30, ship the baseline half (CK-55..CK-57, AC-1 to AC-6, AC-12 to AC-15) alone and move the views
to their own item.

Detail: [functional.md](functional.md#acceptance-criteria)

## Purpose

Owner words (2026-12-22, session, through the coordinator,
verbatim): "I would expect the spec to also show us the high level function call chains, function call designs, data
schema designs - propose what high level visualizations, lists, and info is required for a comprehensive spec, vs what
should be backlinked as references from it. Lets also note the freezing of the initial spec, as well as provision
another copy for the current progress as well as any scope creep or changes added on after the inital version", then
"yes" to the proposal.

The owner reads a spec as an executive: the call chains, function designs and data schema must be visible on the
first page, with detail one link away. After a lock, nobody can show today what was first approved and what changed
since, without git archaeology (`C:/Users/Michael/.claude/skills/dark-factory/REFERENCE.md:1192`).

## Non-goals

- No backfill of existing items, and no front page for v3 items yet.
- No rendering of the front page in Catwalk (its own item).
- No guard on `created` being moved backwards (To consider).
- No change to the review-record kinds, verdicts or the lifecycle file.

## Capabilities

| CAP | Statement |
|---|---|
| CAP-1 | The user can read an item's front page alone: the views its type needs, each ending in a link to its detail |
| CAP-2 | The service must keep the first approved version of an item in `baseline/`, with its hash and date |
| CAP-3 | The service must refuse a frozen copy that changed, on disk or in a commit |
| CAP-4 | The user can see every change since the baseline, with why and who asked, and each milestone's and AC's progress |
| CAP-5 | The user can print the difference between the baseline and the current item |
| CAP-6 | The service must not change the result of any existing item or review record |

## Non-functional requirements

| NFR | Target | Method | Evidence |
|---|---|---|---|
| NFR-1 | CK-55 adds < 1 s to `spec_check` on a 20-file item | latency-bench: timed in AC-3 | AC-3 |
| NFR-2 | zero partial `baseline/` folders after a kill at any point of `baseline` | fault-injection: kills injected in AC-2 | AC-2 |

## Gate plan

| Risk | Deterministic or qualitative | Check | Blocking or advisory |
|---|---|---|---|
| An existing item or record changes result | deterministic | AC-1, AC-13 | blocking |
| A frozen copy can be edited and committed | deterministic | AC-3, AC-6 | blocking |
| The front page reads well to the owner | qualitative | M2 audit: the owner opens a real front page and its diff | advisory |
| Diagrams exceed 1000 x 700 | deterministic | `python C:/Users/Michael/.claude/scripts/diagram_ratio.py` on each file of this item | advisory |

## Owner decisions and defaults

Approved with the whole spec. No one-way choice is left, so there is no owner question.

| Choice | Default | Why | Reversible by |
|---|---|---|---|
| Which items the new rules bind | `created` on or after `frontPageFrom` (the ship day); any older item opts into CK-55 by taking a baseline | every shipped and building item keeps passing, with no marker and no backfill | changing the date in `contracts/work-item.headings.v2.json` |
| Where the views apply | v2 items by the per-type profile; v3 items get the baseline and the change table only | v3 has no layer files to link to | a later item for v3 views |
| Where the back-linked sections go | `rationale.md` for feature, integration, data-collection | the approved list; other types are short | moving the headings in the contract |
| Build amendments | renamed `Changes since baseline`, one table with Kind and Who asked | one role, one table | the old header stays accepted |
| Milestones | the Progress table replaces it | one role, one table | restoring the old heading |
| Who takes the baseline | `review_record.py baseline`, which also stages it | it owns the hash and the staged-tree rules | a manual copy is refused by CK-55 anyway |
| Where hash and date live | one frontmatter line, stripped from the hash | the lock's design record stays fresh | a body line, with a hash rule for it |
| How baseline/ is proven unchanged | recomputed hash (CK-55) and an add-only gate rule | the hash catches any edit; the gate stops a commit of one | removing either check |
| How the owner sees the difference | the Changes table, and `review_record.py diff` for line detail | the table carries why and who; the diff carries what | a Catwalk view later |
| Records after lock | unchanged: a live change makes the design record stale, which no rule after lock reads; the ship needs a fresh code record of the amended content | ADR 0001 as today | none needed |
| Trailer check after lock | source commits run CK-55 and CK-57 at EXEC, so an unlisted spec change blocks the next source commit | stronger than review alone | dropping CK-57's row rule |

## Open questions

1. Whether Catwalk should render `baseline/` and the Progress table (its own item; Catwalk reads top-level folders only, so `baseline/README.md` is not listed as an item).
2. Whether the consolidate mode (`C:/Users/Michael/.claude/skills/dark-factory/REFERENCE.md:1192`) should read `baseline/` before the `Spec-Baseline:` trailer; proposed, not in this build.

## Changes since baseline

| Date | Kind | Stage | Change | Why (what exposed it) | Who asked | Test |
|---|---|---|---|---|---|---|

No rows: the item is a draft and has no baseline yet.

## To consider

Filled after the one design review.

| # | Note | Where | Proposed |
|---|---|---|---|
| 1 | `created` could be moved backwards to leave the scope | `contracts/work-item.lifecycle.v1.json` | the gate pins `created` once the HEAD copy is past draft, as v3 pins `standard` and `type` |
