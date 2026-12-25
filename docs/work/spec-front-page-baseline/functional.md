# spec-front-page-baseline: L3 behaviour and acceptance criteria

```mermaid
flowchart LR
  D[draft] -->|baseline| L[locked: CK-50 binds]
  L -->|row| B[building]
  L -->|edit| X[refused]
  B -->|passing| S[shipped]
```

## FR/NFR delta

| Before | After |
|---|---|
| The standard asks for an Overview, then References and the L0 sections | The standard and template ask for seven views as H3s under Overview (text only; not checked yet) |
| The lock is found by searching git history (`Spec-Baseline:` trailer) | `baseline/` holds the locked content; its hash and date are in the frontmatter, checked by CK-50 |
| `Build amendments` lists build-time changes | an item with a baseline lists every change after the lock under `Changes since baseline`, with kind and who asked |
| no gate rule on frozen files | the gate refuses any change to a committed `baseline/` file or `baseline:` line |

## Acceptance criteria

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | CAP-5, FR-1 | the existing golden item, and a copy with a `baseline/` folder and a `baseline:` line added; a README with two `baseline:` lines | the first two hash to the same digest, equal to the existing golden digest; two lines is a HashError | a digest differs, or two lines hash | tests/test_baseline.py::test_hash_ignores_baseline |
| AC-2 | CAP-2, CAP-4, FR-2, NFR-2 | a staged item in a temp repo; `baseline` run; run again; a kill injected while writing the temp folder, after the rename, and after the line before `git add`; a rename that raises `PermissionError` twice, then six times | first run: `baseline/` equals the staged blobs byte for byte, one valid line, both staged, printed hash equals `content_hash`; second run refuses; after each kill the next run ends with the same result as an uninterrupted run; two errors then success; six errors is a named failure with nothing in the item | a partial `baseline/`, a second copy, a hash other than `content_hash`, or a rerun that cannot recover | tests/test_baseline.py::test_take_baseline |
| AC-3 | CAP-3, FR-3, FR-4, NFR-1 | an item with a valid baseline, checked on disk and through the index; then one baseline file edited, one deleted, one added; a block-style key; a future date; a 20-file item timed | the untouched item passes in both trees, CK-50 adding under 1 s; each damaged case is a CK-50 error naming the file or the line | a damaged case passes, or the clean check adds 1 s or more | tests/test_baseline.py::test_ck50_integrity |
| AC-4 | CAP-2, CAP-5, FR-4, FR-7 | items without a line: created on `BASELINE_FROM` at `draft`, `spec-locked`, `building`; created the day before at `building`; a v3 item created on `BASELINE_FROM` at `spec-locked`; then the v3 item with a valid line | draft passes; spec-locked and building are CK-50 errors; the older item passes; the v3 item without a line is a CK-50 error and with a line passes CK-1 and CK-50 | an in-scope locked item without a baseline passes, the older item gets a finding, or the v3 schema refuses the key | tests/test_baseline.py::test_ck50_scope |
| AC-5 | CAP-3, FR-5 | a temp repo with the hook installed and a committed baseline; commits that modify a baseline file, delete one, add one, change its type; an amend bringing an edit; a merge whose resolution edits one; a rename of the whole item folder; a commit removing the `baseline:` line; one changing it; a lock commit whose baseline hash differs from the staged content; a commit adding a first baseline while the README is still `draft` | every edit, deletion, addition, type change, amend, merge, line removal and line change is refused with the frozen message; the mismatched lock and the draft baseline are refused with the retake message; the folder rename is accepted | any edit lands, a mismatched baseline is committed, or the folder rename is refused | tests/test_baseline.py::test_gate_baseline_frozen |
| AC-6 | CAP-3, FR-6 | a temp tree with `docs/work/x/baseline/README.md` and `docs/work/x/README.md` both citing an old path; `repoint_paths.py` run for that path | the baseline file is byte-identical; the live README is rewritten | the frozen copy changes | tests/test_baseline.py::test_repoint_skips_baseline |
| AC-7 | CAP-1 | the template README with its placeholders filled from a fixture (views as H3s under Overview, the L0 sections below), set to `spec-locked`, checked by today's rules plus CK-50 with a baseline | `spec_check.py --require-sections` exits 0 | any finding | tests/test_baseline.py::test_template_front_page_locks |

