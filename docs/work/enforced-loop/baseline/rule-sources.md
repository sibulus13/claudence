# Enforced loop: the rule texts, before and proposed

```mermaid
flowchart LR
  L["lifecycle file:<br/>the numbers"] --> P["agent-dispatch.md:<br/>the loop in words"]
  P --> O["every other file:<br/>one pointer"]
```

Nothing here is applied. The owner approves this text with the spec; track C applies it in the same commit that turns the
loop on. **One home:** the numbers live in `contracts/work-item.lifecycle.v1.json`, the words in
`playbooks/agent-dispatch.md` § Design, and every other source points there. "Before" quotes are cut with `[...]`.

## The seven sources

### 1. `playbooks/agent-dispatch.md:64-74` (the home)

Before:

> - **Design: one shot, in four steps** [...] The designer fixes the blocking ones once; every non-blocking one goes into the
> spec's `## To consider` section [...] No verify review, no second design review. (4) **The owner approves the whole spec once** [...]

Proposed (replaces the bullet):

> - **Design: one round, enforced by code** (owner 2027-01-01). The numbers are in
>   `contracts/work-item.lifecycle.v1.json`; `python ~/.claude/scripts/loop_move.py --item <path>` prints the next move and
>   what it lacks.
>   1. **Research and grill** (sizes M and L): the probe file, then the owner's answers in `## Grill answers`.
>   2. **Draft**: one designer dispatch. State the counts; the size is computed.
>   3. **One round**: one reviewer per lens, in parallel, on the same staged content. S has one `holistic` reviewer. The main
>      session merges the reports, answers the three triage questions per finding, and files ONE record.
>   4. **Answers**: the main session writes an answer to each blocking finding in `## Review answers`. No subagent edits
>      the spec after the round.
>   5. **Approval** (sizes M and L): the owner approves once; `review_record.py approve` files the exact words.
>   6. A hard blocker found after the round is fixed by hand in the main session and listed in `## Build amendments`.

### 2. `playbooks/agent-dispatch.md:28-43`

Before:

> - T1 feature or unflagged bugfix: draft -> red tests -> build -> code review. No adversary, no design review.
> - T2 feature or flagged bugfix: probe first ([...] then the reviewer in adversary mode [...]), then draft -> one design review [...]
> - **Who locks:** the parent session, and only by committing the `draft` → `spec-locked` move while a fresh `pass` design (or verify) record sits in `reviews/`.

Proposed:

> - Size sets the path: S is T1, M and L are T2. The steps of each are in § Design. An unflagged bugfix has no design round.
> - v2 items: the same one round. A clean `pass` may lock directly; a `fix-first` goes through `reviewed`.
> - **Who locks:** the main session, with `loop_move.py`, which checks the same rule as the commit gate.

Lines 11 and 10 also change. Line 11, before: "Tag every dispatch description with its stage and work item, e.g.
`[design-review review-records]`". Proposed: "The first line of every brief is the dispatch tag, e.g.
`[design-review:adversarial D:/repo/Lib/x/docs/work/my-item]`; the guard refuses a brief without it." Line 10, before: "one
rating scale: R / F / H". Proposed: "one triage scale: the three questions in `GLOSSARY.md`, Triage".

### 3. `skills/dark-factory/SPEC-STANDARD-V3.md:149-153`

Before:

> - **Design check** (owner 2026-11-03, D60): none by default [...] Only a T2 item with a `security`, `data`, `contract` or
>   `live` flag, or in a `public` or `revenue` repo, gets one check [...] one fix [...], no verify [...]

Proposed:

> - **Design round**: one, for every feature and flagged bugfix. See `playbooks/agent-dispatch.md` § Design.

Same file, three more lines. Tiers (`:38-39`), before "1-5 ACs, no risk flag" and "6-15 ACs, or any risk flag": proposed
"size S" and "size M or L", with the count table. Frozen (`:50-53`), before "that commit needs a fresh design record":
proposed "that commit needs a fresh owner approval". Ready (`:125-126`), before "a fresh `pass` design or verify record matches
the item's hash [...] T1 and unflagged bugfix lock on the mechanical check alone": proposed "the item is `reviewed`, every blocking
finding is answered, and for M and L an owner approval matches the item's hash".

