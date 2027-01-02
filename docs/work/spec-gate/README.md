---
id: spec-gate
type: feature
status: building
touches: [harness]
layers:
  architecture: modified
  component: modified
  functional: modified
  data: none
created: "2026-10-31"
owner: harness
lifecycle: false
children: [spec-gate-checker]
---
# Spec gate: no behaviour change lands on the default branch without a work item and its pass/fail tests

```mermaid
flowchart TD
  C[Committer: agent, Foreman, owner] --> G[git commit]
  G --> H[commit-msg hook: spec_gate.py]
  H --> K[spec_check.py]
  K --> W[docs/work/id/README.md]
  H -- building or shipped --> OK[commit lands]
  H -- anything else --> NO[commit rejected with the reason]
```

## Purpose
Every feature, fix or build is defined by a work item at `docs/work/id/` (Work-Item Standard v2). Enforcement runs inside git itself, through hooks the off-the-shelf pre-commit framework manages, so it sees the real staged files and the final message. It applies to every committer. This item is the migration of the earlier `docs/specs/spec-gate.md` into the v2 format; its behaviours keep their AC ids.

## Non-goals
- Backfilling work items for code that is already merged.
- Checking whether a test was red before its code (a reviewer checks that).
- The CI check for pull-request merges (a follow-up item).
- A pre-push hook on the default branch (the follow-up that closes the amend gap below).

## Capabilities
| CAP | Statement |
|---|---|
| CAP-1 | The service must reject a source commit on the default branch unless its Spec trailer names a work item whose status is building or shipped |
| CAP-2 | The service must not gate commits on other branches, merges, exempt subject types, or commits that stage no source |
| CAP-3 | The service must validate a work item and report one problem per line (the rules live in the child spec-gate-checker) |
| CAP-4 | The service must reject staged file names that contain a space or a non-ASCII character |
| CAP-5 | The user can install the hooks into every fleet repo with one command that is safe to re-run |

## Non-functional requirements
| NFR | Target | Method | Evidence |
|---|---|---|---|
| NFR-1 | checking the spec-gate item takes <= 5 s | latency-bench: time spec_check on this item | AC-11 |

## Trade-offs
| Option | Latency | Cost | Maintenance | Extensibility | Refactorability | Verdict |
|---|---|---|---|---|---|---|
| Parse the git command in a PreToolUse hook | low | low | very high: two reviews found 12 and 11 bypass forms | low | low | rejected: predicts the commit from text instead of observing it |
| git commit-msg hook via the pre-commit framework | low | low | low | high: other stages and hooks plug in | high | chosen |
| CI check on pull requests only | high | low | low | medium | high | rejected: acts after the commit has landed |

## Patterns applied
| Pattern | Where | Why |
|---|---|---|
| observe at the authoritative layer | spec-gate hook | git owns the staged index and the final message |
| tiered validation by status | spec_check (child) | placeholders are legal in a draft and illegal in a locked item |

## Components chosen
| Need | Chosen (off the shelf) | Rejected | Why rejected |
|---|---|---|---|
| git hook management | pre-commit framework | hand-written .git/hooks scripts | no install, update or stage handling |
| frontmatter parsing | PyYAML safe_load | hand-rolled key: value parser | cannot read nested layers or lists |
| frontmatter rules | one JSON Schema checked with jsonschema | hand-written if statements | cannot be shared with Catwalk's contract test |
| table rows | markdown-it-py plus pydantic models | regex over raw lines | breaks on code fences and escaped pipes |
| required headings | markdownlint rule MD043 | hand-rolled heading scan | cannot tell a heading from text in a code fence |
| diagram validity | the mermaid package parser under jsdom | @mermaid-js/parser | it cannot parse flowchart, sequence or state diagrams |

## Gate plan
| Risk | Kind (deterministic / qualitative) | Check | Blocking / advisory |
|---|---|---|---|
| an unspecified source commit lands | deterministic | tests/test_spec_gate.py runs real commits | blocking |
| the checker accepts an invalid item | deterministic | tests/test_spec_check.py fixture pairs | blocking |

## Known gaps
- Amend: `git commit --amend` re-runs the commit-msg hook, but an amend that only rewords a message whose staged diff is empty stages no source, so it passes. A pre-push hook on the default branch is the follow-up.
- Squash: a squash merge is gated like any commit, so it needs its own trailer. That is intended.
- Open question: whether a reworded amend of a source commit should be re-checked against the work item's current status.

## Build amendments
| Stage | Change or discovery | Why (what exposed it) | Test |
|---|---|---|---|
| implement | loosens: the `draft` to `spec-locked` move also lands when the newest design-class record is `fix-first` and the staged README has a `## Review answers` table with at least one row that is not blank; the record need not be fresh, because the answers change the content. No section or no filled row: refused, naming the record and the table to add. `block` stays refused, and a fix-first never ships (code class, or the design class of a research or experiment item). Amends FR-8 and AC-6 of the shipped item review-records | Owner approval 2027-01-01: design gets one review round, and the lock forced a second review after every fix-first (the gate follow-up named in D60) | tests/test_review_records.py: test_ac6_a_fix_first_with_filled_review_answers_locks_on_changed_content, test_ac6_review_answers_are_read_from_the_index_not_the_disk, test_ac6_a_lock_without_a_fresh_pass_is_refused_by_name (fix_first_no_answers, fix_first_answers_header_only, fix_first_answers_blank_row, block_with_answers), test_ac7_a_fix_first_with_review_answers_never_ships_on_the_design_class, test_ac7_a_fix_first_code_record_with_review_answers_does_not_ship |
| implement | The gate judges a tier or flag raise past draft as a move into `spec-locked`; that synthetic edge does not accept an answered fix-first and still needs a fresh `pass` | Reading `record_problem` in spec_gate.py: the answers that locked an item would otherwise also approve a flag added later, which no review saw | tests/test_spec_v3.py: test_ac11_a_raise_is_not_covered_by_an_answered_fix_first |