## Outcome inventory

### Take the baseline (`review_record.py baseline`)

| Stage | Outcome | Kind | Class | Handled by |
|---|---|---|---|---|
| take | copy written, line added, both staged | success | nominal | AC-2 |
| take | item unstaged, already taken, or a leftover that does not match | invalid input | closed: refused | AC-2 |
| take | git fails or the item cannot be hashed | dependency fails | closed: refused | FR-2 |
| take | a git call exceeds 10 s; a rename stays locked after 5 tries | timeout | closed: refused | AC-2 |
| take | killed at any of three points | crash mid-step | closed: recovered | AC-2 |
| take | two runs at once on one item | concurrent actor | closed: refused | FR-2 (the second rename finds `baseline/`) |
| take | run again after success | duplicate or replay | closed: refused | AC-2 |
| take | CLI only | arrival channel | nominal | AC-2 |

### Check the baseline (CK-50)

| Stage | Outcome | Kind | Class | Handled by |
|---|---|---|---|---|
| check | hash matches; in-scope item has its line | success | nominal | AC-3 |
| check | edited, deleted or added frozen file; bad line; missing baseline | invalid input | closed: refused | AC-3, AC-4 |
| check | git tree unreadable | dependency fails | closed: refused | FR-3 (exit 2, as today) |
| check | n/a: the check reads local files and never waits | timeout | nominal | AC-3 |
| check | n/a: a read-only check leaves no partial state | crash mid-step | nominal | AC-3 |
| check | n/a: a read-only check shares no state | concurrent actor | nominal | AC-3 |
| check | the same check twice gives the same result | duplicate or replay | nominal | AC-3 |
| check | CLI run on disk; commit gate on the index; trailer check on a source commit | arrival channel | nominal | AC-3, AC-5 |

### Commit a change under `baseline/` (spec gate)

| Stage | Outcome | Kind | Class | Handled by |
|---|---|---|---|---|
| gate | creation at lock; a folder rename | success | nominal | AC-5 |
| gate | edit, delete, add or type change of a frozen file; removed or changed line | invalid input | closed: refused | AC-5 |
| gate | git fails | dependency fails | closed: refused | FR-5 (fails closed, as today) |
| gate | a git call exceeds 10 s | timeout | closed: refused | FR-5 |
| gate | n/a: the gate writes nothing | crash mid-step | nominal | AC-5 |
| gate | n/a: one commit at a time per index | concurrent actor | nominal | AC-5 |
| gate | the same edit replayed by amend (a cherry-pick does not run the commit-msg hook: CK-50 catches it on the next check) | duplicate or replay | closed: refused | AC-5, AC-3 |
| gate | commit, amend, merge (a baseline either parent holds stays frozen; one neither holds is refused), squash, revert, rename, first commit, import; a rebase, a cherry-pick and `--no-verify` do not run the commit-msg hook and are caught by CK-50 on the next check; a repo move skips frozen files | arrival channel | closed: refused | AC-5, AC-3, AC-6 |

### Rejected outcomes

| Outcome | Why rejected |
|---|---|
| A frozen copy and its line both edited and committed with `--no-verify` | the hash then matches; `--no-verify` is outside every gate today; git keeps the lock commit to restore from |
| A second, later baseline after a reopen and relock | the first approved version is the one frozen; later changes are rows |
| A rule that a changed item needs a Changes row | Progress updates live in the same hashed README, so every building item would need a fake row (review finding 3) |
