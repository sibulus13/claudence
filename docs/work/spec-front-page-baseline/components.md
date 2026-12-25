# spec-front-page-baseline: L2 components

```mermaid
flowchart LR
  subgraph Before
    RR0[review_record: hash, write, verify] --> SC0[spec_check: CK-1..CK-49]
    SG0[spec_gate] --> SC0
  end
  subgraph After
    RR1[review_record: + baseline] --> SC1[spec_check: + CK-50]
    SG1[spec_gate: + baseline_problem] --> SC1
  end
```

Single package: one component, one builder, one sitting of 6 to 8 hours. Owned files:

| File | Change |
|---|---|
| `scripts/review_record.py` | hash exclusion and line strip; `baseline` subcommand |
| `scripts/spec_check.py` | `DiskTree.entries`, `DiskTree.read_many`, `BASELINE_FROM`, CK-50 |
| `scripts/spec_gate.py` | `baseline_problem` beside `removal_problem` |
| `scripts/repoint_paths.py` | skip `docs/work/*/baseline/` |
| `contracts/work-item.v2.json`, `contracts/work-item.v3.json` | the `baseline` key |
| `skills/dark-factory/WORK-ITEM-STANDARD.md`, `skills/dark-factory/SPEC-STANDARD-V3.md`, `skills/dark-factory/templates/work-item/README.md` | the text in `standard-delta.md` |
| `tests/test_baseline.py`, `tests/fixtures/baseline/**` | new tests and fixtures |

## spec-tooling

### Interface

Pseudocode only. Existing signatures checked against their callers (`scripts/spec_gate.py:299`,
`tests/review_helpers.py:36`, `tests/test_review_records.py:398`).

```
# review_record.py
EXCLUDED_DIRS = ("reviews", "evidence", "cycles", "baseline")           # FR-1
without_status(text) -> str           # removes the one status: line and at most one baseline: line (FR-1)
content_hash(tree, item_dir) -> "sha256:<hex>"                           # signature unchanged
take_baseline(root: Path, item: str, today: str) -> (hash: str, written: list[str], note: str | None)   # FR-2
# CLI
review_record.py baseline --item docs/work/<id> [--root <repo>]   # prints the hash, the written paths, any recovery note

# spec_check.py
BASELINE_FROM = "<ship day, YYYY-MM-DD>"      # FR-4
DiskTree.entries(prefix) -> [(mode, rel)]     # "100644", or "120000" for a symlink (FR-3)
DiskTree.read_many(paths) -> {rel: bytes}
ck50(item, rep) -> None                       # FR-4; runs before the v3 branch

# spec_gate.py
baseline_problem(changes, head_tree, index_tree) -> str | None   # FR-5; right after removal_problem, every branch
```

### Functional requirements

