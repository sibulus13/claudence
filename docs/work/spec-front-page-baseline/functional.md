# spec-front-page-baseline: L3 behaviour and acceptance criteria

```mermaid
flowchart LR
  D[draft: warn] -->|baseline| L[locked: bind]
  L -->|row| B[building]
  L -->|edit| X[refused]
  B -->|passing| S[shipped]
```

## FR/NFR delta

| Before | After |
|---|---|
| README opens with Overview, then References, Operating envelope and the L0 sections | README opens with the views of the type's profile (Overview, Call chains, Function designs, Data schema, State machine, User workflow, Milestones and status); References, Operating envelope, Trade-offs, Patterns applied, Components chosen and Assumptions move to `rationale.md` |
| The lock is found by searching git history (`Spec-Baseline:` trailer, `skills/dark-factory/REFERENCE.md:1192`) | `baseline/` holds the locked content, its hash and date in the frontmatter, checked on every run |
| `Build amendments` lists build-time changes | `Changes since baseline` lists every change after the lock, with its kind and who asked |
| `Milestones` table with an Audit cell, checked by hand | `Progress` table: every milestone and AC with its status, checked by the checker |
| no command shows what changed since the lock | `review_record.py diff` prints it |

## Acceptance criteria

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | CAP-6, FR-1 | the existing golden item, and a copy of it with a `baseline/` folder and a `baseline:` line added; then `review_record.py verify --tree head` over claudence before and after the change | both items hash to the same digest, equal to the existing golden digest; the verify output is byte-identical before and after | any digest differs, or one record changes fresh to stale | tests/test_baseline.py::test_hash_ignores_baseline |
| AC-2 | CAP-2, FR-2, NFR-2 | a staged item in a temp repo; `baseline` is run; then run again; then run with a kill injected after the copy and before the rename, and after the rename before the README line | first run: `baseline/` equals the staged blobs byte for byte, the README has one valid `baseline:` line, both are staged, the printed hash equals `content_hash`; second run refuses with nothing written; after the first kill no `baseline/` exists and the next run succeeds; after the second kill the next run refuses naming the manual fix | a partial `baseline/`, a second copy, or a hash that differs from `content_hash` | tests/test_baseline.py::test_take_baseline |
| AC-3 | CAP-3, FR-4, FR-10, NFR-1 | an item with a valid baseline; then one baseline file edited, one deleted, one added; a block-style `baseline:` key; a future date; a 20-file item timed | the untouched item passes CK-55 in under 1 s added time; each damaged case is a CK-55 error naming the file or the line | a damaged case passes, or the clean check adds 1 s or more | tests/test_baseline.py::test_ck55_integrity |
| AC-4 | CAP-2, FR-5, FR-10 | an in-scope item without a `baseline:` line at `draft`, `spec-locked`, `building`; an out-of-scope item (created before `frontPageFrom`) at `building` without one | draft passes; spec-locked and building are CK-56 errors; the out-of-scope item passes | an in-scope locked item without a baseline passes, or the old item gets a finding | tests/test_baseline.py::test_ck56_scope |
| AC-5 | CAP-4, FR-11 | an in-scope building item whose live content differs from its baseline: with no Changes rows; with one valid row; with Kind `tweak`; with a `## Build amendments` heading; a v3 in-scope item with a valid Changes table | no rows is a CK-57 error; one valid row passes; `tweak` and the old heading are CK-57 errors naming the allowed values and the new heading; the v3 item passes | any of the error cases passes, or the valid cases fail | tests/test_baseline.py::test_ck57_changes |
| AC-6 | CAP-3, FR-12 | a temp repo with a hook installed and a committed baseline; a commit modifying a baseline file; a deletion; an amend that brings the edit; a merge whose conflict resolution edits it; a cherry-pick of such an edit; a folder rename of the whole item; a lock commit whose baseline hash differs from the staged content | every edit, deletion, amend, merge and cherry-pick is refused with the frozen message; the folder rename is accepted; the mismatched lock is refused | any edit lands, or the pure rename is refused | tests/test_baseline.py::test_gate_baseline_frozen |
| AC-7 | CAP-1, FR-5, FR-7 | in-scope fixtures: a feature README with all seven views in order; the same with two views swapped; a bugfix with Overview and Milestones and status; the swapped feature at `draft` | the ordered feature and the bugfix pass; the swapped feature is a CK-50 error at spec-locked and a CK-50 warning (exit 0) at draft | a wrong order passes at spec-locked, or the draft exits 1 | tests/test_front_page.py::test_ck50_order |
| AC-8 | CAP-1, FR-8 | view sections with: two tables; two fences; no final link; a link to a missing file; a link to a missing anchor; `n/a: not here` (2 words); `n/a: no state machine here` in State machine; `n/a: ...` in Overview; a `sequenceDiagram` in Overview | each bad case is a CK-51 error naming the view and the problem; the State machine n/a passes | a bad case passes, or the valid n/a fails | tests/test_front_page.py::test_ck51_view_shape |
| AC-9 | CAP-1, FR-9 | Call chains tables with all three paths, with `failure` missing, with a wrong header; Function designs with an empty Writes cell; Data schema with Required `maybe` | the full table passes; each bad case is a CK-52 error | a bad case passes | tests/test_front_page.py::test_ck52_view_tables |
| AC-10 | CAP-4, FR-9 | Progress tables: complete; missing AC-3; AC-2 twice; `passing` with Evidence `-`; at `shipped` one row `building`; at `shipped` an M row with Audit `pending` | the complete table passes; every other case is a CK-53 error | a bad case passes | tests/test_front_page.py::test_ck53_progress |
| AC-11 | CAP-1, FR-6 | an in-scope feature with References in README; with `rationale.md` missing `Trade-offs`; with a `rationale.md` References row citing a missing line | the first is a CK-54 error; the second a CK-4 error on rationale.md; the third a CK-48 error on rationale.md | the references stay accepted in README, or rationale.md is not checked | tests/test_front_page.py::test_ck54_rationale |
| AC-12 | CAP-5, FR-3 | an item with a baseline: unchanged; then one AC row added and `status:` changed; then a file added | unchanged prints `no changes since baseline`; the second shows only the AC row as `+`, not the status line; the third shows the new file against `/dev/null`-style empty side; exit 0 each time; no baseline refuses with exit 1 | the status or baseline line shows, a change is missing, or the exit code differs | tests/test_baseline.py::test_diff |
| AC-13 | CAP-6, FR-5 | `tests/fixtures/front_page/before-snapshot.json`: exit code and finding lines of `spec_check.py` for every item under `C:/Users/Michael/.claude/docs/work/` and `D:/repo/*/*/docs/work/`, captured with the checker before the change; the same run after | every exit code and finding line is identical (read-only run; output goes to a temp folder) | any item's exit code or findings change | tests/test_front_page.py::test_existing_items_unchanged |
| AC-14 | CAP-2, CAP-6, FR-10, FR-11 | a v3 item: in scope at spec-locked without a baseline; with a valid baseline line (v3 schema); with a CK-50 view missing | missing baseline is CK-56; the valid baseline passes CK-1 and CK-55; the missing view raises nothing (views do not bind v3) | the v3 schema refuses the key, or a view rule fires on v3 | tests/test_baseline.py::test_v3_baseline |
| AC-15 | CAP-3, FR-13 | a temp repo with `docs/work/x/baseline/README.md` citing an old path; `repoint_paths.py` run for that path; `context_catalog.py` run | the baseline file is unchanged and absent from the catalog; the live README is rewritten | the frozen copy is rewritten or listed | tests/test_baseline.py::test_scanners_skip_baseline |

