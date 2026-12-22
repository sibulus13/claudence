# spec-front-page-baseline: the standard text, before and proposed

```mermaid
flowchart LR
  S[WORK-ITEM-STANDARD.md] -->|7 edits| P[proposed text]
  V[SPEC-STANDARD-V3.md] -->|2 edits| P
  T[template README] -->|1 edit| P
```

The builder applies these edits after the design review. Each "Before" quotes the current text by line; each
"Proposed" is the replacement or the addition, exact.

## Edit 1: folder layout (WORK-ITEM-STANDARD.md:44)

Before: the folder diagram lists `README.md`, `architecture.md`, `components.md`, `data.md`, `functional.md`, `evidence/`.

Proposed: add two nodes, `I --> RA[rationale.md: references, envelope, trade-offs, patterns, components chosen, assumptions (front-page items)]`
and `I --> BL[baseline/: frozen copy taken at the first lock]`, and this paragraph after the diagram:

> **Front-page items** are items whose `created` is on or after `frontPageFrom` (`contracts/work-item.headings.v2.json`).
> Their README is a front page of views (below); `rationale.md` holds the sections the front page links to; `baseline/`
> holds the content as first locked. Items created earlier keep the layout above and are never migrated.

## Edit 2: new section "Front page" (after "Required headings per type", WORK-ITEM-STANDARD.md:90)

Proposed, whole section:

> ## Front page (front-page items)
>
> The README opens with views, in this order, each an H2 with at most one Mermaid diagram and at most one table, and
> each ending with one link to its detail. A view marked n/a-allowed may instead be one line `n/a: <reason>` (3+ words).
>
> | # | View (H2, exact) | Diagram | Table | Links to |
> |---|---|---|---|---|
> | 1 | `Overview` | `flowchart` of the system, readable alone; at most 300 words | optional | architecture.md (or the first layer file) |
> | 2 | `Call chains` | `flowchart` or `sequenceDiagram` | `\| Path \| Calls in order \| Ends in \|`, rows `normal`, `crash and resume`, `failure` | architecture.md#call-chains |
> | 3 | `Function designs` | optional | `\| Function \| Inputs \| Output \| Writes \| Fails how \|` | components.md#interface |
> | 4 | `Data schema` | `erDiagram` or `classDiagram` | `\| Object \| Field \| Type \| Required \| Written by \|`, one row per field of each new or changed object | data.md#schema |
> | 5 | `State machine` | `stateDiagram-v2` | optional `\| State \| Entered when \| Leaves to \|` | architecture.md#lifecycle |
> | 6 | `User workflow` | `flowchart` | optional | functional.md |
> | 7 | `Milestones and status` | optional | the Progress table (below) | functional.md#acceptance-criteria |
>
> Per type (`n/a` = the view may be one `n/a:` line):
>
> | type | views, in order |
> |---|---|
> | feature, integration | 1, 2 n/a, 3 n/a, 4 n/a, 5 n/a, 6 n/a, 7 |
> | refactor | 1, 2 n/a, 3 n/a, 4 n/a, 7 |
> | data-collection | 1, 4, 7 |
> | bugfix | 1, 7 |
> | research, experiment | 1 |
> | any v3 item | none yet (a later stage); the baseline and Changes since baseline apply |
>
> Back-linked, never on the front page: full signatures and failure modes (components.md), table definitions and
> migration steps (data.md), acceptance criteria with tests and the outcome inventory (functional.md), References,
> Operating envelope, Trade-offs, Patterns applied, Components chosen and Assumptions (rationale.md, for feature,
> integration and data-collection), review records (reviews/), research sources (rationale.md References).
> Purpose, Non-goals, Capabilities, Non-functional requirements, Gate plan, Owner questions, Open questions and
> Changes since baseline follow the views in README.
>
> **Progress table** (view 7), header exactly `| Step | Done when | Window | Status | Evidence | Audit |`: one row per
> `M<n>` and per `AC-n`; Status `not started`, `building` or `passing`; `passing` needs Evidence; Audit on an M row is
> `pending`, `approved <date>` or `accepted: <reason>` (the owner audit of 2026-12-19), `-` on an AC row. It replaces
> `## Milestones` for front-page items. At `shipped` every row is `passing` and every audit closed.

## Edit 3: required headings (WORK-ITEM-STANDARD.md:68)

Proposed, appended to the paragraph: "For a front-page item, the README's leading headings are the views of its
profile (Front page), and `References` and `Operating envelope` lead `rationale.md` instead (CK-47, CK-54)."

