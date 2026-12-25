---
id: spec-front-page-baseline
type: feature
status: building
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

# Spec front page and frozen baseline: the standard asks for seven views on the first page, and an item's first approved version is kept unchanged beside the current one

## Overview

```mermaid
flowchart LR
  E[designer] --> I[item]
  I --> B[baseline]
  B -->|copy, hash| I
  I -->|files| C[checker]
  C -->|errors| G[gate]
```

**What changes.** Two parts. (1) The standard and the work-item template ask every new item to open its README with
up to seven views, as H3s under `## Overview` (the layout weaver's node-lifecycle already uses, there with numbered titles; the standard's titles are the unnumbered ones and an optional `<n>. ` prefix is allowed): overview, call
chains, function designs, data schema, state machine, user workflow, milestones with owner questions and status.
This half is text only: no checker rule checks the layout until one real item has shipped with it. (2) At the first
lock, `review_record.py baseline` copies the item into `baseline/` and writes its hash and date into the frontmatter.
One checker rule (CK-50) and one gate rule keep that copy unchanged. Every existing item keeps passing unchanged.

**Fix round 1 (2026-12-22)** applied the design review of `3eae7b8` (fix-first: 4 blocking, 12 non-blocking) by
taking the reviewer's recommended cut; what was cut is under To consider.

**I read your words as follows (intent, please confirm or correct):**

1. "Freezing of the initial spec" happens once, at the first lock; a reopen keeps the first copy.
2. "Another copy for the current progress" is the live files; there is no third folder.
3. "Scope creep or changes added on after the initial version" are rows of `## Changes since baseline` in an item with a baseline; progress updates are not changes.
4. The front-page views are standard text and template first; checking them waits for one real item (a Taste `:148` reading: minimum surface).

Owner questions: none (every choice is reversible). The owner's words are under Purpose.

### Call chains

```mermaid
flowchart LR
  H[review pass] --> T[baseline --item]
  T -->|killed| T
  T --> K[commit: gate, checker]
  K -->|frozen file edited| X[refused]
  K --> L[locked]
```

| Path | Calls in order | Ends in |
|---|---|---|
| normal | `review_record.py hash`, `write`, `baseline`; `git commit`; `spec_gate` runs `spec_check` (CK-50), `baseline_problem` and `required_records` | locked, baseline committed |
| crash and resume | `baseline` killed at any point; run again: it finds what the killed run left and finishes it, or starts over | baseline staged |
| failure | a commit edits a file under `baseline/` or removes the `baseline:` line; `spec_gate.baseline_problem` | refused: frozen at hash8; `spec_check` also reports CK-50 |

