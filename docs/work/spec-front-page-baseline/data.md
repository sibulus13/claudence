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
  BASELINE ||--|{ BASELINE_FILE : "copy of each hashed file"
```

### Frontmatter key `baseline` (README.md, written only by `review_record.py baseline`)

One line at column 0 inside the frontmatter, exactly:

```
baseline: {hash: "sha256:<64 lowercase hex>", date: "<YYYY-MM-DD, UTC day the copy was taken>"}
```

| Field | Type | Required | Written by | Rule |
|---|---|---|---|---|
| `baseline.hash` | string `sha256:` + 64 lowercase hex | yes, when the key is present | `review_record.py baseline` | equals `content_hash(tree, <item>/baseline)` (CK-50) |
| `baseline.date` | quoted string `YYYY-MM-DD` | yes, when the key is present | `review_record.py baseline` | a real date, not after today (CK-50) |

A block-style mapping is a CK-50 error: the hash strips exactly one line, so the key must fit on one.

### Folder `baseline/`

| Path | Content | Written by |
|---|---|---|
| `docs/work/<id>/baseline/<rel>` | the staged bytes of every file `content_hash` hashes at the moment of the copy; never `reviews/`, `evidence/`, `cycles/`, `trace.jsonl`, `drift.md` | `review_record.py baseline`, once |

`baseline/README.md` holds no `baseline:` line. Its `status:` line is whatever was staged; the hash ignores it.

### Content hash (review-records FR-1, two changes)

| Part | Before (`scripts/review_record.py:44`, `:112`) | After |
|---|---|---|
| Excluded first segments | `reviews`, `evidence`, `cycles` | the same plus `baseline` |
| README lines removed | exactly one `^status:` line | the same plus at most one `^baseline: ` line |

The design review of `3eae7b8` checked the fleet: no item has a `baseline:` line or a `baseline*` folder, so every
existing hash and record stays as it is (AC-1). Today a `baseline/README.md` raises the nested-README HashError, so
the exclusion is required.

### Scope constant

`BASELINE_FROM` in `scripts/spec_check.py` (not in `contracts/work-item.headings.v2.json`, which
`scripts/gen_heading_config.py` regenerates), set to the ship day, not earlier than 2026-12-23.

### Tables the standard text defines (no checker rule in this item)

| Table | Header, exact | Where |
|---|---|---|
| Progress | `\| Step \| Done when \| Window \| Status \| Evidence \| Audit \|`; Status `not started`, `building`, `passing` | README, `### Milestones and status` under Overview, with the owner questions below it |
| Changes since baseline | `\| Date \| Kind \| Stage \| Change \| Why (what exposed it) \| Who asked \| Test \|`; Kind `scope added`, `scope cut`, `correction` | README, an item with a baseline; Progress updates are not rows |

## Contracts

| Contract | Version | Schema file | Provider | Valid fixtures | Invalid fixtures | Digest | Status |
|---|---|---|---|---|---|---|---|
| work-item frontmatter | 2 (additive key) | contracts/work-item.v2.json | spec-tooling | tests/fixtures/baseline/valid/* | tests/fixtures/baseline/invalid/* | | current |
| work-item v3 frontmatter | 1 (additive key) | contracts/work-item.v3.json | spec-tooling | tests/fixtures/baseline/valid/* | tests/fixtures/baseline/invalid/* | | current |
| item content hash | review-records FR-1 (amended) | scripts/review_record.py | spec-tooling | tests/test_review_records.py golden vector | n/a | | current |

The golden vector at `tests/test_review_records.py:364` keeps its digest; a second vector adds a `baseline/` folder and
a `baseline:` line and must hash equal to it.

## Migration and back-compat

- No backfill. CK-50 (b) binds only items created on or after `BASELINE_FROM`; CK-50 (a) binds an older item only if
  it opts in by taking a baseline (weaver node-lifecycle at M2).
- `## Build amendments` stays valid everywhere. An item with a baseline uses `## Changes since baseline`; the rename
  of every reader and writer is deferred (README To consider 3).
- No regression: a one-off script run (M1 evidence) records, with output in a temp folder, the exit code and findings
  of `spec_check.py` for every item in claudence and under `D:/repo` before and after the build. Only the counts are
  recorded in `evidence/` (items checked, results changed). No fleet data is committed.