### 4. `skills/dark-factory/CYCLE.md:12-14`

Before:

> - **Adversary pass** between Design and DesignReview [...]
> - **Budget, every size** [...]: one review, at most one fix round, then a **verify review** of only the fix diff. A second `fix-first` goes to Edna (designer) in decision mode.

Proposed:

> - **Design**: one round, no verify (`playbooks/agent-dispatch.md` § Design). The adversary is a lens of that round.
> - **Code budget, every size**: [the sentence above, unchanged, now for code reviews only].

### 5. `GLOSSARY.md`, "Review budget", "Rating" and "Breaking finding"

Before:

> **Review budget**: Per work item and per review kind: one review, at most one fix round, then one verify review; a second fix-first verdict goes to Edna (designer) in decision mode.
>
> **Rating**: The weight of one finding: R (real now), F (future [...]), H (hardening: optional).

Proposed:

> **Review budget**: Design: one round per work item, never a second. Code: one review, its fix rounds, then one verify review; a second fix-first goes to Edna in decision mode.
>
> **Triage**: Three questions per finding: likely, impact (low, high or severe), widespread. The result (blocks, amendment or backlog) is computed from `contracts/work-item.lifecycle.v1.json`. _Avoid_: R/F/H, class A to D, severity.
>
> **Breaking finding**: A finding whose triage result is `blocks`.

### 6. `agents/README.md:63-69`

Before:

> - **T1**: Edna [...] drafts, the checker passes, the parent locks; Bob builds [...]
> - **T2**: a probe (researcher) and a reviewer in adversary mode before one draft; one design check [...] one fix round of breaking findings, no verify [...]
> - **A second fix-first or an `approach` finding** goes to Edna in decision mode for an ADR.

Proposed:

> - **Design**: `playbooks/agent-dispatch.md` § Design. One round; the code refuses a second.
> - **Code**: one review, its fix rounds, one verify. A second fix-first on **code** goes to Edna in decision mode for an ADR.

### 7. `scripts/review_record.py:336-351`

Code, not text. Before: the newest design record must be `pass` on the current hash. Proposed: the lock rule in the
[README](README.md#what-each-move-checks).

## Files that repeat one of the seven

| File | Before | Proposed |
|---|---|---|
| `agents/reviewer.md:21-31` | mode `adversary`, "T2, before the one draft" | the same text as lens `adversarial` of mode `design`, on the draft |
| `agents/reviewer.md:38-42` | "count the item's `reviews/` records [...] if a design review of this item already ran, do not review again" | "The guard allows one round. Judge only your lens; label nothing `blocking`: answer the three triage questions per finding" |
| `agents/reviewer.md:71-76` | "a rating (`R` [...], `F` [...], `H` [...]), `breaking: yes/no`, [...] (class A, B, C or D in the review-and-run skill [...])" | "the three triage answers (`GLOSSARY.md`, Triage)" |
| `agents/edna.md:3` | "for fix rounds on a spec, and for every `approach` finding or second fix-first verdict" | "for every second fix-first verdict on code" |
| `agents/edna.md:73-75` | "a design gets one review and one fix of its blocking findings" | "a design gets one draft from you; the main session answers the review" |
| `skills/review-and-run/SKILL.md:14-41` | classes A to D and "One re-check at most" | the same definitions worded as the question `Likely?`; the re-check line names code reviews only |
| `skills/dark-factory/SKILL.md:24` | "then the adversary pass [...] Design review = the reviewer in design mode" | pointer to § Design |
| `skills/orchestrate/SKILL.md:26-33` | sends work to `cycle.js` | "`cycle.js` is suspended; follow `playbooks/agent-dispatch.md`" |
| `docs/capabilities/INDEX.md:67-72` | owner order of the shared files | this item goes first in each row it touches |

## Decision rows to add (ids at commit time)

| Decision | Supersedes |
|---|---|
| The design loop is enforced by the commit gate and the dispatch check from one config file; one round per item; a fix-first review may lock once answered and approved | the design half of D60 and D61; D40's exemption of a T1 feature from a design record |
| Size is computed from stated counts and feeds `tier` | adds to D39 |
| One triage scale of three questions | the R/F/H rating; D36's wording of "breaking" |
