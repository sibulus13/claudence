# spec-front-page-baseline: references, envelope, trade-offs and assumptions

```mermaid
flowchart LR
  L[local prior art] -->|extend| T[spec tooling]
  W[web practice] -->|baseline + change log| T
  T -->|defaults| A[assumptions]
```

Back-linked from the front page ([README.md](README.md)). This file is the proposed home of these sections for
in-scope items (FR-6).

## References

| Source (file:line) | Status (working / partial / broken) | What it shows | Decision (extract / wrap / replace / ignore) + reason |
|---|---|---|---|
| C:/Users/Michael/.claude/scripts/review_record.py:127 | working | `content_hash`: the one item digest, used by records and the gate | extract: the baseline hash is this hash; only `baseline` is excluded and its line stripped |
| C:/Users/Michael/.claude/scripts/review_record.py:44 | working | `EXCLUDED_DIRS` (reviews, evidence, cycles) | extract: add `baseline` |
| C:/Users/Michael/.claude/scripts/review_record.py:112 | working | `without_status` strips the one `status:` line | extract: also strips at most one `baseline:` line |
| C:/Users/Michael/.claude/scripts/review_record.py:368 | working | `require_staged`: hash inputs must be staged | extract: `baseline` uses it as is |
| C:/Users/Michael/.claude/scripts/review_record.py:486 | working | `link_record`: temp file then link, crash safe | extract: the same pattern with a folder rename |
| C:/Users/Michael/.claude/scripts/spec_check.py:95 | partial | `DiskTree` has no `entries` or `read_many`, so the CLI cannot hash | extract: add both (FR-4) |
| C:/Users/Michael/.claude/scripts/spec_check.py:440 | working | the v3 early branch in `check_work_item` | wrap: baseline rules run before it, so v3 items get them |
| C:/Users/Michael/.claude/scripts/spec_gate.py:175 | working | `removal_problem`: a rule over staged changes, on every branch | extract: `baseline_problem` sits beside it |
| C:/Users/Michael/.claude/scripts/spec_v3.py:387 | working | `check_amendments`: the v3 Build amendments table | extract: accepts the new heading for in-scope v3 items |
| C:/Users/Michael/.claude/skills/dark-factory/WORK-ITEM-STANDARD.md:165 | working | Build amendments: rows for spec changes after the lock; the code review diffs against the lock commit (`:179`) | replace: becomes `Changes since baseline`; the diff runs against `baseline/` |
| C:/Users/Michael/.claude/skills/dark-factory/WORK-ITEM-STANDARD.md:320 | partial | the milestone owner-audit table, checked by hand | replace: the Progress table, checked by CK-53 |
| C:/Users/Michael/.claude/skills/dark-factory/REFERENCE.md:1192 | partial | `Spec-Baseline:` trailer: the baseline is a git commit found by `git log --grep`; absent for older work | replace: for in-scope items `baseline/` is the baseline; the consolidate mode reads it first |
| C:/Users/Michael/.claude/docs/work/review-records/components.md:44 | working | FR-1, the hash definition | extract: amended by FR-1 of this item |
| C:/Users/Michael/.claude/contracts/work-item.v3.json:28 | working | v3 frontmatter refuses unknown keys | extract: add `baseline` |
| C:/Users/Michael/.claude/scripts/repoint_paths.py:22 | working | the repo-move rewriter's skip list | extract: skip frozen copies (FR-13) |
| C:/Users/Michael/.claude/scripts/diagram_ratio.py:1 | working | the 1000 x 700 diagram check | ignore: used by hand on this item; not wired into the checker |
| D:/repo/Lib/weaver/.claude/worktrees/agent-a65081ed1143f31ef/docs/work/node-lifecycle/README.md:83 | working | a real item: defaults table, milestones, To consider; its front page is being restructured by another agent | extract: the worked example of the views; read only |

Searched `C:/Users/Michael/.claude/docs/work/` for `baseline`, `front page`, `review records`, `amendment`: found
`review-records` (shipped, owns the hash: extended here), `spec-references-envelope` (building, owns References and
Operating envelope: their rules move file, not meaning), `spec-standard-v3` (shipped, owns v3: touched only for the key
and the heading). None holds the front-page views or a frozen copy.

| Source (URL) | Date checked | What it shows | Decision |
|---|---|---|---|
| https://github.github.com/spec-kit/concepts/spec-persistence.html | 2026-12-22 | Spec Kit names no versioning or post-approval process for spec.md; it warns of silent divergence between artifacts | ignore: nothing to adopt; confirms the gap |
| https://en.wikipedia.org/wiki/Baseline_(configuration_management) | 2026-12-22 | a baseline is an approved, frozen snapshot; later changes go through change control against it | extract: the frozen copy plus a change table |
| https://ntrs.nasa.gov/api/citations/19980228473/downloads/19980228473.pdf | 2026-12-22 | NASA SCM guidebook: the approved requirements document is the first baseline; later baselines are it plus approved changes | extract: first lock is the baseline; changes are listed against it |
| https://docs.arc42.org/home/ | 2026-12-22 | arc42 sections: building block view, runtime view (scenarios incl. error behaviour), crosscutting concepts | extract: views map to call chains (runtime), function designs (building blocks), data schema |

