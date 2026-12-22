# spec-front-page-baseline: L2 components

```mermaid
flowchart LR
  subgraph Before
    RR0[review_record.py: hash, write, verify] --> SC0[spec_check.py: CK-1..CK-49]
    SG0[spec_gate.py] --> SC0
  end
  subgraph After
    RR1[review_record.py: + baseline, diff] --> SC1[spec_check.py: + CK-50..CK-57]
    SG1[spec_gate.py: + baseline paths add-only] --> SC1
  end
```

Single package: one component, one builder, one sitting. Owned files:

| File | Change |
|---|---|
| `scripts/review_record.py` | hash exclusion, `baseline` and `diff` subcommands |
| `scripts/spec_check.py` | `DiskTree.entries`, `DiskTree.read_many`, `in_scope`, `Item.ref_doc`, CK-50..CK-57 |
| `scripts/spec_v3.py` | `check_amendments` accepts `Changes since baseline` for an in-scope v3 item |
| `scripts/spec_gate.py` | `baseline_problem` beside `removal_problem` |
| `scripts/repoint_paths.py`, `scripts/context_catalog.py` | skip `docs/work/*/baseline/` |
| `contracts/work-item.v2.json`, `contracts/work-item.v3.json`, `contracts/work-item.headings.v2.json` | `baseline` key, `frontPage` profile, `frontPageFrom` |
| `skills/dark-factory/WORK-ITEM-STANDARD.md`, `skills/dark-factory/SPEC-STANDARD-V3.md`, `skills/dark-factory/templates/work-item/README.md` | the text in `standard-delta.md` |
| `tests/test_front_page.py`, `tests/test_baseline.py`, `tests/fixtures/front_page/**` | new tests and fixtures |

## spec-tooling

### Interface

Pseudocode only. Existing signatures are checked against their callers (`scripts/spec_gate.py:299`,
`tests/review_helpers.py:36`, `tests/test_review_records.py:398`).

```
# review_record.py
EXCLUDED_DIRS = ("reviews", "evidence", "cycles", "baseline")           # FR-1
without_status(text) -> str           # removes the one status: line and at most one baseline: line (FR-1)
content_hash(tree, item_dir) -> "sha256:<hex>"                           # signature unchanged
take_baseline(root: Path, item: str, today: str) -> (hash: str, written: list[str])   # FR-2
baseline_diff(tree, item_dir) -> str                                     # FR-3, unified diff text
# CLI
review_record.py baseline --item docs/work/<id> [--root <repo>]   # prints the hash, then each written path
review_record.py diff     --item docs/work/<id> [--root <repo>] [--tree index|disk]   # default disk

# spec_check.py
DiskTree.entries(prefix) -> [(mode, rel)]     # "100644", or "120000" for a symlink (FR-4)
DiskTree.read_many(paths) -> {rel: bytes}
in_scope(item) -> bool                        # created >= frontPageFrom (FR-5)
Item.ref_doc -> (label, Doc | None)           # rationale.md for an in-scope L0 item, else README (FR-6)
slug(heading: str) -> str                     # GitHub anchor: lower, drop all but [a-z0-9 -], spaces to "-"
ck50 .. ck57(item, rep) -> None               # FR-7 .. FR-11

# spec_gate.py
baseline_problem(changes, tree) -> str | None   # FR-12; runs right after removal_problem, on every branch
```

### Functional requirements

