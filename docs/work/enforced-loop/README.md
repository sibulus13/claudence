---
id: enforced-loop
type: feature
standard: 3
tier: T2
risk: [contract, enforcement, concurrency, removal]
status: building
baseline: {hash: "sha256:c425e16e91c93a225a03b752d6da01c329679cea7244a7165b0305a85d9116d2", date: "2027-01-02"}
touches: [harness]
layers: {architecture: none, component: none, functional: none, data: none}
created: "2027-01-01"
owner: harness
---
# Enforced loop: code, not prose, decides whether a design may move on

```mermaid
flowchart LR
  C["one config file:<br/>states, moves, rules"] --> D["dispatch check<br/>(guard hook)"]
  C --> G["commit gate"]
  D -->|"one review round;<br/>builder only if locked"| W["agents:<br/>designer, reviewers,<br/>builder"]
  G -->|"record, answers,<br/>approval checked"| S["status: draft, reviewed,<br/>spec-locked, building"]
```

**In one paragraph.** An agent sends a work item through research, questions, one draft, one review round and one owner
approval before anyone builds it. Today that order is prose, and the gate contradicts it: it demands a second design review
after any fix. This item puts the order in one config file, read by the two checks we already run. One judges commits; the
other judges each request to start or resume an agent. Steps 6 to 9 of the loop come later ([Roadmap](#roadmap)).

Detail files: [contracts.md](contracts.md) (schemas, tag, signatures), [rule-sources.md](rule-sources.md) (rule texts, before and
proposed), [evidence/probe.md](evidence/probe.md) (what was checked).

## Purpose

On 2027-01-01 two items got three design reviews each, none was filed, and builders were sent out while both were `draft`.
No code could have refused any of it. The owner wants the loop enforced "so that we can not violate this as our
configuration unless we change the configuration itself", and "pass as much as we can to deterministic code".

## Goals and non-goals

- Goal: a second design round is refused when it is requested, even if the first was never filed.
- Goal: a builder is refused while the item's committed status is below `spec-locked`.
- Goal: a fix-first review can lock without another review, once answered and approved.
- Goal: size, lenses, triage and every move are computed from stated facts.
- Goal: one status list, one triage scale, one text of the loop.
- Non-goal: stopping a deliberate change of the rules. The main session can edit them; the change shows in git.
- Non-goal: judging whether a research file, an answer or a review is any good.
- Non-goal: milestones and progress (`agentic-loop`); ship, deploy and the goal check (`final-gate`).

## Grill answers

The owner's decisions of 2027-01-01, copied from the design brief, which condensed them: the quoted cells are the brief's
wording that the owner said yes to, not his own words. The raw words are in that session's transcript.

| # | Question | Owner's answer | Date |
|---|---|---|---|
| 1 | How is size decided? | "computed from counts stated in the work item, never picked: S = 1 happy path, 1 component, no risk flag; M = 2-3 happy paths or 2 components; L = 4+ happy paths or a contract between services changes; a risk flag moves it up one size. Recomputed once when the spec is drafted." One scale, feeding the tier field | 2027-01-01 |
| 2 | What do small items skip? | "S items run a short loop: no web research, no grill, no owner question round; still at most one design review and one final human review. M and L run the whole loop." | 2027-01-01 |
| 3 | What does the cap count? | "The cap counts ROUNDS, not reviewers." One round is parallel reviewers with one lens each, one merged verdict, triaged once. "No verify review, also not for security. The `live` deployment tier keeps its recorded human approval." | 2027-01-01 |
| 4 | What about a hard blocker after the review? | "fixed by hand in the main session and recorded as a build amendment; never a second design review, never handed to a subagent" | 2027-01-01 |
| 5 | May a fix-first review lock? | "once every blocking finding has a written answer in the spec and the mechanical check passes" | 2027-01-01 |
| 6 | Where does state live? | "in front matter `status`, extending the ONE lifecycle list with a named state `reviewed`"; "Each move is made by a script that checks its condition"; `reviewed` to `spec-locked` needs "blocking findings answered, mechanical check green, owner approval record"; "A builder dispatch is refused below `spec-locked`" | 2027-01-01 |
| 7 | How is it enforced? | "one config file (extend or absorb the lifecycle contract, never a second state list) read by two existing checks"; "fails closed" | 2027-01-01 |
| 8 | Which triage scale? | "the three yes/no questions [...] (likely, high impact, widespread), in one place, replacing the three overlapping scales" | 2027-01-01 |

## What already exists

Searched `docs/work` for this role: found `agentic-loop` (locked, not built), `final-gate` (draft), `review-records` (shipped)
and `spec-gate` (building); extending the last two, because neither of the first two covers the steps before the lock.
Searched `scripts/` and `hooks/` for a dispatch check: none found; extending `hooks/guard.py`.

| Have | Use here |
|---|---|
| Lifecycle file, read by the gate (`scripts/spec_gate.py:69`) | extended into the one config file |
| Content hash that ignores `status` (`scripts/review_record.py:138-145`) | a move never makes a record stale |
| Computed tier (`scripts/spec_v3.py:84-94`) | fed by size |
| Atomic record writer (`scripts/review_record.py:510`) | the pattern for round claims |
| Owner approval fields and the `approve` command (`docs/work/agentic-loop/README.md:62`, `:242`) | built here with the first owner kind; `agentic-loop` M2 adds its kinds |
| Rule for `git commit -n` (`docs/work/final-gate/README.md:72`, its AC-10) | that one rule is built here. `core.hooksPath` and the deploy rules stay in `final-gate` |

## Architecture

```mermaid
flowchart LR
  J["lifecycle file"] -->|"config"| L["loop.py:<br/>pure rules"]
  L -->|"size"| M["loop_move.py:<br/>move rule"]
  R["review_record.py"] -->|"records"| M
  M -->|"reason<br/>or none"| G["spec_gate.py"]
```

```mermaid
flowchart LR
  L["loop.py:<br/>pure rules"] -->|"tag, lenses"| P["loop_dispatch.py:<br/>dispatch rule"]
  T["git: committed<br/>status"] -->|"status"| P
  P -->|"reason or none"| H["guard.py"]
  P -->|"claims"| K["round folder, read by<br/>review_record.py"]
```

| Part | One responsibility |
|---|---|
| `loop.py` | answer a question about the rules from given facts; no git, no files written |
| `loop_move.py` | decide and make a status move |
| `loop_dispatch.py` | decide whether an agent may be sent, and claim its place in the round |
| `review_record.py` | write and read records |
| `spec_gate.py`, `guard.py` | call the above where commits and tool calls arrive |

## Data

Schemas, types and writers are in [contracts.md](contracts.md).

| Shape | Change | Written by |
|---|---|---|
| Lifecycle file (C1) | state `reviewed`, `directEdges`, `loop` block | main session |
| Front matter (C2) | `size` counts, `surfaces` | designer |
| README sections (C3) | `Grill answers`, `Review answers` | main session |
| Design record (C4) | `findings`, `lenses`, `dispatch` | `review_record.py write` |
| Approval record (C4) | new kind `spec-approval` | `review_record.py approve` |
| Dispatch tag (C5) | first line of every brief | the sender |
| Round folder (C6) | one per item, never rewritten | the guard |

## States

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> reviewed: one design record filed
  reviewed --> locked: answered and approved
  locked --> reviewed: spec changed
  locked --> building: builder sent
  building --> shipped: code review
  draft --> killed: verdict block
  reviewed --> killed: dropped
```

`locked` is the status `spec-locked`. Going back to `reviewed` never reopens the round; it only asks for a new approval.

### What each move checks

One function decides, `move_problem`. The move command and the commit gate both call it, so a status typed by hand is judged
the same way.

| Move | Checks |
|---|---|
| `draft` to `reviewed` | exactly one design round on record, its hash equal to the item's, its verdict `pass` or `fix-first`. Its lenses cover the ones this item needs. Sizes M and L: the probe file exists and `Grill answers` has a row |
| `reviewed` to `spec-locked` | the mechanical check passes at `spec-locked`. Every blocking finding has its row in `Review answers`. Sizes M and L: a `spec-approval` for the current hash. Size S: a fresh `pass`, or a fix-first with all answers, or an approval |
| `spec-locked` to `reviewed` | nothing. Counts, flags and tier still may not fall |
| raising a count, flag or tier after the lock | a fresh `spec-approval`, in place of today's fresh design pass (`scripts/spec_gate.py:351-352`) |
| direct `draft` to `spec-locked` | only an item not on the loop: today's rule, a fresh `pass`, or the existing exemption |
| `building`, `shipped` | unchanged |

A record from before this item has no `findings`. If it says fix-first, the lock asks for at least one answer row and an
approval.

## Function flow

```mermaid
sequenceDiagram
  participant S as Session
  participant H as guard.py
  participant P as loop_dispatch.py
  participant T as git and round folder
  S->>H: Agent call with tag
  H->>P: event
  P->>T: committed status, staged hash
  P->>T: claim lens in the round
  P-->>H: none, or the reason
  H-->>S: runs, or refused with the next step
```

The dispatch rule, in order; the first failure refuses:

1. Read the tag from the body's first line.
2. Agent type fits the mode.
3. Item folder exists, except for `design`.
4. Status from `HEAD` of the item's checkout fits the mode. An item not yet committed counts as `draft`. The file on disk is never
   trusted for status.
5. `design`: no round is open and no design record exists.
6. `design-review`: the staged item equals `HEAD` (the draft is committed), the lens is needed, and the staged hash equals the
   open round's. Then claim the lens; the round stores that commit as its restore point. One retry is allowed on the same
   hash, for a reviewer that died.
7. Every allowed dispatch appends one log line: mode, agent type, item, session.

Each refusal says what is allowed next, for example: "refused: the design round of `my-item` already ran on 3f2a91bc. Answer its
findings by hand in `## Review answers`, then run `loop_move.py`."

## Happy path

HP-1, size M or L:

1. The designer drafts the item with its counts. The main session commits it as `draft` and sends one reviewer per lens, in
   parallel. Nobody edits the item until step 2 is done.
2. The main session merges the reports and files one record. `loop_move.py --to reviewed`, then commit.
3. It answers the blocking findings in the spec and asks the owner, naming the item.
4. `review_record.py approve`, then `loop_move.py --to spec-locked`, which also takes the baseline. Commit.
5. The builder is sent, and the guard lets it through.

HP-2, size S: the same with one `holistic` reviewer, and without the probe, the grill and the approval.

## Behaviour

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | size | the count table of contracts C2, each row with and without a flag, plus a small item with 6 criteria | the computed size and tier equal the table; a declared tier below it is refused | any row differs, or a lower tier passes | tests/test_loop.py |
| AC-2 | config | the real lifecycle file; then one with an unknown state in an edge, and one with no `loop` block; both front matter schemas | the schemas accept exactly the file's states and hold no list of their own; each broken file is refused naming the key | a second list exists, or a broken file is read as a default | tests/test_loop.py |
| AC-3 | triage | every combination of the three answers | the result equals the C1 table, `severe` and narrow included | a likely leak does not block, or an unlikely finding does | tests/test_loop.py |
| AC-4 | move to reviewed | an M item: no record; a record for other content; verdict `block`; a missing needed lens; no probe file; no grill row; then all present. An S item with only its record | each gap is refused by name, both by the command and at commit after a hand edit; the complete M and the S move | a gap passes, or the two callers disagree | tests/test_loop_move.py |
| AC-5 | move to locked | a reviewed M item whose review said fix-first: a blocking finding without an answer; an answer for an unknown finding; no approval; an approval for older content; then complete. A count raised after the lock, without and with a new approval | each gap is refused by name; the complete one locks with no second review; the raise lands only with the new approval | a second review is needed anywhere, or an unanswered finding locks | tests/test_loop_move.py |
| AC-6 | design record | with round `h1` open: a second design record; a verify of a design record; the mislabelled fixture on content `h3`; a verdict that contradicts the computed triage; then a correct report. No round open: a correct report | the first four are refused, the mislabelled one naming `h1`; the correct one is filed as `logged`, and the last as `unlogged` | a second round is filed under any kind | tests/test_review_records.py |
| AC-7 | approval | `approve` with words found in the transcript fixture as typed, queued and dialog answers; words only an agent wrote; a question without the item id; a missing field; a missing transcript | the first three are filed with `words_checked: true`; each other is refused by name | an approval is filed on words the owner did not send | tests/test_review_records.py |
| AC-8 | tag | every mode against every status and the three personas; every look-alike of C5; an untagged reviewer; a general agent whose body names an item; a research dispatch | exactly the C1 table is allowed; every other is refused naming the fault and the next step | a look-alike passes or a research dispatch is refused | tests/test_loop_dispatch.py |
| AC-9 | one round | a round opened and nothing filed, then: the same lens on changed content; another lens on changed content; the same lens again on the same content, twice; the same item from a second worktree; two processes claiming one lens at once; a `design` dispatch | only the first repeat on the same content is allowed; of the two processes one takes the first place and the other the retry; the worktree shares the count | any dispatch on changed content is allowed | tests/test_loop_dispatch.py |
| AC-10 | regression | the real sequence of 2027-01-01 (fixture `dispatch-three-reviews.json`), as sent and again with correct tags, through the real guard process against temp repos | as sent, every `Agent` call is refused for the missing tag; with tags, the designer's launch and the first review run, and the fix message, both later reviews, the decision message and both builders are refused (the two messages by their receiver's launch record, not by a tag) | a second review or a builder on `draft` runs | tests/test_loop_e2e.py |
| AC-11 | fails closed | `guard.py --dispatch` with malformed input, an unreadable config, a git call past its limit, an unwritable round folder; the real `settings.json`; the switch `from` set to null | each failure refuses and names itself; the settings entry covers the three tools with `onFailure` `block` and a timeout; with null, the same events are logged as would-refuse and allowed | a failure lets a dispatch through, or breaks the shell tools | tests/test_loop_dispatch.py |
| AC-12 | protection | subagent writes, by edit tool and shell, to `contracts/`, `scripts/`, `skills/`, `playbooks/` of the live folder; look-alikes: running a script there with its output sent elsewhere, reading, the same paths in a worktree. `git commit -n` and `-anm`; look-alikes `git merge -n`, `git log -n 5`, `git commit -m "-n"` | the writes and both commits are refused; every look-alike runs | a subagent edits the gate, or a reviewer cannot run `spec_check.py` | tests/test_guard.py |
| AC-13 | arrival, compatibility | the moves of AC-4 and AC-5 arriving by commit, amend, squash, merge and a first commit that imports a locked item; every work item on disk, judged before and after | every channel the gate sees applies the same rule; no existing item's result changes, except that a fix-first record may now lock | a channel skips a check, or an old item is newly refused | tests/test_spec_gate_lifecycle.py |
| AC-14 | install, readers | `install_fleet_hooks.py --check` on a temp root: a repo with items and no hook, one with a hook, a worktree whose branch lacks the config; the status lists of Catwalk and factory | the first and third are listed and the exit code is 1; a source commit without a work item is refused after the install; both readers know `reviewed` | a repo with items is silently skipped, or a reader rejects a `reviewed` item | tests/test_install_fleet_hooks.py |
| AC-15 | happy path, rule texts | a temp repo with the real hooks: an M item from draft to an allowed builder dispatch with a fix-first review, and an S item the same way; the texts listed in `rule-sources.md` | both reach `building` with one round each; every old sentence is gone and each file points to the one home | a step needs a hand edit of the status, or two texts disagree | tests/test_loop_e2e.py |

## Definition of done

Each test is seen red first for the reason given, then green.

| Level | Criteria | Red first because |
|---|---|---|
| Unit | AC-1, AC-2, AC-3 | `loop.py` does not exist; the schemas hold their own lists |
| Integration | AC-4, AC-5, AC-6, AC-7, AC-13 | `reviewed` is not a state; a fix-first record never locks; a second record is accepted; there is no `approve` |
| Integration | AC-8, AC-9, AC-11, AC-12, AC-14 | the guard ignores the three tools, the four folders and `-n`; the installer has no `--check` |
| End to end | AC-10, AC-15 | today's sequence runs unhindered; the loop has no scripted path |

Also done only when:

1. The full suite is green. Tests that pin the old rule change on purpose: `tests/test_review_records.py:651`,
   and the cases in `tests/test_spec_v3.py` and `tests/test_spec_gate_review.py` that expect a raise to need a design record.
2. A live run on the installed Claude Code shows one real refusal for each of `Agent` and `SendMessage`, and one real allow.
3. The pilot below ran on one real item, and the owner approved switching it on.

## Tracks

```mermaid
flowchart LR
  F["F: contracts<br/>and loop.py"] --> A["A: gate<br/>and records"]
  F --> B["B: dispatch<br/>check"]
  F --> R["R: readers in<br/>other repos"]
  A --> P["P: pilot,<br/>then switch on"]
  B --> P
  R --> P
  P --> I["I: install in<br/>every repo"]
```

| Track | Size | Owns | Demo | Needs |
|---|---|---|---|---|
| F contract freeze | S | `contracts/*`, `scripts/loop.py`, `scripts/work_item_schema.py`, `tests/test_loop.py` | the size, lenses and triage of three real items, printed | owner approval of this spec. Both direct pairs stay in `edges` until track A merges; exit is the full suite green, not only the contract tests |
| A gate and records | M | `scripts/loop_move.py`, `scripts/review_record.py`, `scripts/spec_gate.py`, `scripts/spec_v3.py`, `scripts/spec_check.py`, their tests | a fix-first item locks in a temp repo | F |
| B dispatch check | M | `hooks/guard.py`, `scripts/loop_dispatch.py`, the `settings.json` entry, `tests/test_guard.py`, `tests/test_loop_dispatch.py` | today's sequence replayed, refused at the second review | F. First step: a live probe that the three tools reach the hook |
| R readers | S | the status lists in Catwalk and factory, in their repos; `hooks/session_context.py` | a `reviewed` item shows in Catwalk | F. Merged before any item is `reviewed` |
| P pilot and switch | S | `tests/test_loop_e2e.py`, the rule texts, `loop.from` | one real item from draft to builder, in log-only mode, then switched on | A, B, R |
| I install | S | `scripts/install_fleet_hooks.py`, one config commit per repo and per live worktree branch | `--check` exits 0 | P; `cashcow` last |

A, B and R share no file, so they run at once. Subagents build in a worktree; the main session merges, because the live
folders are protected. While `loop.from` is null, the dispatch check and the one-record rule only log. Two rules bind as
soon as they merge: the protected folders and `git commit -n`.

## Roadmap

| Step | What | Size | Gate to pass |
|---|---|---|---|
| 0 | Bootstrap, only if this item's own review says fix-first (see [Where decisions meet the code](#where-decisions-meet-the-code)) | S | owner's answer |
| 1 | Track F | S | full suite green |
| 2 | Tracks A, B, R | M | live probe passes, else stop and return to the owner |
| 3 | Track P | S | the owner approves the pilot |
| 4 | Track I | S | `--check` exits 0 |

**Critical path:** F, B's probe, A, P. **Known blocker, mostly answered in review:** `Agent` and `SendMessage` reach the hook on the
installed 2.1.358 (reviewer's isolated run, main thread only). Still open for B's probe: `Workflow`, and the hook as seen from inside a subagent. **Review date:** 2027-02-01, or after 10 items on the
loop: count the refusals, the false ones, and blockers found after the one round.

**Second round, not specified here:**

| Loop step | Where it goes |
|---|---|
| 6 decompose at seams, file ownership | `agentic-loop` M1 and M2 (milestones, `Owns`) |
| 7 tests per seam, red first | `agentic-loop` M2 (outer test per milestone) |
| 8 browser check, code review tied to the code | `final-gate`, and `gate-ci` for the code's freshness |
| 9 final human review, for S too | `final-gate` (`final-approval`) |

`agentic-loop`, `final-gate` and `project-manifest` touch the same files. This item goes first; `docs/capabilities/INDEX.md`
gets that order ([rule-sources.md](rule-sources.md)).

## Migration

No file is rewritten in bulk. An item meets the new rules when it next moves.

| Items (report's count) | What happens |
|---|---|
| 35 `draft` | created before `loop.from`, so the direct lock stays open to a draft with no design record yet: it gets its one review (lens `holistic` when it has no counts). A draft whose reviews are used up or stale (`owner-gate`, `ea-consolidation` in `cortex`) locks with answer rows plus one owner approval on the current hash, never a new review. The cap and the builder rule apply to all |
| 22 `spec-locked` | builders are allowed. A raise after the lock now needs an approval, not a review |
| 50 `building`, 38 `shipped` | nothing changes. Research and experiment items keep their ship rule: the cap counts design records filed while the item is `draft`; their result review at ship is not a design round (answer B5) |
| 5 `built`, all in `foreman` | set by hand to the true status: `shipped` if a passing code review is on record, else `building`. Until then a builder is refused |
| 2 `findings-ready`, 1 `backlog` | invalid too, found in this draft; the same treatment |
| `external-jobs-m1`, `jobs-overview` | already being built as `draft`, their reviews unfiled and their content changed, so no honest record can be written. Set the true status with a note in the item before the gate reaches their repos |

My own count on 2027-01-01 differs, because worktrees are counted differently: draft 38, spec-locked 17, building 57, shipped 33.

## Where decisions meet the code

Settled decisions that the code, or another decision, contradicts. Nothing here is worked around silently.

| # | Conflict | Consequence |
|---|---|---|
| 1 | This item cannot use its own rule. If its one review says fix-first, today's gate refuses its lock (`scripts/review_record.py:342`), and a second review is forbidden | owner question 1 |
| 2 | Decision 6 asks every lock for an owner approval; decision 2 spares S items the owner's questions and leaves them one final review | read as: S needs no approval at the lock. Owner question 2 |
| 3 | Decision 6 has one way out of `draft`, filing a review; decision 2 says "at most one" review for S | read as: S features get exactly one. Unflagged bugfixes keep their exemption |
| 4 | "The ONE lifecycle list" is five lists today, two of them in other repos (`contracts/work-item.v2.json:16`, `contracts/work-item.v3.json:36`) | tracks F and R. This is why `service_contract` is true here |
| 5 | The existing tier rule also counts criteria (more than 5 is T2); decision 1 does not | kept as a raise only: more than 5 criteria is at least M |
| 6 | A raise after the lock needs a new design pass today (`scripts/spec_gate.py:351-352`) | replaced by an approval, or the cap would block it forever |
| 7 | "Fails closed" cannot go on the guard's existing entry: a broken guard would then block the tools needed to repair it | a second entry, for the three dispatch tools only |
| 8 | No hook can prove who typed a message | the words are looked up in the transcript, whose format is internal to Claude Code. If it changes, `approve` refuses |
| 9 | The cap is per machine until the record is filed | accepted: the round folder is local |
| 10 | The standard allows no layer files for a v3 item (`scripts/spec_v3.py:229-231`), and refuses the new `size` key until this is built | detail sits in two extra files, covered by the item's hash; this item's counts are in the next section |

## Size of this item

Happy paths 2, components 4 (gate, dispatch check, records, installer), contract between services changes: yes (Catwalk and
factory read the status list). That is **L**; the flags cannot raise it further. Tier T2. Surfaces: none, so the
lenses are `adversarial` and `security`.

## Defaults

Chosen here, not by the owner. All approved with the spec.

| Choice | Default | Why | Reversible by |
|---|---|---|---|
| Size to tier | S is T1; M and L are T2 | M and L run the same loop, so two enforced values are enough | config |
| 3 or more components | M | the decision names only 2 | config |
| Size L with a flag | stays L | there is no larger size | config |
| Spec size check | happy paths and components are stated, not cross-checked | no cheap honest check exists yet | To consider |
| Lens choice | a front matter list `surfaces` | code cannot tell a page from a service | schema |
| Retry | one per lens, on the same content only | a reviewer that dies would otherwise block the item | config |
| What makes a round | one staged content hash | any changed content is by definition a second round | code |
| Item in the tag | absolute folder, on the body's first line | the same id exists in several repos; `SendMessage` has no description field | config and parser |
| Several items in one dispatch | refused; send one each | a count needs one item | parser |
| `Workflow` | may not carry a review or a build | no real call to design from: 0 in the 40 newest transcripts | config |
| The pre-draft adversary pass | dropped; it is a lens of the one round | decision 3 names it there, and two passes would be two rounds | rule text |
| Who answers the review | the main session | decision 6 refuses the designer once the round has run | config |
| "No verify" | design only; code keeps its verify (D68) | the decisions are about design | rule text |
| Impact has three values | low, high, severe | the report's table treats leaks and loss separately | config |
| Verdict `block` | the item can only be killed; a new item starts over | a wrong approach is not fixed by answers | config |
| Unflagged bugfix, and v2 items | not on the loop; the cap and the builder rule still apply | they have no counts | config |
| Switch | `loop.from` null logs only; a date enforces | a change the owner will meet ships switched off | config |
| File name | the lifecycle file keeps its name and version | additive; every reader cites that path | rename |
| Protected folders | for subagents only, as with today's governance paths | admin-level locking waits, as the owner accepted | guard |
| "Active repo" | any repo that has `docs/work/` | needs no list to maintain | installer |

Accepted by the owner already, logged as `assumed`: chat words recorded by an agent count when the question named the item (D56);
the gate goes into every active repo, `cashcow` last; "no accidental breach, always a trace" before any admin-level lock.

## Contracts

| Name | Version | Schema | Fixtures |
|---|---|---|---|
| lifecycle and loop config | v1, additive | `contracts/work-item.lifecycle.v1.json` | `contracts/fixtures/loop/lifecycle-*.json` |
| v3 front matter | v1, additive | `contracts/work-item.v3.json` | the count table of C2 |
| review record | v1, additive | `contracts/review-record.v1.json` | `contracts/fixtures/loop/record-*.md` |
| dispatch tag and events | v1 | [contracts.md](contracts.md) C5 | `contracts/fixtures/loop/event-*.json`, `dispatch-three-reviews.json` |

## Outcomes

| Dimension | Level | Row or n/a reason | AC |
|---|---|---|---|
| success | L3 | an M item and an S item go from draft to a builder with one round each | AC-15 |
| invalid input | L3 | a malformed tag, look-alike or untagged dispatch is refused with the next step | AC-8 |
| dependency fails | L3 | an unreadable config, git or round folder refuses by name | AC-11 |
| timeout | L3 | a git call past its limit refuses inside the hook's 15 seconds | AC-11 |
| crash mid-step | L3 | a reviewer that dies leaves a claim; one retry on the same content is allowed | AC-9 |
| concurrent actor | L3 | two hooks claiming one lens at once cannot both take the first place | AC-9 |
| duplicate or replay | L3 | a second design record is refused under any kind; an approval for older content does not count | AC-6 |
| arrival channel | L3 | commit, amend, squash, merge and import meet one move rule; `Agent`, `SendMessage` and `Workflow` one dispatch rule | AC-13 |
| performance or cost | L1 | one local hook run per dispatch, which is rare beside the agent it starts | - |
| security | L3 | a subagent cannot edit the gate, its config or its texts, and `commit -n` is refused | AC-12 |
| data and compatibility | L3 | every existing item and record is judged as before, except that a fix-first may lock; other readers know the new state | AC-13 |
| operability | L3 | the switch logs without refusing, and repos without the gate are listed | AC-11 |

## Approach

| Option | Verdict |
|---|---|
| Scripts only | cannot see a review nobody files |
| Dispatch hook only | cannot judge a commit or an approval |
| One driver skill | blocks nothing when it is not called |
| **One config, both existing checks** | **chosen** (owner decision 7): the only option that refuses today's sequence |

Full comparison and sources: `D:/repo/docs/reports/2027-01-01-enforced-design-loop-research.md` § C.

## Assumptions

Intent readings for the owner to confirm: rows marked `intent`.

| Assumption | Observed | If violated |
|---|---|---|
| (assumed, intent) I read "S has no owner question round" as no approval record at the lock | `docs/DECISIONS.md:49` | flag: owner question 2; one config value turns it on |
| (assumed, intent) I read "S = one holistic reviewer" as exactly one review for an S feature, where a T1 item has none today | `docs/DECISIONS.md:49` | flag: a config value and the direct edge bring the old exemption back |
| (assumed, intent) I read "adversarial always" as moving the adversary pass into the round, not adding to one before the draft | `playbooks/agent-dispatch.md:31-34` | flag: a pre-draft pass needs its own mode in the config |
| (assumed, technical) `Agent`, `SendMessage` and `Workflow` calls reach a `PreToolUse` hook with their input | `hooks/guard.py:658-667` | refuse: track B stops at its first step and the gap goes to the owner |
| (derived, technical) A hook entry with `onFailure` `block` refuses the call when the hook crashes or times out (docs read 2027-01-01) | `docs/work/enforced-loop/evidence/probe.md:22` | refuse: the hook must then return the denial itself, and AC-11 tests that path |
| (derived, technical) The transcript marks the owner's messages as typed or queued | `docs/work/enforced-loop/evidence/probe.md:35` | refuse: `approve` finds no words and files nothing; the owner can use the `!` channel |
| (derived, technical) The committed status is trustworthy because the gate judged its move | `scripts/spec_gate.py:309-343` | flag: in a repo without the gate a hand-set status passes until track I; `--check` lists such repos |
| (derived, technical) An agent's claim in the tag can be false | `playbooks/agent-dispatch.md:11` | flag: the log keeps mode, item and session; the aim is no accident and always a trace |

**Taste rows applied** (`D:/repo/docs/TASTE.md`, private, named by line only): `:34`, `:42`, `:53`, `:64`, `:68`, `:75`, `:147`,
`:159`, `:160`, `:161`, `:162`, `:163`, `:164`, `:167`, `:177`, `:179`. One is bent: `:161` has the designer fix blocking findings;
decision 6 gives that to the main session.

## Owner answers

Given in the design session on 2027-01-01 (local time), after the review answers were written.

| Question | Answer | Time |
|---|---|---|
| 1 Bootstrap | "For decision 2, yes.": the smallest lock-rule fix lands first, as a build amendment on `spec-gate` | 20:11 |
| 2 Small items | S items lock without an approval record (option A of three put to him), with a one-line notice per S item added when the final human review is built. Read from his "Yes" to a reply that recommended exactly that; the reading is the main session's | 20:13 |
| Whole spec | "Yes", to the reply that summarized this spec and asked for approval. No approval record exists yet, because `approve` is built by this item; this row stands in for it | 20:13 |

The questions as they were put:

1. **Bootstrap.** If this item's own review says fix-first, may the smallest lock-rule fix land first? It would be a build amendment
   on `spec-gate`, which is `building`: a fix-first record plus a filled `Review answers` section may lock. Recommended: yes.
   Otherwise this item can only lock on a clean first review.
2. **Small items.** Do S items lock without your approval? Recommended: yes, as decision 2 reads. Until step 9 is built nobody
   asks you about an S item at all, because the final review does not exist in code yet.

## Review answers

The one design round (record `reviews/2027-01-02-design-2ed9f166.md`, lenses adversarial and security, verdict fix-first)
found six blocking findings. Each answer below is binding. Where `contracts.md` or a line above still says otherwise, the
answer wins, and track F folds it into the contract before the freeze. Written by the main session, by hand.

| Finding | Answer |
|---|---|
| B1 wildcard modes | `research` is refused for `edna`, `bob` and `reviewer`. `none` is refused for every agent type when the body names a work item folder. A `SendMessage` takes its mode and item from the receiving agent's launch record, and is judged as that mode. Every allowed dispatch appends one log line (rule 7 of the dispatch rule); AC-8 asserts the line. AC-10 states the remaining limit: a message that names no item to an agent launched with no item is not judged |
| B2 approval replay | `approve` files only when: the question contains the item id and the first 8 characters of the staged hash; the question appears in the transcript before the owner's message; that message's id is not used by another approval. For a dialog only the `answers` field counts; pasted content never counts. Channel `!` needs its matching shell-input entry; channel `telefi` is refused until it can be checked; `--session` must be the running session. AC-7 adds: replayed words on changed content, a question never asked, a "no" answer, a switched channel |
| B3 round wedge | The draft is committed before the round (HP-1 step 1, dispatch rule 6). The round stores that commit. `write` accepts a report whose hash equals the open round's and files it at that hash; `draft` to `reviewed` compares the record with the round, not with the current text (the approval, or for S the answer rows, cover the current text). A launch that fails before the agent starts gives its claim back. One repair command, `loop_move.py --void-round --reason`, writes a committed record and is the only way to reopen a round; deleting the round folder is refused for subagents and logged as a config difference for the main session. AC-9 adds the drift case and the void |
| B4 stranded drafts | An item with no counts, and every v2 item, needs the one lens `holistic`. A draft whose design records are stale or several locks through `reviewed` with answer rows plus one owner approval on the current hash. Migration row corrected. AC-13 adds the two real shapes (`owner-gate`, `ea-consolidation`) |
| B5 research and experiment ship | The cap counts design-class records filed while the item is `draft`. The result review that ships a research or experiment item is filed after the lock and is not a design round; at most one, by the same counter keyed on `building`. AC-6 adds: a second design record on a `building` experiment is filed once and refused twice |
| B6 contract before reader | Track F keeps `draft` to `spec-locked` and `spec-locked` to `draft` in `edges`; track A moves them to `directEdges` in the same change that teaches the gate to read them. Track F exits on the full suite, which runs today's gate against the new file |

## To consider

| Item | Kind |
|---|---|
| Keep each reviewer's raw report, or its hash, with the record, and require a reason when a triage answer is changed; one text says who answers the three questions (review N1) | build amendment |
| Fixtures from the 2027-01-01 sequence: replace brief bodies with an invented tag and drop `cwd`, `session_id` and `transcript_path`, before the first commit (N2) | build amendment, track F |
| Both checks compare the config on disk with `HEAD`; on a difference, log it and refuse dispatch (N3) | build amendment |
| AC-12 names the shell forms today's pattern misses, and protects `git-hooks/`, `state/loop/` and each repo's `.pre-commit-config.yaml` from subagents (N4) | build amendment |
| `guard.py` imports the loop modules only inside the `--dispatch` branch; test with a broken module (N5) | build amendment |
| Deny `SKIP=spec-gate git commit` and `git -c core.hooksPath=...` beside `-n`, or have `--check` list moves with no record (N6) | build amendment |
| Compare the `LENSES:` line with the round's claims; `write` refuses a report missing a needed lens; say whether a feature may move on an `unlogged` record (N7) | build amendment |
| Approval records in a public repo: show the text before filing, allow the shortest matching sentence (N8) | build amendment |
| Refuse `approve` and `write` from a subagent (N9) | build amendment |
| `claude -p` from a shell starts an agent the hook never sees (N10) | roadmap |
| Size S: a `pass` made stale by To consider rows should lock as easily as an answered fix-first (N11) | build amendment |
| `approve` refuses until the `spec-locked` check passes, so the owner is asked once (N12) | build amendment |
| Relock skips a baseline that exists; test `spec-locked` to `reviewed` to `spec-locked` (N13) | build amendment |
| A raise while `reviewed`, and a 6th criterion during a build, are undefined (N14) | build amendment |
| Off-loop items fail a squash or import through the direct edge (N15) | build amendment |
| The pilot uses a temporary config with a date set, or it proves no refusal (N16) | build amendment |
| Rule texts missing from `rule-sources.md`: `GLOSSARY.md:37`, `WORK-ITEM-STANDARD.md:563` and `:194`, `CYCLE.md:18`; "Track C" does not exist (N17) | build amendment |
| A count understated on purpose lowers the size. Tie `happy_paths` to labelled criteria once real items show it happens | roadmap |
| `created` can be dated back to avoid the loop; git shows it | roadmap |
| Research freshness: a dated link in the probe, not only a file | roadmap |
| A clone, rather than a worktree, starts its own count until the record is committed | build amendment |
| Scheduled agents that load only project settings may not run a user-level hook | build amendment: check in track I |
| Two people rate 20 filed findings with the three questions; reword them if more than 3 differ (the report's test) | build amendment, before the switch |
| A session already open when the switch turns on keeps its old brief habits; the refusal text teaches the tag | build amendment |
| Cap on code reviews by the same mechanism | roadmap, with steps 6 to 9 |

## Probe

[What was checked for this draft](evidence/probe.md), with the research report it starts from.

## Build amendments

Rows of track F. "C1" to "C9" are sections of [contracts.md](contracts.md); tests are in `tests/test_loop.py` unless named.

| Stage | Change or discovery | Why (what exposed it) | Test |
|---|---|---|---|
| implement | C1, C5, C6: `research` refuses the three personas (`exceptAgents`), `none` is refused for any agent whose body names an item, a `SendMessage` is judged by its receiver's launch record and needs no tag, and a dispatch log is defined | review answer B1 | AC-8, AC-10 (track B) |
| implement | C4: an approval's question holds the item id and 8 characters of the hash and precedes the owner's message; new key `message_id`, used once; `words_checked` is always true; `telefi` is not a channel yet; `--session` must be the running one | review answer B2 | `test_a_record_may_not_borrow_or_weaken_the_keys_of_its_kind`; AC-7 (track A) |
| implement | C3, C4, C6, C7: `round.json` stores `commit`; `write` files at the open round's hash; `draft` to `reviewed` compares with the round; a failed launch returns its claim; `--void-round` files a record of the new kind `round-void` (my choice: verdict `block`, so nothing reads it as a pass) | review answer B3 names the record, not its shape | `test_the_record_fixtures_against_the_record_schema`; AC-9 (track B) |
| implement | C1, C3: lens key `uncounted` gives `holistic` to an item with no counts; the stale-draft route is written down | review answer B4 | `test_the_lenses_a_size_needs`; AC-13 (track A) |
| implement | C1, C4: `review.result` allows one result review of a research or experiment item at `building`, sent with mode `code-review`; a design record stores `item_status`, which the caps count by | review answer B5; the record held nothing that says when it was filed | `test_ac2_any_other_fault_is_refused_by_its_key_and_never_read_as_a_default`; AC-6 (track A) |
| implement | C1: until track A, both direct pairs stay in `edges` and `directEdges` is empty | review answer B6 | `test_ac2_todays_gate_allows_exactly_the_moves_it_allowed_before` |
| implement | C1: the four moves into or out of `reviewed` also wait for track A; the target file is `lifecycle-valid.json` | today's gate lets any edge but a lock or ship pass without a record, so `draft` to `reviewed` would have been open and unchecked | `test_ac2_todays_gate_allows_exactly_the_moves_it_allowed_before` |
| implement | C1: size S locks without an approval record | owner answer 2 | none: `steps.S.approval` was already false; AC-5 (track A) |
| implement | C9: the dispatch fixture holds invented bodies and paths and none of `cwd`, `session_id`, `transcript_path`; the event fixtures stay with track B, which captures them | To consider N2 | `test_the_dispatch_fixture_carries_no_private_field_and_only_tags_that_parse` |
| implement | Discovery: the half of AC-1 that refuses a declared tier below the counts cannot be built in track F. The one tier rule is `spec_v3.computed_tier`, in a file track A owns. Its test exists as a strict xfail; track A feeds the counts in and removes the mark | the Tracks table against AC-1 | `test_ac1_a_declared_tier_below_the_counts_is_refused` |
| implement | Discovery: the record kinds stay listed in `review-record.v1.json` alone; the lifecycle file has no kind list to take them from. The three impacts and results are spelled there and in `loop.py`, pinned together. The old test that pinned three kinds now pins five | AC-2 names the two front matter schemas only; the full suite failed on the old pin | `test_ac13_the_kinds_come_from_the_contract_too` in `tests/test_review_records.py`, `test_the_triage_words_of_a_record_are_the_words_of_the_rules` |
| implement | Discovery: AC-4 to AC-15 are cited by strict xfail placeholders, so CK-20 does not prove them. Each fails the suite once the thing it names exists | CK-20 reads the citation, not the test | none: no behaviour changed |
| review | C5, C6: a `SendMessage` is joined to its receiver's launch by `to` = agent id, `subagents/agent-<to>.meta.json` (`toolUseId`), and a new `tool_use_id` key on the dispatch log. A `to` with no meta file (a named session) is not judged | track F code review, finding 3: the launch record had no key. Checked on 226 real calls: 222 matched a meta file, the 4 others were named sessions | AC-8, AC-10 (track B) |
| review | C9, AC-10: in the dispatch fixture a `SendMessage` carries no tag and the designer's launch comes first, so the two messages are refused by the launch record | track F code review, finding 4: the fixture contradicted answer B1 | `test_the_dispatch_fixture_carries_no_private_field_and_only_tags_that_parse` (shape); AC-10 (track B) |
| review | Gate effect until track A lands: a v3 item may carry `size` and `surfaces`, and they are accepted and ignored. Designers do not write them before track A | track F code review, finding 1 | AC-1 second half (track A) |
| review | For track A: `write` refuses the kinds `spec-approval` and `round-void` (each has its own command); a void cannot reopen a round whose design record is committed; `item_status` is the status committed at `HEAD`; a research or experiment item whose one result review said fix-first ships on answers, as a lock does | track F code review, findings 2 and 7, and its notes on C4 | AC-6 (track A) |
| review | For track P: one test fails while a `shipped` item still holds a test marked "placeholder, not the criterion's test"; one assertion pins the live `loop` block to `lifecycle-valid.json` apart from `from` | track F code review, findings 5 and 6 | AC-15 (track P) |
| implement | Discovery: `Agent`, `SendMessage` and `Workflow` reach the hook from the main thread, and the first two from inside a subagent, which has no `Workflow` tool. No gap; the known blocker is closed | track B's live probe ([probe](evidence/track-b/probe.md)) | `test_the_captured_events_are_read_as_claude_code_sends_them` |
| implement | C6: an attempt file also holds `tool_use_id` and `transcript`. A claim is given back by not counting it: its launch has an error result in that transcript and no agent meta file. No file is deleted, so numbers can pass 2 | the contract names no trace of a failed launch; deleting a claim lets two hooks take one place | `test_ac9_a_launch_that_never_started_gives_its_place_back`, `test_ac9_a_launch_from_a_subagent_is_looked_up_in_that_subagents_transcript` |
| implement | C6: the folder's hash is the first 8 characters of sha256 over the resolved common directory in `os.path.normcase` form. `loop_dispatch.round_folder(common_dir, item_id)` is its one home. `round.json` holds the directory itself in `common_dir`, by which track A finds the round | the contract says hash, not of which spelling; two readings would give two folders | `test_ac9_a_second_worktree_shares_the_count` |
| implement | C5: the agent type is compared without letter case, and the item folder by the spelling git holds | the probe: Claude Code starts `General-Purpose`; Windows opens `My-Item` and `my-item.` as `my-item` | `test_ac8_a_persona_without_a_tag_is_refused_however_its_name_is_written`, `test_ac8_the_item_is_one_folder_however_its_path_is_written` |
| implement | C5: a message to a `design-review` reviewer takes no place in the round, and goes only while the item still has the round's content. A message that is not judged is logged with `mode` null | C5 says judged as that mode, not whether it claims | `test_ac8_a_message_is_judged_as_its_receivers_mode` |
| implement | C5: `docs/work/<name>.md` in a body is a file, not an item | `docs/work/INDEX.md` would have needed a tag | `test_ac8_another_agent_needs_a_tag_only_when_its_body_names_an_item` |
| implement | C6: places are claimed in log-only mode too, so a round opened before the switch counts after it. An unreadable config or a broken loop module still refuses in that mode, because the switch cannot be read | without claims a second review could not be logged as `would-refuse` | `test_ac11_switched_off_the_same_events_are_logged_and_allowed`, `test_ac11_switched_off_no_failure_refuses` |
| implement | AC-12: protected are `contracts/`, `scripts/`, `skills/`, `playbooks/`, `git-hooks/` and `state/loop/` of the folder the guard runs from. Shell writes are judged by the path each command writes (To consider N4). A path the guard cannot tell is allowed and noted in `logs/guard.log`. Known limits: a script that writes when run, a computed path in inline code, `eval`, `tar`, `curl -o` | 44,700 real shell commands of this machine, judged by the old and the new guard: 17 verdicts change, 13 real writes to a protected folder and 4 real bypasses, no false refusal. Four false refusals of a first version are now tests | `tests/test_guard.py`: `test_ac12_*` |
| implement | AC-12: `SKIP=` is refused before `git commit` and `git merge`, `-c core.hooksPath` before any git command (To consider N6) | the gate also runs on a merge commit | `tests/test_guard.py`: `test_ac12_a_commit_that_skips_the_gate_is_denied_for_everyone` |
| implement | Discovery: AC-10's placeholder tripped, as expected, when `loop_dispatch.py` appeared. It now only says the replay is not written | the placeholder asserted that file | `test_ac10_the_sequence_of_2027_01_01_is_refused` (track P) |
| implement | To consider: with a date set, a refusal is not logged (C6 has only `allowed` and `would-refuse`), so the count at the review date must come from the transcripts | the roadmap's review counts refusals | none: not built |
| implement | To consider: if the only launch of a round fails and the draft then changes, the round stays open on the old content and needs `--void-round`. `review.rounds` above 1 is not supported by the round folder | `round.json` is never rewritten | none: not built |