## Operating envelope

| Assumption | How it is observed (not hoped) | If violated |
|---|---|---|
| No existing item has a `baseline/` folder or a `baseline:` line | AC-1 | refuse: the build stops; the hash change would make records stale |
| The temp folder and the item are on one volume, so the rename is atomic | AC-2 | refuse: the rename error is a named failure and nothing is written |
| Every commit to a repo with items runs the commit-msg hook | AC-6 | flag: CK-55 catches a bypassed edit on the next check |
| `created` is a quoted date string on every v2 item (CK-1) | `C:/Users/Michael/.claude/scripts/spec_check.py:427` | keep: CK-1 already refuses an unquoted date |

## Trade-offs

| Option | Latency | Cost | Maintenance | Extensibility | Refactorability | Verdict |
|---|---|---|---|---|---|---|
| Frozen copy in `baseline/`, hash in frontmatter, add-only gate rule | +1 s per check | zero | one hash, one rule | other tools read plain files | delete the folder rule | chosen |
| A git tag or `Spec-Baseline:` trailer per lock, diff from git | none | zero | needs history in every clone and a tag convention; older work has none (`REFERENCE.md:1192`) | needs git everywhere | low | rejected: the owner asked for a copy, and it is invisible in the editor |
| Copy the whole item, reviews included | +1 s | zero | reviews would be frozen twice | none | low | rejected: reviews are records, already immutable by name and hash |
| Keep Build amendments and add a second Changes table | none | zero | two tables with one role | none | low | rejected: the brief prefers one table |
| Views as a separate `front.md` | none | zero | two first pages | none | medium | rejected: README is what Catwalk and GitHub open |

## Patterns applied

| Pattern | Where | Why |
|---|---|---|
| Write to temp, rename into place | spec-tooling, `baseline` | a crash never leaves a partial frozen copy |
| Content addressing | spec-tooling, CK-55 | the recorded hash proves the copy unchanged without reading git history |
| Scope by creation date | spec-tooling, `in_scope` | old items keep passing with no marker and no backfill |
| One table per role | Changes since baseline, Progress | Build amendments and Milestones fold in rather than duplicate |

## Components chosen

| Need | Chosen (off the shelf) | Rejected | Why rejected |
|---|---|---|---|
| Digest | `hashlib.sha256` through the existing `content_hash` | a second hash | two hashes of one item is a defect |
| Diff | `difflib.unified_diff` (stdlib) | `git diff --no-index` | needs both sides on disk with the same normalisation; difflib takes the normalised text |
| Frozen-file guard | the existing commit-msg gate | a pre-commit hook of its own | a second gate entry point |

## Assumptions

Taste rows applied: `D:/repo/docs/TASTE.md:166` (front page shows call chains, function designs, data schema; detail
back-linked), `:167` (first approved spec frozen, current copy shows progress and changes), `:152` (overview readable
alone), `:154` and `:156` (landscape diagrams within 1000 x 700), `:148` (minimum surface: v3 views are a later stage),
`:150` (one review round, defaults table, To consider), `:151` (milestones with audit; Progress keeps the Audit cell).

| Assumption | Triage | Kind | Basis |
|---|---|---|---|
| "The spec" in the owner's words is the multi-file v2 item; v3 single-README items get the baseline and the Changes table now, the views in a later stage | assumed | intent | v3 forbids layer files (`SPEC-STANDARD-V3.md` Scope), so "link to a layer file" cannot hold there; the worked example is v2 |
| The freeze happens once, at the first lock; a reopen and relock keeps it and lists the changes as rows | assumed | intent | owner: "freezing of the initial spec" |
| "Another copy for the current progress" is the live files themselves; no third folder | assumed | intent | the approved proposal: "the live files are the current copy" |
| "Back-linked as references (layer files)" for assumptions, trade-offs, patterns and research sources means a new `rationale.md`; Purpose, Non-goals, Capabilities, NFRs and Gate plan stay in README below the views | assumed | intent | the approved list names those four; the others are traced by ACs and read by CK-7..CK-13 in README |
| The Progress table replaces the 2026-12-19 Milestones table for in-scope items | assumed | intent | one table per role (brief) |
| Hash and date live only in the frontmatter line; the front page links to `baseline/README.md` | assumed | technical | a body line would change the hash; GitHub renders frontmatter as a table and `diff` prints both |
| The scope date is a constant in `work-item.headings.v2.json`, set to the ship day | assumed | technical | items created before it keep passing (AC-13) |
| `baseline` stages what it writes | assumed | technical | one step fewer at the lock; matches what the gate reads |
| A design record is not required to take a baseline | derived | technical | v3 T1 locks need none (`C:/Users/Michael/.claude/scripts/review_record.py:289`); the gate's lock check already requires it where needed |
| Kinds are `scope added`, `scope cut`, `correction`; a discovery with no behaviour change is a `correction` with Test `none: <reason>` | assumed | technical | the approved kinds; the old `none:` rule (`WORK-ITEM-STANDARD.md:172`) |
| Research and experiment items get only the Overview view; bugfix gets Overview and Milestones and status | assumed | technical | the brief: a tiny item must not be forced to draw call chains |
| Moving `created` backwards to dodge the scope is not guarded | assumed | technical | low risk; see To consider |