## Outcome inventory

### Take the baseline (`review_record.py baseline`)

| Stage | Outcome | Kind | Class | Handled by |
|---|---|---|---|---|
| take | copy written, line added, both staged | success | nominal | AC-2 |
| take | item unstaged, or already has a baseline | invalid input | closed: refused | AC-2 |
| take | git fails or cannot hash the item | dependency fails | closed: refused | FR-2 |
| take | git call exceeds 10 s | timeout | closed: refused | FR-2 |
| take | killed before or after the rename | crash mid-step | closed: recovered | AC-2 |
| take | two runs at once on one item | concurrent actor | closed: refused | FR-2 (the second rename finds `baseline/`) |
| take | run again after success | duplicate or replay | closed: refused | AC-2 |
| take | CLI only | arrival channel | nominal | AC-2 |

### Check the baseline (CK-55, CK-56, CK-57)

| Stage | Outcome | Kind | Class | Handled by |
|---|---|---|---|---|
| check | hash matches, changes listed | success | nominal | AC-3 |
| check | edited, deleted or added frozen file; bad line; missing baseline | invalid input | closed: refused | AC-3, AC-4 |
| check | git tree unreadable | dependency fails | closed: refused | FR-4 (exit 2, as today) |
| check | n/a: the check reads local files only and has no wait | timeout | nominal | AC-3 |
| check | n/a: a read-only check has no partial state | crash mid-step | nominal | AC-3 |
| check | n/a: a read-only check shares no state | concurrent actor | nominal | AC-3 |
| check | the same check run twice gives the same result | duplicate or replay | nominal | AC-3 |
| check | CLI run on disk; commit gate on the index; trailer check on a source commit | arrival channel | nominal | AC-3, AC-6 |

