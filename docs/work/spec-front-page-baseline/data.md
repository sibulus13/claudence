# spec-front-page-baseline: L2 data and contracts

```mermaid
flowchart LR
  subgraph Before
    R0[README] --> H0[hash]
  end
  subgraph After
    R1[README + line] --> H1[hash, line stripped]
    B1[baseline/] --> K1[recorded hash]
  end
```

## Schema

### Object model

```mermaid
erDiagram
  WORK_ITEM ||--o| BASELINE : "frozen at first lock"
  WORK_ITEM ||--o{ CHANGE_ROW : "one per change after lock"
  WORK_ITEM ||--|{ PROGRESS_ROW : "one per milestone and AC"
  BASELINE ||--|{ BASELINE_FILE : "copy of each hashed file"
```

### Frontmatter key `baseline` (README.md, written only by `review_record.py baseline`)

One line at column 0 inside the frontmatter, exactly this shape (regex `BASELINE_LINE`):

```
baseline: {hash: "sha256:<64 lowercase hex>", date: "<YYYY-MM-DD, UTC day the copy was taken>"}
```

| Field | Type | Required | Written by | Rule |
|---|---|---|---|---|
| `baseline.hash` | string `sha256:` + 64 lowercase hex | yes, when the key is present | `review_record.py baseline` | equals `content_hash(tree, <item>/baseline)` (CK-55) |
| `baseline.date` | quoted string `YYYY-MM-DD` | yes, when the key is present | `review_record.py baseline` | a real date, not after today (CK-55) |

Regex: `^baseline: \{hash: "sha256:[0-9a-f]{64}", date: "\d{4}-\d{2}-\d{2}"\}$`. A block-style mapping (`baseline:` then indented
lines) is a CK-55 error: the hash strips exactly one line, so the key must fit on one.

Schema files: `contracts/work-item.v2.json` gains `properties.baseline` (object, `required: [hash, date]`,
`additionalProperties: false`, `x-ck: CK-55`); `contracts/work-item.v3.json` `frontmatter.properties` gains the same
(its `additionalProperties: false` would otherwise refuse the key as CK-1).

### Folder `baseline/` (inside the item folder)

| Path | Content | Written by |
|---|---|---|
| `docs/work/<id>/baseline/<rel>` | the staged blob bytes of every file `content_hash` hashes at the moment of the copy (README.md and the layer files and any other item file; never `reviews/`, `evidence/`, `cycles/`, `trace.jsonl`, `drift.md`) | `review_record.py baseline`, once |

`baseline/README.md` holds no `baseline:` line (the copy is taken before the line is written). Its `status:` line is
whatever was staged; the hash ignores it.

### Content hash (review-records FR-1, changed in two places only)

| Part | Before (`scripts/review_record.py:44`, `:112`) | After |
|---|---|---|
| Excluded first segments | `reviews`, `evidence`, `cycles` | `reviews`, `evidence`, `cycles`, `baseline` |
| README lines removed | exactly one `^status:` line | exactly one `^status:` line, and at most one `^baseline: ` line |
| Everything else | unchanged | unchanged |

No item in the fleet has a `baseline/` folder or a `baseline:` line (searched `D:/repo/*/*/docs/work/*/` and
`C:/Users/Michael/.claude/docs/work/*/` on 2026-12-22: 0 of each), so every existing hash and every review record stays
as it is (AC-1).

### Front-page tables (README.md of an in-scope v2 item)

| Table (section) | Header, exact | Row rules |
|---|---|---|
| Call chains | `\| Path \| Calls in order \| Ends in \|` | rows whose Path is `normal`, `crash and resume`, `failure`, each exactly once; a Calls cell may be `n/a: <reason>` |
| Function designs | `\| Function \| Inputs \| Output \| Writes \| Fails how \|` | at least 1 row; Function is an inline code span; no empty cell |
| Data schema | `\| Object \| Field \| Type \| Required \| Written by \|` | at least 1 row; Required is `yes` or `no`; no empty cell |
| Milestones and status (Progress) | `\| Step \| Done when \| Window \| Status \| Evidence \| Audit \|` | Step is `M<n>` or `AC-<n>`; every AC of the item and every `M<n>` named anywhere in the item exactly once; Status is `not started`, `building` or `passing`; `passing` needs Evidence other than `-`; Audit on an `M` row is `pending`, `approved <YYYY-MM-DD>` or `accepted: <reason>`, `-` on an `AC` row |
| Changes since baseline | `\| Date \| Kind \| Stage \| Change \| Why (what exposed it) \| Who asked \| Test \|` | Kind is `scope added`, `scope cut` or `correction`; Stage is `design`, `implement`, `refactor` or `qa`; every cell filled; Test names a test, or `none: <reason>` for a change with no behaviour |

The Progress table replaces the 2026-12-19 `## Milestones` table (`skills/dark-factory/WORK-ITEM-STANDARD.md:320`) for
in-scope items: Done when and Window carry what the milestone row carried, Audit is unchanged. One table, one role.

### Scope date

`contracts/work-item.headings.v2.json` gains `"frontPageFrom": "<YYYY-MM-DD>"`, set by the builder to the day the build
ships (not earlier than 2026-12-23). `in_scope(item)` is `str(item.fm["created"]) >= frontPageFrom`.

## Contracts

| Contract | Version | Schema file | Provider | Valid fixtures | Invalid fixtures | Digest | Status |
|---|---|---|---|---|---|---|---|
| work-item frontmatter | 2 (additive key) | contracts/work-item.v2.json | spec-tooling | tests/fixtures/front_page/valid/* | tests/fixtures/front_page/invalid/* | | current |
| work-item v3 frontmatter | 1 (additive key) | contracts/work-item.v3.json | spec-tooling | tests/fixtures/front_page/valid/* | tests/fixtures/front_page/invalid/* | | current |
| item content hash | review-records FR-1 (amended) | scripts/review_record.py | spec-tooling | tests/test_review_records.py golden vector | n/a | | current |

The golden vector of `tests/test_review_records.py:364` keeps its digest (it has no baseline); a second golden vector
adds a `baseline/` folder and a `baseline:` line and must hash equal to the first.

## Migration and back-compat

- Existing items: no change, no backfill. The front-page rules (CK-50..CK-54) and CK-56, CK-57 bind only items whose
  `created` is on or after `frontPageFrom`. CK-55 binds any item that carries a `baseline:` line (opt-in for an older item,
  for example `D:/repo/Lib/weaver/docs/work/node-lifecycle/` at its lock).
- `## Build amendments` stays valid on every item outside the scope, with both of its headers. An in-scope item uses
  `## Changes since baseline` instead; the old heading on it is a CK-57 error naming the new one.
- Proof of no regression: AC-13 snapshots `spec_check.py` output and exit code for every item in claudence and under
  `D:/repo` before the build and compares after.