| FR | Requirement |
|---|---|
| FR-1 | `content_hash` skips every path whose first segment under the item is exactly `baseline` (a case-variant is a HashError, as for the other excluded folders), and the README normalisation removes at most one line matching `^baseline: ` inside the frontmatter, in addition to the one `status:` line. Two such lines is a HashError. Nothing else changes. |
| FR-2 | `baseline` refuses (exit 1, `review_record: refused: <reason>`, nothing written) when: the item has unstaged or untracked changes (`require_staged`); `baseline/` exists in the index or on disk; the README already has a `baseline:` line; the item cannot be hashed. Otherwise it reads the staged blobs of every hashed file, writes them byte for byte into a temp folder `<git dir>/spec-baseline/<id>.<pid>/` (from `git rev-parse --git-path spec-baseline`, so it is never inside `docs/work/` and never hashed), renames that folder to `<item>/baseline/` (one rename on the same volume, so a crash leaves no partial `baseline/`), inserts the `baseline:` line right after the `status:` line of the live README (LF or CRLF kept as found), runs `git add` on the new folder and the README, and prints the hash. The printed hash equals `content_hash` of the item before and after. A leftover temp folder for this `<id>` from a crash is deleted by the next run and reported on stderr. |
| FR-3 | `diff` refuses when the README has no `baseline:` line. Otherwise it prints `baseline <hash8> <date>, current <hash8>` and then, for each path in the union of the baseline's and the live item's hashed files, sorted, a `difflib.unified_diff` with labels `baseline/<rel>` and `<rel>`, both sides normalised as the hash normalises them (so `status:` and `baseline:` lines never show). No difference prints `no changes since baseline`. Exit 0. |
| FR-4 | `DiskTree` gains `entries(prefix)` (sorted, POSIX paths, mode `120000` for a symlink, else `100644`) and `read_many(paths)`, so `content_hash` runs on the working tree for the CLI checker. |
| FR-5 | `in_scope(item)` is true when `created` (a string) is on or after `frontPageFrom`. CK-50..CK-54, CK-56 and CK-57 run only for in-scope items. For an in-scope `draft`, CK-50..CK-54 report as warnings (exit stays 0); from `spec-locked` they are errors. |
| FR-6 | For an in-scope `feature`, `integration` or `data-collection` item, `References`, `Operating envelope`, `Trade-offs`, `Patterns applied`, `Components chosen` and `Assumptions` are H2s of `rationale.md` and must not appear in README (CK-54). CK-4, CK-5, CK-47, CK-48 and CK-49 read them through `Item.ref_doc`; CK-47's leading order (References then Operating envelope first) applies to `rationale.md`. |
| FR-7 | CK-50: the README's first H2s are the views the type's profile names, in the profile's order, exact titles (`Overview`, `Call chains`, `Function designs`, `Data schema`, `State machine`, `User workflow`, `Milestones and status`). |
| FR-8 | CK-51: each view section holds at most one mermaid fence and at most one table, and its last non-blank line holds exactly one relative markdown link to a file inside the item folder that exists, with an anchor, when given, equal to `slug` of an H2 or H3 of that file. A view the profile marks `n/a allowed` may instead have a body of exactly one line `n/a: <reason of at least 3 words>` and nothing else. The fence's first word is `flowchart` (Overview, User workflow), `flowchart` or `sequenceDiagram` (Call chains), `erDiagram` or `classDiagram` (Data schema), `stateDiagram` or `stateDiagram-v2` (State machine). Overview needs its fence and is at most 300 words by the CK-44 counting method. |
| FR-9 | CK-52 and CK-53: the view tables of data.md "Front-page tables", with their row rules. At `shipped`, CK-53 also requires every Progress row `passing` and every `M` row's Audit `approved` or `accepted:`. |
| FR-10 | CK-55: when the README has a `baseline:` frontmatter key, it matches `BASELINE_LINE`, its date is real and not after today, `baseline/README.md` exists, and `content_hash(tree, <item>/baseline)` equals the recorded hash (error names the first differing file it can find by comparing per-file hashes). CK-56: an in-scope item at `spec-locked`, `building` or `shipped` has the key. |
| FR-11 | CK-57: an in-scope item uses `## Changes since baseline`, never `## Build amendments` (error names the new heading); the table matches its header and row rules; when the live content hash differs from the baseline hash, the table has at least 1 row. v3: `spec_v3.check_amendments` reads `Changes since baseline` for an in-scope v3 item with the same header. |
| FR-12 | `baseline_problem` refuses a commit when any staged change touches a path `docs/work/<id>/baseline/...` that exists in HEAD, as a modification, deletion, type change or rename, except a rename whose only difference is the `<id>` segment with identical blob (a folder rename). It also refuses a commit that adds `baseline/` files while the staged README's recorded hash differs from `content_hash` of the staged live item (a baseline not taken from the content being locked). Message: `<path>: baseline/ is frozen at <hash8>; record the change in Changes since baseline instead`. |
| FR-13 | `repoint_paths.py` and `context_catalog.py` skip any folder `baseline` directly under a `docs/work/<id>/` folder, so a repo move never rewrites a frozen copy and the catalog never lists it. |

### Data

The `baseline` key, the `baseline/` folder, the five front-page tables and the hash change: [data.md](data.md#schema).

### Failure modes

| Failure | Detection | Handling |
|---|---|---|
| `baseline` killed mid-copy | a temp folder under `<git dir>/spec-baseline/` exists, `baseline/` does not | next run deletes the temp folder, starts again; the checker never sees a partial copy (FR-2) |
| `baseline` killed after the rename, before the README line | `baseline/` exists, no `baseline:` line | the run refuses ("baseline/ exists"); the checker reports CK-56 at lock; the fix is `git rm -r --cached` plus delete of the unstaged folder, by hand, named in the refusal message |
| A frozen file edited on disk | CK-55 hash mismatch | error on the next `spec_check` run and at the next gate run that reads the item |
| A frozen file edit committed with `--no-verify` | CK-55 on the next check of the item | error; restore with `git checkout <lock-commit> -- docs/work/<id>/baseline` |
| `git` slow or hung | `GIT_TIMEOUT_S` (10 s) on every call | named failure, exit 1, nothing written |
| Huge item | `MAX_CITED_BYTES` is not used; `content_hash` reads all files in one `cat-file --batch` | bounded by the item size, as today |

### Budget

`baseline` on a 20-file item: under 2 s (one `cat-file --batch`, one rename, one `git add`). CK-55 on the same item:
under 1 s added to `spec_check` (NFR-1). No network, no model call, no cost.