### Commit a change under `baseline/` (spec gate)

| Stage | Outcome | Kind | Class | Handled by |
|---|---|---|---|---|
| gate | creation at lock with matching hash | success | nominal | AC-6 |
| gate | edit, delete or type change of a frozen file; mismatched creation | invalid input | closed: refused | AC-6 |
| gate | git fails | dependency fails | closed: refused | FR-12 (the gate fails closed, as today) |
| gate | git call exceeds 10 s | timeout | closed: refused | FR-12 |
| gate | n/a: the gate writes nothing | crash mid-step | nominal | AC-6 |
| gate | n/a: one commit at a time per index | concurrent actor | nominal | AC-6 |
| gate | the same edit replayed by amend or cherry-pick | duplicate or replay | closed: refused | AC-6 |
| gate | commit, amend, merge, squash, rebase, cherry-pick, revert, rename, first commit, import; `--no-verify` bypasses the hook and is caught by CK-55 on the next check | arrival channel | closed: refused | AC-6, AC-3 |

### Check the front page (CK-50 to CK-54)

| Stage | Outcome | Kind | Class | Handled by |
|---|---|---|---|---|
| views | every view in order, right shape, links resolve | success | nominal | AC-7 |
| views | wrong order, extra table, missing link, bad n/a, wrong table | invalid input | closed: refused | AC-7, AC-8, AC-9, AC-10, AC-11 |
| views | Mermaid parser or markdownlint fails | dependency fails | closed: refused | FR-8 (ToolError, exit 2, as today) |
| views | lint exceeds 90 s | timeout | closed: refused | FR-8 (`LINT_TIMEOUT_S`) |
| views | n/a: a read-only check has no partial state | crash mid-step | nominal | AC-7 |
| views | n/a: a read-only check shares no state | concurrent actor | nominal | AC-7 |
| views | n/a: deterministic output for the same files | duplicate or replay | nominal | AC-7 |
| views | an item created before `frontPageFrom` | arrival channel | nominal | AC-13 |

### Rejected outcomes

| Outcome | Why rejected |
|---|---|
| A frozen copy edited by a human with `--no-verify` and the README line edited to the new hash | the hash then matches; the gate's add-only rule (AC-6) is the guard, and `--no-verify` is outside every gate today. Restoring from the lock commit is possible because git keeps it |
| A second, later baseline after a reopen and relock | owner: the first approved version is frozen; a relock records its changes as rows |