## Edit 4: Build amendments becomes Changes since baseline (WORK-ITEM-STANDARD.md:165-181)

Before (`:170`): header `| Stage | Change or discovery | Why (what exposed it) | Test |`.

Proposed: rename the section to `## Changes since baseline (was Build amendments)` and replace the header paragraph with:

> README section on every front-page item, written by whoever changes the spec after its lock (designer, implementer
> or parent), one row per change. Header exactly:
> `| Date | Kind | Stage | Change | Why (what exposed it) | Who asked | Test |`.
> Kind is `scope added`, `scope cut` or `correction`; Stage is `design`, `implement`, `refactor` or `qa`; Who asked
> names a person or role. When the item differs from `baseline/`, the table has at least one row (CK-57). Items created
> before `frontPageFrom` keep `## Build amendments` with either of its old headers.

and change `:179` to: "Every change to the spec after its lock has a row: the code review runs
`review_record.py diff --item docs/work/<id>` and an unlisted change is a breaking finding."

## Edit 5: Milestones (WORK-ITEM-STANDARD.md:320)

Proposed, appended: "A front-page item carries this as the Progress table of `## Milestones and status` (Front page),
checked by CK-53."

## Edit 6: new section "Baseline" (after Build amendments)

> ## Baseline (front-page items; any item may opt in)
>
> At the first lock, after the design review, run `python ~/.claude/scripts/review_record.py baseline --item docs/work/<id>`.
> It copies every hashed file of the staged item into `baseline/`, writes
> `baseline: {hash: "sha256:<hex>", date: "<day>"}` into the README frontmatter and stages both. The hash is the review
> records' content hash, which ignores `baseline/` and that line, so the lock's design record stays fresh. `baseline/`
> is never edited: the checker recomputes its hash (CK-55) and the commit gate refuses any change to a committed
> baseline file except a folder rename. A reopen and relock keeps the first baseline. `review_record.py diff --item
> docs/work/<id>` prints the item against its baseline.

## Edit 7: checker rules (WORK-ITEM-STANDARD.md:374 tiers, :410 table)

Proposed tier text: "Front-page rules CK-50..CK-54, CK-56, CK-57 bind front-page items only: warnings at `draft`
(CK-50..CK-54), errors from `spec-locked`. CK-55 binds any item with a `baseline:` line, at every status."

| Rule | Check | Tier |
|---|---|---|
| CK-50 | README H2s open with the type's views, in order, exact titles | STATIC (draft: warn) |
| CK-51 | each view: at most 1 fence of its kind, at most 1 table, ends with one link to an existing item file and anchor, or one `n/a:` line where allowed; Overview at most 300 words | STATIC (draft: warn) |
| CK-52 | Call chains, Function designs, Data schema tables: exact headers and row rules | STATIC (draft: warn) |
| CK-53 | Progress table: exact header, every M and AC once, Status enum, `passing` has Evidence; at shipped all passing and audits closed | STATIC (draft: warn) |
| CK-54 | feature, integration, data-collection: References, Operating envelope, Trade-offs, Patterns applied, Components chosen, Assumptions are in rationale.md, not README | STATIC (draft: warn) |
| CK-55 | `baseline:` line matches its regex, date real and not after today, `baseline/README.md` exists, recomputed hash equals the recorded one | ALWAYS, when the line exists |
| CK-56 | a front-page item past draft has a `baseline:` line | STATIC |
| CK-57 | front-page items use `Changes since baseline` (never `Build amendments`), exact header and enums; at least one row when the live hash differs from the baseline | STATIC |

## Edit 8: SPEC-STANDARD-V3.md Scope (line 16)

Proposed, new bullet: "**Baseline**: a v3 item created on or after `frontPageFrom` takes a baseline at lock and lists
every later change under `## Changes since baseline` (WORK-ITEM-STANDARD.md, Baseline and Changes since baseline),
which replaces its `## Build amendments`. The front-page views do not apply to v3 yet."

## Edit 9: SPEC-STANDARD-V3.md sections table, Build amendments row

Proposed: the row reads `Build amendments`, or `Changes since baseline` for an item created on or after `frontPageFrom`,
with the header of Edit 4.

## Edit 10: templates/work-item/README.md

Proposed: the template opens with the seven view headings in order, each with a placeholder diagram or `n/a:` line
and its link, followed by Purpose, Non-goals, Capabilities, Non-functional requirements, Gate plan, Owner questions,
Open questions, Changes since baseline; a new `templates/work-item/rationale.md` holds References, Operating
envelope, Trade-offs, Patterns applied, Components chosen, Assumptions.