Detail: [architecture.md](architecture.md#call-chains)

### Function designs

| Function | Inputs | Output | Writes | Fails how |
|---|---|---|---|---|
| `review_record.take_baseline` | repo root, item folder, today | hash, written paths | `baseline/`, the README `baseline:` line, the git index | refuses: unstaged item, baseline already taken, leftover that does not match, git timeout, rename still locked after retries |
| `review_record.content_hash` (changed) | tree, item folder | `sha256:` digest | nothing | HashError as today, plus two `baseline:` lines |
| `spec_check.ck50` | item, report | findings | nothing | errors: line malformed, copy missing or changed, in-scope item past draft without a line |
| `spec_gate.baseline_problem` | staged changes, HEAD and index trees | reason or none | nothing | refuses the commit |

Detail: [components.md](components.md#interface)

### Data schema

```mermaid
erDiagram
  WORK_ITEM ||--o| BASELINE : "frozen at first lock"
  BASELINE ||--|{ BASELINE_FILE : "copy of each hashed file"
```

| Object | Field | Type | Required | Written by |
|---|---|---|---|---|
| README frontmatter | `baseline.hash` | `sha256:` + 64 hex | yes, once taken | `review_record.py baseline` |
| README frontmatter | `baseline.date` | quoted `YYYY-MM-DD` | yes, once taken | `review_record.py baseline` |
| baseline folder | every hashed file | bytes as staged | yes, once taken | `review_record.py baseline` |
| `spec_check.py` | `BASELINE_FROM` | date string | yes | the builder, set to the ship day |

Detail: [data.md](data.md#schema)

### State machine

```mermaid
stateDiagram-v2
  draft --> locked: baseline taken
  locked --> draft: reopen, kept
  locked --> building: rows per change
  building --> shipped: all passing
```

| State | Entered when | Leaves to |
|---|---|---|
| draft | created, or reopened | locked |
| locked | design pass and baseline in one commit | draft, building |
| building | first source commit | shipped |
| shipped | gate green, audits closed | killed only |

Detail: [architecture.md](architecture.md#lifecycle)

### User workflow

```mermaid
flowchart LR
  O[owner] --> V[views]
  V -->|approved| F[baseline/]
  V -->|changed| C[Changes]
  C --> D[git diff]
  V --> A[approve]
```

The owner reads the front page alone. After the lock, the frozen first version is `baseline/README.md`; line detail
is `git diff --no-index docs/work/<id>/baseline/<file> docs/work/<id>/<file>` until a `diff` command is built.

Detail: [functional.md](functional.md#frnfr-delta)

### Milestones and status

| Step | Done when | Window | Status | Evidence | Audit |
|---|---|---|---|---|---|
| M1 | AC-1 to AC-7 green; the standard text and template edits of `standard-delta.md` applied; the one-off fleet run shows no item changed result | 2026-12-23 to 2026-12-24, 6 to 8 hours | done: merged in `c60582f` on 2026-12-24, about 3 hours of build plus one fix round | code review `reviews/2026-12-25-code-148fb617.md` (pass) | pass |
| M2 | weaver `node-lifecycle` takes its baseline at its lock (opt-in by the line) and the owner opens `baseline/README.md` beside the live README | by 2026-12-31 | baseline taken on 2026-12-24 with the new command (weaver commit `40120c2`); waiting for the owner to open it | CK-50 flagged a changed frozen file, then passed once restored | pending |
| AC-1 | - | - | passing | `tests/test_baseline.py::test_hash_ignores_baseline` | - |
| AC-2 | - | - | passing | `tests/test_baseline.py::test_take_baseline` | - |
| AC-3 | - | - | passing | `tests/test_baseline.py::test_ck50_integrity` | - |
| AC-4 | - | - | passing | `tests/test_baseline.py::test_ck50_scope` | - |
| AC-5 | - | - | passing | `tests/test_baseline.py::test_gate_baseline_frozen` | - |
| AC-6 | - | - | passing | `tests/test_baseline.py::test_repoint_skips_baseline` | - |
| AC-7 | - | - | passing | `tests/test_baseline.py::test_template_front_page_locks` | - |

At merge: set `BASELINE_FROM` in `scripts/spec_check.py` to the merge day.

Owner questions: none.

Detail: [functional.md](functional.md#acceptance-criteria)

## References

| Source (file:line) | Status (working / partial / broken) | What it shows | Decision (extract / wrap / replace / ignore) + reason |
|---|---|---|---|
| C:/Users/Michael/.claude/scripts/review_record.py:127 | working | `content_hash`: the one item digest, used by records and the gate | extract: the baseline hash is this hash; `baseline/` is excluded and its line stripped |
| C:/Users/Michael/.claude/scripts/review_record.py:44 | working | `EXCLUDED_DIRS` (reviews, evidence, cycles) | extract: add `baseline` |
| C:/Users/Michael/.claude/scripts/review_record.py:112 | working | `without_status` strips the one `status:` line | extract: also strips at most one `baseline:` line |
| C:/Users/Michael/.claude/scripts/review_record.py:368 | working | `require_staged`: hash inputs must be staged; excluded folders are ignored | extract: `baseline` uses it, so an untracked leftover `baseline/` does not block a rerun |
| C:/Users/Michael/.claude/scripts/review_record.py:486 | working | `link_record`: temp file then link, crash safe | extract: the same pattern with a folder rename |
| C:/Users/Michael/.claude/scripts/spec_check.py:95 | partial | `DiskTree` has no `entries` or `read_many`, so the CLI checker cannot hash | extract: add both |
| C:/Users/Michael/.claude/scripts/spec_check.py:440 | working | the v3 early branch in `check_work_item` | wrap: CK-50 runs before it, so v3 items get it |
| C:/Users/Michael/.claude/scripts/spec_gate.py:175 | working | `removal_problem`: a rule over staged changes, on every branch | extract: `baseline_problem` sits beside it |
| C:/Users/Michael/.claude/scripts/repoint_paths.py:22 | working | the repo-move rewriter's skip list | extract: skip frozen copies |
| C:/Users/Michael/.claude/contracts/work-item.v3.json:28 | working | v3 frontmatter refuses unknown keys | extract: add `baseline` |
| C:/Users/Michael/.claude/skills/dark-factory/WORK-ITEM-STANDARD.md:165 | working | Build amendments: rows for spec changes after the lock; the code review diffs against the lock commit (`:179`) | wrap: an item with a baseline lists changes under `Changes since baseline`; the rename of every reader and writer is deferred |
| C:/Users/Michael/.claude/skills/dark-factory/WORK-ITEM-STANDARD.md:320 | partial | the milestone owner-audit table, checked by hand | extract: the Progress table keeps its Audit cell, checked by hand |
| C:/Users/Michael/.claude/skills/dark-factory/REFERENCE.md:1192 | partial | `Spec-Baseline:` trailer: the baseline is a git commit found by `git log --grep`; absent for older work | wrap: kept; `baseline/` is the copy the owner can open |
| C:/Users/Michael/.claude/docs/work/review-records/components.md:44 | working | FR-1, the hash definition | extract: amended by FR-1 of this item |
| D:/repo/Lib/weaver/.claude/worktrees/agent-a65081ed1143f31ef/docs/work/node-lifecycle/README.md:18 | working | a real item with views as H3s under Overview and the L0 sections below; read only | extract: the layout of this item and of the template |

Searched `C:/Users/Michael/.claude/docs/work/` for `baseline`, `front page`, `review records`, `amendment`: found
`review-records` (shipped, owns the hash: extended here), `spec-references-envelope` (building, owns References and
Operating envelope: unchanged) and `spec-standard-v3` (shipped: touched only for the key). None holds a frozen copy.

| Source (URL) | Date checked | What it shows | Decision |
|---|---|---|---|
| https://github.github.com/spec-kit/concepts/spec-persistence.html | 2026-12-22 | Spec Kit names no versioning or post-approval process for spec.md; it warns of silent divergence | ignore: nothing to adopt; confirms the gap |
| https://en.wikipedia.org/wiki/Baseline_(configuration_management) | 2026-12-22 | a baseline is an approved, frozen snapshot; later changes go through change control against it | extract: the frozen copy plus a change table |
| https://ntrs.nasa.gov/api/citations/19980228473/downloads/19980228473.pdf | 2026-12-22 | NASA SCM guidebook: the approved requirements document is the first baseline | extract: the first lock is the baseline |
| https://docs.arc42.org/home/ | 2026-12-22 | arc42: building block view, runtime view (scenarios incl. errors), crosscutting concepts | extract: the views map to function designs and call chains |

## Operating envelope

| Assumption | How it is observed (not hoped) | If violated |
|---|---|---|
| No existing item has a `baseline/` folder or a `baseline:` line | AC-1 | refuse: the build stops; the hash change would make records stale |
| The temp folder and the item are on one volume, so the rename is one step | AC-2 | refuse: a named failure, nothing half-written is left in the item |
| Every commit to a repo with items runs the commit-msg hook | AC-5 | flag: CK-50 catches a bypassed edit on the next check |
| `created` is a quoted date string on every checked v2 item | C:/Users/Michael/.claude/skills/dark-factory/WORK-ITEM-STANDARD.md:382 | keep: CK-1 already refuses an unquoted date |

## Purpose

Owner words (2026-12-22, session, through the coordinator, verbatim): "I would expect the spec to also show us the
high level function call chains, function call designs, data schema designs - propose what high level
visualizations, lists, and info is required for a comprehensive spec, vs what should be backlinked as references from
it. Lets also note the freezing of the initial spec, as well as provision another copy for the current progress as
well as any scope creep or changes added on after the inital version", then "yes" to the coordinator's proposal, whose text
said "`spec_check.py` gains one rule" and "About half a day for the standard text and the checker rule" (the
coordinator's words, not the owner's).

After a lock, nobody can show today what was first approved and what changed since without searching git history
(`C:/Users/Michael/.claude/skills/dark-factory/REFERENCE.md:1192`).

## Non-goals

- No checker rule on the front-page layout yet (deferred, To consider 1).
- No rename of `Build amendments` across its readers and writers (deferred, To consider 3).
- No `diff` command; `git diff --no-index` per file serves meanwhile (To consider 4).
- No backfill of existing items.

## Capabilities

| CAP | Statement |
|---|---|
| CAP-1 | The user can open a new item's front page laid out in the seven views, and that layout locks under today's checker |
| CAP-2 | The service must keep the first approved version of an item in `baseline/`, with its hash and date |
| CAP-3 | The service must refuse a frozen copy that changed, on disk or in a commit |
| CAP-4 | The service must recover a baseline run killed at any point, by finishing it or starting over |
| CAP-5 | The service must not change the result of any existing item or review record |

## Non-functional requirements

| NFR | Target | Method | Evidence |
|---|---|---|---|
| NFR-1 | CK-50 adds < 1 s to `spec_check` on a 20-file item | latency-bench: timed in AC-3 | AC-3 |
| NFR-2 | zero partial `baseline/` folders after a kill at any point of `baseline` | fault-injection: kills injected in AC-2 | AC-2 |

## Trade-offs

| Option | Latency | Cost | Maintenance | Extensibility | Refactorability | Verdict |
|---|---|---|---|---|---|---|
| Frozen copy in `baseline/`, hash in frontmatter, one checker rule, add-only gate rule | under 1 s per check | zero | one hash, one rule | other tools read plain files | delete the rule and folder | chosen |
| A git tag or `Spec-Baseline:` trailer per lock, diff from git | none | zero | needs history in every clone; older work has none | needs git everywhere | low | rejected: the owner asked for a copy, and a tag is invisible in the editor |
| Copy the whole item, reviews included | under 1 s | zero | reviews frozen twice | none | low | rejected: records are already bound to a hash |
| Check the front-page layout now (eight rules, `rationale.md`) | +1 s | zero | five rules retargeted, many readers | high | medium | rejected for now: 3 to 5 times the approved size (review finding 4); after one real item |

## Patterns applied

| Pattern | Where | Why |
|---|---|---|
| Write to temp, rename into place | `review_record.py baseline` | a crash never leaves a partial frozen copy |
| Content addressing | CK-50 | the recorded hash proves the copy unchanged without git history |
| Scope by creation date | CK-50 | old items keep passing with no marker and no backfill |
| Prove by one real item before enforcing | the front-page layout | text and template first; rules after node-lifecycle ships with it |

## Components chosen

| Need | Chosen (off the shelf) | Rejected | Why rejected |
|---|---|---|---|
| Digest | `hashlib.sha256` through the existing `content_hash` | a second hash | two hashes of one item is a defect |
| Line diff for the owner | `git diff --no-index` | a `diff` subcommand | deferred until a real need shows |
| Frozen-file guard | the existing commit-msg gate | a pre-commit hook of its own | a second gate entry point |

## Gate plan

| Risk | Deterministic or qualitative | Check | Blocking or advisory |
|---|---|---|---|
| An existing item or record changes result | deterministic | AC-1; the one-off fleet run (M1 evidence, counts only) | blocking |
| A frozen copy can be edited and committed | deterministic | AC-3, AC-5 | blocking |
| The template layout does not lock under today's rules | deterministic | AC-7 | blocking |
| The front page reads well to the owner | qualitative | M2 audit | advisory |
| Diagrams exceed 1000 x 700 | deterministic | `python C:/Users/Michael/.claude/scripts/diagram_ratio.py` on each file of this item | advisory |

## Owner decisions and defaults

Approved with the whole spec. No one-way choice is left, so there is no owner question.

| Choice | Default | Why | Reversible by |
|---|---|---|---|
| Size | the reviewer's cut: one checker rule (CK-50), one gate rule, one command, the hash change, text and template | the size in the proposal the owner said yes to (one rule, about half a day; the coordinator's words); review finding 4 | the deferred list |
| Which items CK-50 binds | an item with a `baseline:` line, always; an item created on or after `BASELINE_FROM` (the ship day), from `spec-locked` | every existing item keeps passing, no backfill | the constant in `spec_check.py` |
| Where the views go | H3s under `## Overview`; the required v2 sections stay in README below | locks under today's rules (review finding 1) | a later layout item |
| Changes after lock | an item with a baseline uses `## Changes since baseline` (Date, Kind, Stage, Change, Why, Who asked, Test); others keep `## Build amendments`. No rule ties rows to the hash; Progress edits are never changes | one table per item; review finding 3 | the deferred rename |
| Who takes the baseline | `review_record.py baseline`, which also stages it | it owns the hash and the staged-tree rules | a manual copy also passes if exact |
| Where hash and date live | one frontmatter line, stripped from the hash | the lock's design record stays fresh | a body line with a hash rule for it |
| Proving `baseline/` unchanged | recomputed hash (CK-50) and the gate's per-path blob comparison | the hash catches any edit; the gate stops a commit of one | removing either check |
| Records after lock | unchanged: the ship needs a fresh code record of the amended content (ADR 0001) | no new rule needed | none |

## Assumptions

Taste rows applied: `D:/repo/docs/TASTE.md:166` (front page shows call chains, function designs, data schema),
`:167` (first approved spec frozen, current copy shows progress and changes), `:152` (overview readable alone),
`:154` and `:156` (landscape diagrams within 1000 x 700), `:148` (minimum surface: the layout rules wait for a real
item), `:150` (one review round, To consider), `:151` (milestones with audit, kept in the Progress table).

| Assumption | Triage | Kind | Basis |
|---|---|---|---|
| The freeze happens once, at the first lock; a reopen keeps it | assumed | intent | owner: "freezing of the initial spec" |
| The live files are the current copy; no third folder | assumed | intent | the approved proposal |
| Progress updates are status, not scope changes | assumed | intent | review finding 3 |
| The layout is text and template until one real item ships with it | assumed | intent | owner's size; review finding 4 |
| `BASELINE_FROM` is a constant in `spec_check.py`, not in the generated headings file | derived | technical | `C:/Users/Michael/.claude/scripts/gen_heading_config.py:57` regenerates that file; review finding 7 |
| `baseline` stages what it writes | assumed | technical | one step fewer; the gate reads the index |
| A design record is not required to take a baseline | derived | technical | v3 T1 locks need none (`C:/Users/Michael/.claude/scripts/review_record.py:289`) |
| Until the writers are renamed, a `Build amendments` row added to an item with a baseline is moved under `Changes since baseline` by the parent at ship | assumed | technical | review finding 6: skill and persona edits need the owner's before and after yes |
| A rename retry of 5 tries, 200 ms apart, covers a virus scanner holding the folder | assumed | technical | review finding 13; revisit if the named failure shows up |

## Open questions

1. Whether Catwalk should show `baseline/` (Catwalk lists top-level folders only, so it never lists it as an item).
2. Whether the consolidate mode (`C:/Users/Michael/.claude/skills/dark-factory/REFERENCE.md:1192`) should read `baseline/` first.

## To consider

Deferred by fix round 1 (review of `3eae7b8`). Trigger for rows 1 to 6: after one real item has shipped with the
layout and a baseline.

| # | Note | Where | Proposed |
|---|---|---|---|
| 1 | Checker rules on the layout: view order, view shape (one diagram per path in Call chains, review finding 11), view tables, the Progress table (without the "any `M<n>` named anywhere" match, finding 12) | review findings 4, 11, 12 | one rule per view family, its own item |
| 2 | `rationale.md` for the back-linked sections, with CK-4, CK-5, CK-47, CK-48, CK-49 retargeted (findings 5 and 8 become live only then) | review findings 5, 8 | its own item; keep them in README meanwhile |
| 3 | Rename `Build amendments` to `Changes since baseline` everywhere: `skills/spec-deltas/SKILL.md:10,14`, `agents/bob.md:35`, `agents/reviewer.md:45`, `agents/README.md:26,53`, `docs/adr/0001-review-records-gate-lock-and-ship.md:33`, `skills/dark-factory/SPEC-STANDARD-V3.md:132`, `scripts/spec_v3.py:387`, `tests/test_spec_v3.py:529,1330` | review finding 6 | needs the owner's before and after yes on the skill and persona text |
| 4 | `review_record.py diff` | review recommended cut | build when `git diff --no-index` proves clumsy at M2 |
| 5 | `context_catalog.py` skip of `baseline/` | review recommended cut | add if a catalog run lists frozen copies |
| 6 | A committed regression snapshot of the fleet | review finding 2 | stays a one-off script run with counts only; never fleet data in this public repo |
| 7 | The References row for weaver's node-lifecycle cites a temporary agent worktree | README.md References | re-point to `D:/repo/Lib/weaver/docs/work/node-lifecycle/README.md` after its branch merges |
| 8 | `created` could be moved backwards to leave `BASELINE_FROM` | `C:/Users/Michael/.claude/contracts/work-item.lifecycle.v1.json:1` | the gate pins `created` once the HEAD copy is past draft |
| 10 | A `baseline/` folder on disk with no `baseline:` line is outside the hash and outside CK-50; the gate refuses committing it (first-baseline rule), so only an uncommitted folder goes unchecked | code review 315ce87, finding 4 | a CK-50 warning for an orphan `baseline/` if one is ever seen |
| 11 | A squash merge (no MERGE_HEAD) of a branch that locked an item with a baseline is judged as a first baseline, so it is refused once the item was edited after the lock | code review 315ce87, finding 1 | read the squashed branch's tip, or merge such branches with `--no-ff` |
| 9 | The tables at `skills/dark-factory/SPEC-STANDARD-V3.md:80-84,182` are already garbled | review finding 16 | repair in the rename item (row 3) |

## Build amendments

| Stage | Change or discovery | Why (what exposed it) | Test |
|---|---|---|---|
| implement | The first-baseline gate rule skips the new folder of a whole-folder rename; FR-5 says so | design verify note 1; with the exclusion removed, the folder-rename case went red with the retake message | tests/test_baseline.py::test_gate_baseline_frozen |
| implement | functional.md outcome row "replayed by amend or cherry-pick" corrected: a cherry-pick does not run the commit-msg hook (git's githooks page: commit-msg is invoked by `git commit` and `git merge`), so CK-50 catches it | design verify note 2; not run in a temp repo (the shell guard refuses a `git init` outside a theme folder) | none: text correction |
| implement | The FR-5 retake steps say "stage the README", and the gate's retake message lists the steps | design verify note 3 | tests/test_baseline.py::test_gate_baseline_frozen |
| implement | `## Front page` sits before `## Outcome inventory`, not right after "Required headings per type" (an H3 under "Folder layout"): an H2 there would re-parent the L0 to L3 H3s | the standard's heading structure | none: placement only |
| implement | AC-7 binds the template by its heading outline: the fixture `tests/fixtures/baseline/valid/front-page/README.md` is the template with its placeholders filled, and the test asserts both outlines are equal before it checks the fixture | "placeholders filled from a fixture" needs a filled copy | tests/test_baseline.py::test_template_front_page_locks |
| implement | Template: the context diagram moved under `## Overview`, the multi-package milestone flowchart dropped (the Progress table replaces it), the Overview comment applies to every item | Edit 2 ("a new item's README opens with `## Overview`") with Edit 8 | tests/test_baseline.py::test_template_front_page_locks |
| implement | The rename is tried 5 times in all, 200 ms apart (not 1 try plus 5 retries) | FR-2 "retry up to 5 times" against the outcome row "after 5 tries"; AC-2's 2 and 6 errors hold either way | tests/test_baseline.py::test_take_baseline |
| implement | `BASELINE_FROM = "2026-12-24"`, the build day; set it to the merge day if the merge lands later | the ship day is not known at build time | tests/test_baseline.py::test_ck50_scope |
| implement | CK-50 names the changed file by comparing with HEAD's frozen copy; with no HEAD copy (uncommitted, or no git repo) it names `baseline/` | FR-4 "when it can tell" | tests/test_baseline.py::test_ck50_integrity |
| implement | The first commit set `building` together with the red tests: CK-20 at `building` needs the cited test file to exist | the commit gate | none: commit order only |
| implement | A worktree needs `node_modules` (here a junction to the main checkout's), or every test that runs `spec_check` fails closed (105 of 320 before the junction) | environment | none: environment |
| implement | CK-50 (b) binds only an item whose `created` is a `YYYY-MM-DD` string; a missing or malformed `created` stays CK-1's finding | the one-off fleet run: 30 items without `created` gained a CK-50 error (`str(None)` sorts after the date) | tests/test_baseline.py::test_ck50_scope |
| qa | The gate judges a `--no-ff` merge against MERGE_HEAD too: a baseline MERGE_HEAD holds is frozen as if HEAD held it (the merge of a branch that locked then built an item is accepted), a merge result may not add a baseline neither parent holds, and a merge may not alter frozen blobs; FR-5 and the arrival-channel row say so | code review of 315ce87, finding 1 (blocking): the merge was refused with "retake the baseline" for an item already baselined | tests/test_baseline.py::test_gate_baseline_frozen |
| qa | The gate refuses a folder that differs from `baseline` only in letter case (`Baseline/`), with a named message | code review of 315ce87, finding 3: it passed the gate and made the live hash a HashError | tests/test_baseline.py::test_gate_baseline_frozen |
| qa | `BASELINE_FROM` stays 2026-12-24; the milestone view now says to set it to the merge day at merge | code review of 315ce87, finding 2 | none: a constant set at merge |