| FR | Requirement |
|---|---|
| FR-1 | `content_hash` skips every path whose first segment under the item is exactly `baseline` (a letter-case variant is a HashError, as for the other excluded folders), and the README normalisation removes at most one frontmatter line matching `^baseline: `, besides the one `status:` line. Two `baseline:` lines is a HashError. Nothing else changes. |
| FR-2 | `baseline`, in order: (a) delete any leftover temp folder for this id under `<git dir>/spec-baseline/` (from `git rev-parse --git-path spec-baseline`) and say so on stderr. (b) If the staged README has a `baseline:` line and the staged `baseline/` hashes to it: refuse, "already taken" (a line with no staged `baseline/` counts as not taken). Before (c) and (d), `require_staged` runs, ignoring `baseline/` and a `baseline:` line as the only allowed unstaged README difference, so recovery never stages an edit nobody staged. (c) If an untracked `baseline/` exists on disk: when its `content_hash` (disk tree) equals the staged live hash, finish the job (write the line if absent, stage both, print the note "finished an interrupted run"); otherwise refuse naming the folder to delete. (d) If the README on disk differs from the index only by a `baseline:` line whose hash matches the disk `baseline/`, stage both and print the same note. (e) Otherwise `require_staged`, refuse a README that already has a `baseline:` line, then write the staged blobs of every hashed file byte for byte into a new temp folder, rename it to `<item>/baseline/` (on `PermissionError` retry up to 5 times, 200 ms apart; then a named failure, nothing in the item), insert the line `baseline: {hash: "sha256:<hex>", date: "<today UTC>"}` right after the `status:` line (line endings kept), and `git add` the folder and the README. The printed hash equals `content_hash` of the staged item before and after. Every git call has `GIT_TIMEOUT_S`. |
| FR-3 | `DiskTree` gains `entries(prefix)` (sorted POSIX paths; mode `120000` for a symlink, else `100644`) and `read_many(paths)`, so `content_hash` runs on the working tree for the CLI checker. |
| FR-4 | CK-50, one rule in two parts. (a) Any item whose README has a `baseline:` frontmatter key, at every status: the line matches `^baseline: \{hash: "sha256:[0-9a-f]{64}", date: "\d{4}-\d{2}-\d{2}"\}$`, the date is real and not after today, `baseline/README.md` exists, and `content_hash(tree, <item>/baseline)` equals the recorded hash (the error names the first file whose blob differs from the one a per-file comparison expects, when it can tell). (b) An item whose `created` is on or after `BASELINE_FROM`, at `spec-locked`, `building` or `shipped`, has the key. v2 and v3 items alike; the rule runs before the v3 branch of `check_work_item`. |
| FR-5 | `baseline_problem` compares blobs per path. For each HEAD entry `docs/work/<id>/baseline/<rel>`: the index holds the same blob at the same path, or (folder rename) the index holds no path under `docs/work/<id>/` and holds the same blob at `docs/work/<other>/baseline/<rel>`; otherwise refuse. The index may hold no `docs/work/<id>/baseline/` path that HEAD lacks once HEAD has one (no file added to a frozen copy); in a whole-folder rename the same holds under `docs/work/<other>/baseline/` beyond the renamed blobs. And when HEAD's README for an item (or its renamed README) has a `baseline:` line, the staged README carries the same line; removing or changing it is refused. Message: `<path>: baseline/ is frozen at <hash8>; list the change under Changes since baseline instead`. A commit that adds the first path under `docs/work/<id>/baseline/` must stage that item's README at `spec-locked` or later, and `content_hash(index, item)` must equal its `baseline.hash`; otherwise it is refused with `<id>: retake the baseline from the content being locked`. This first-baseline rule does not apply to the new folder of a whole-folder rename (the rename branch above matched). In a merge (MERGE_HEAD exists), a `baseline/` and `baseline:` line that MERGE_HEAD holds are frozen exactly as if HEAD held them (same blobs, same line), and a merge result may hold no first baseline that neither parent holds: it is refused with `<id>: a merge cannot bring a baseline that neither side holds`. A path whose folder differs from `baseline` only in letter case is refused with a message naming the path and saying the folder differs from `baseline` only in letter case. To retake a baseline taken too early, delete the untracked or staged-but-uncommitted `baseline/` (`git rm -r --cached` it if staged) and the `baseline:` line, stage the README, then rerun `baseline`. A committed baseline is never retaken. |
| FR-6 | `repoint_paths.py` skips any folder `baseline` directly under a `docs/work/<id>/` folder, so a repo move never rewrites a frozen copy. |
| FR-7 | `contracts/work-item.v2.json` and `contracts/work-item.v3.json` (`frontmatter.properties`) accept `baseline` as an object with `hash` and `date`, both required strings, no other key. |

### Data

The `baseline` key, the `baseline/` folder and the hash change: [data.md](data.md#schema).

### Failure modes

| Failure | Detection | Handling |
|---|---|---|
| Killed while writing the temp folder | a temp folder for the id under the git dir | the next run deletes it and starts again (FR-2 a) |
| Killed after the rename, before the line | an untracked `baseline/` that hashes to the staged live hash | the next run finishes the job (FR-2 c) |
| Killed after the line, before `git add` | README differs from the index only by the line | the next run stages both (FR-2 d) |
| Rename blocked by a scanner on Windows | `PermissionError` | 5 tries, 200 ms apart, then a named failure; the temp folder is left for the next run to delete |
| A frozen file edited on disk | CK-50 hash mismatch | error on the next check or gate run |
| A frozen file edit committed with `--no-verify` | CK-50 on the next check | error; restore with `git checkout <lock commit> -- docs/work/<id>/baseline` |
| `git` slow or hung | `GIT_TIMEOUT_S` (10 s) | named failure, exit 1 |

### Budget

`baseline` on a 20-file item: under 2 s. CK-50 on the same item: under 1 s added (NFR-1). No network, no model call.
Build: 6 to 8 hours (hash 0.5, command and recovery 2, CK-50 and `DiskTree` 1, gate rule 1, schemas and repoint
0.5, standard text and template 1).
