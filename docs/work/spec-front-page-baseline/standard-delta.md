# spec-front-page-baseline: the standard text, before and proposed

```mermaid
flowchart LR
  S[WORK-ITEM-STANDARD.md] -->|6 edits| P[proposed text]
  V[SPEC-STANDARD-V3.md] -->|1 edit| P
  T[template README] -->|1 edit| P
```

The builder applies these after the verify pass. Each "Before" names the current text by line; each "Proposed" is
the replacement or addition, exact. No skill or persona file is edited here (README To consider 3).

## Edit 1: folder layout (WORK-ITEM-STANDARD.md:44)

Before: the folder diagram lists `README.md`, `architecture.md`, `components.md`, `data.md`, `functional.md`, `evidence/`.

Proposed: add the node `I --> BL[baseline/: frozen copy taken at the first lock]`.

## Edit 2: new section "Front page" (after "Required headings per type", WORK-ITEM-STANDARD.md:90)

> ## Front page (guidance; not checked yet)
>
> A new item's README opens with `## Overview`: a system diagram and a short summary readable alone, then the views
> below as H3s, in this order. Each view holds at most one Mermaid diagram (Call chains: one per path) and at most one
> table, and ends with one line `Detail: [file](file#anchor)` to its layer file. A view that cannot occur is one line
> `n/a: <reason>`. The required H2s of the type (References, Operating envelope, Purpose and the rest) follow, as today.
>
> | View (H3, exact) | Diagram | Table | Detail in |
> |---|---|---|---|
> | `Call chains` | `flowchart` or one `sequenceDiagram` per path | `\| Path \| Calls in order \| Ends in \|`, rows `normal`, `crash and resume`, `failure` | architecture.md#call-chains |
> | `Function designs` | optional | `\| Function \| Inputs \| Output \| Writes \| Fails how \|`, one row per public function | components.md#interface |
> | `Data schema` | `erDiagram` or `classDiagram` | `\| Object \| Field \| Type \| Required \| Written by \|`, one row per field of each new or changed object | data.md#schema |
> | `State machine` | `stateDiagram-v2` | optional `\| State \| Entered when \| Leaves to \|` | architecture.md#lifecycle |
> | `User workflow` | `flowchart` | optional | functional.md |
> | `Milestones and status` | optional | the Progress table, then the owner questions (a table or a numbered list, or "none") | functional.md#acceptance-criteria |
>
> Per type: feature and integration, all six; refactor, Call chains, Function designs, Data schema, Milestones and
> status; data-collection, Data schema and Milestones and status; bugfix, Milestones and status; research and
> experiment, none. A v3 item may use the same H3s inside its one README. A view title may carry an optional `<n>. `
> number prefix.
>
> Back-linked, never on the front page: full signatures and failure modes (components.md), table definitions and
> migration steps (data.md), acceptance criteria with tests and the outcome inventory (functional.md), trade-offs,
> patterns and research sources (their README sections below the views), review records (reviews/).
>
> **Progress table**, header exactly `| Step | Done when | Window | Status | Evidence | Audit |`: one row per `M<n>` and
> per `AC-n`; Status `not started`, `building` or `passing`; `passing` needs Evidence; Audit on an M row is `pending`,
> `approved <date>` or `accepted: <reason>` (the milestone audit below), `-` on an AC row. It carries the Milestones
> table of Work breakdown for an item that has these views. Updating it is status, never a change since baseline.

## Edit 3: Build amendments (WORK-ITEM-STANDARD.md:165-181)

Proposed, appended after `:181`:

> **An item with a baseline** lists every change to the spec after its lock under `## Changes since baseline`
> instead, header exactly `| Date | Kind | Stage | Change | Why (what exposed it) | Who asked | Test |`, Kind
> `scope added`, `scope cut` or `correction`, the other rules as above. Progress updates are not rows. Until the
> writers (the `spec-deltas` skill, the implementer and reviewer personas) are updated, a row they add under
> `Build amendments` in such an item is moved by the parent at ship. Items without a baseline keep `Build amendments`.

And change `:179` to: "Every change to the spec after its lock has a row: the code review diffs the item against
`baseline/` when it exists (`git diff --no-index`, the Milestones and status view excluded), else against its content
at the lock commit, and an unlisted change is a breaking finding."

## Edit 4: Milestones (WORK-ITEM-STANDARD.md:320)

Proposed, appended: "An item with the front-page views carries this as the Progress table of `### Milestones and
status` (Front page); the design reviewer checks it by hand."

## Edit 5: new section "Baseline" (after Build amendments)

> ## Baseline
>
> In the lock commit, after the last fix round, run `python ~/.claude/scripts/review_record.py baseline --item docs/work/<id>`.
> The gate refuses a first baseline whose hash differs from the content being locked; a baseline taken too early is
> deleted (with its `baseline:` line) and retaken before the commit. A committed baseline is never retaken.
> It copies every hashed file of the staged item into `baseline/`, writes
> `baseline: {hash: "sha256:<hex>", date: "<day>"}` into the README frontmatter and stages both; a rerun after a crash
> finishes or restarts the copy. The hash is the review records' content hash, which ignores `baseline/` and that
> line, so the lock's design record stays fresh. `baseline/` and the line are never edited: CK-50 recomputes the hash
> and the commit gate refuses any change to a committed baseline file or line, except a rename of the whole item
> folder. A reopen and relock keeps the first baseline. Required for items created on or after `BASELINE_FROM`
> (`scripts/spec_check.py`); any older item may opt in.

## Edit 6: checker rules (WORK-ITEM-STANDARD.md:374 tiers, :410 table)

Proposed tier text: "CK-50 runs at every status; part (b) binds from `spec-locked`."

| Rule | Check | Tier |
|---|---|---|
| CK-50 | (a) a `baseline:` line matches its regex, its date is real and not after today, `baseline/README.md` exists and the recomputed hash equals the recorded one; (b) an item created on or after `BASELINE_FROM`, past draft, has the line. v2 and v3 | ALWAYS (b: STATIC) |

## Edit 7: SPEC-STANDARD-V3.md Scope (line 16)

Proposed, new bullet: "**Baseline**: a v3 item takes a baseline at lock and is checked by CK-50, exactly as a v2 item
(WORK-ITEM-STANDARD.md, Baseline). The `baseline` key is allowed in the v3 frontmatter."

## Edit 8: templates/work-item/README.md

Proposed: after the Overview diagram and summary, the six view H3s in order, each with a placeholder diagram or
`n/a:` line and its `Detail:` link; the existing H2s follow unchanged. The template has no `Changes since baseline`
section; the Baseline section of the standard says when to add it.
