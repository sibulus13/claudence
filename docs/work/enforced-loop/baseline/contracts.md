# Enforced loop: the contracts

```mermaid
flowchart LR
  C["C1 lifecycle file"] -->|"rules"| G["commit gate"]
  F["C2, C3 README:<br/>counts, answers"] -->|"facts"| G
  R["C4 records"] -->|"facts"| G
  C -->|"rules"| D["dispatch check"]
  B["C5 tag in the brief"] -->|"mode, item"| D
  D -->|"claims"| K["C6 round folder"]
```

These are frozen first (track F in the [README](README.md#tracks)). Nothing here exists yet. JSON is the proposed content;
behaviour is given as tables and signatures, never as code.

## C1. The one config file

`contracts/work-item.lifecycle.v1.json`, extended in place. Writer: the main session, by commit. Readers:
`scripts/loop.py` (the only parser), and through it the commit gate, the checker and the dispatch check.

```json
{
  "version": 1,
  "initial": "draft",
  "states": ["draft", "reviewed", "spec-locked", "building", "shipped", "killed", "promoted"],
  "edges": [
    ["draft", "reviewed"], ["reviewed", "spec-locked"], ["spec-locked", "reviewed"],
    ["spec-locked", "building"], ["building", "shipped"],
    ["draft", "killed"], ["reviewed", "killed"], ["spec-locked", "killed"], ["building", "killed"], ["shipped", "killed"]
  ],
  "typeEdges": {
    "experiment": [["draft", "promoted"], ["spec-locked", "promoted"], ["building", "promoted"], ["shipped", "promoted"]]
  },
  "directEdges": [["draft", "spec-locked"], ["spec-locked", "draft"]],
  "loop": {
    "from": null,
    "size": {
      "M": {"happy_paths": 2, "components": 2},
      "L": {"happy_paths": 4, "service_contract": true},
      "flagRaises": 1,
      "smallMaxAcs": 5
    },
    "tier": {"S": "T1", "M": "T2", "L": "T2"},
    "steps": {
      "S": {"research": false, "grill": false, "approval": false},
      "M": {"research": true, "grill": true, "approval": true},
      "L": {"research": true, "grill": true, "approval": true}
    },
    "review": {
      "rounds": 1,
      "retriesPerLens": 1,
      "lenses": {
        "holistic": {"sizes": ["S"]},
        "adversarial": {"sizes": ["M", "L"]},
        "security": {"sizes": ["M", "L"], "anyRisk": true},
        "ux": {"sizes": ["M", "L"], "surfaces": ["page", "message"]},
        "scalability": {"sizes": ["M", "L"], "surfaces": ["service", "scheduled-job"]}
      }
    },
    "triage": [
      {"likely": true, "impact": ["severe"], "result": "blocks"},
      {"likely": true, "impact": ["high"], "widespread": true, "result": "blocks"},
      {"likely": true, "result": "amendment"},
      {"result": "backlog"}
    ],
    "dispatch": {
      "tools": {"Agent": "prompt", "SendMessage": "message", "Workflow": null},
      "modes": {
        "design": {"agents": ["edna"], "statuses": ["draft"], "beforeRound": true},
        "design-review": {"agents": ["reviewer"], "statuses": ["draft"], "lens": true},
        "build": {"agents": ["bob"], "statuses": ["spec-locked", "building"]},
        "code-review": {"agents": ["reviewer"], "statuses": ["building", "shipped"]},
        "decision": {"agents": ["edna"], "statuses": ["building"]},
        "research": {"agents": ["*"], "statuses": ["*"]},
        "none": {"agents": ["*"], "item": false}
      }
    }
  }
}
```

| Key | Type | Required | Meaning |
|---|---|---|---|
| `states` | ordered list of strings | yes | The ONE list. Its order is used by `scripts/spec_gate.py:173` and `:256`, so `reviewed` sits between `draft` and `spec-locked` |
| `edges` | list of `[from, to]` | yes | Moves every item may make |
| `directEdges` | list of `[from, to]` | yes | The old lock without `reviewed`. Open only to an item that is not on the loop (below) |
| `loop.from` | date string or null | yes | The switch. Null: the dispatch check only logs what it would refuse, and no item is on the loop. A date: both checks refuse |
| `loop.size` | object | yes | Lowest count that reaches each size. `flagRaises`: sizes added by any risk flag. `smallMaxAcs`: more criteria than this is at least M |
| `loop.tier` | map | yes | Size to the existing `tier` value |
| `loop.steps` | map of booleans | yes | What each size owes before a move |
| `loop.review` | object | yes | Rounds per item, retries for a dead reviewer, and which lens is needed when |
| `loop.triage` | ordered list | yes | First matching row wins; a missing key matches anything |
| `loop.dispatch.tools` | map | yes | Tool name to the input field whose first line holds the tag. Null: the tool may not carry a loop mode |
| `loop.dispatch.modes` | map | yes | Who may be sent, at which committed status |

**On the loop** (pure rule): `loop.from` is set, `created` is on or after it, the item is `standard: 3`, and it is a feature or
a flagged bugfix. Every other item may use `directEdges`, or take the loop route by choice.

**No second list.** The `status` enums in `contracts/work-item.v2.json:16` and `contracts/work-item.v3.json:36` are removed.
`scripts/work_item_schema.py` fills them from `states` when it loads each schema.

## C2. Front matter of a v3 feature

Added to `contracts/work-item.v3.json`. Writer: the designer at draft. Both keys are optional in the schema and required by
the checker for an item on the loop. After `draft` no count falls and no surface is dropped.

| Key | Type | Meaning |
|---|---|---|
| `size` | `{happy_paths: integer >= 1, components: integer >= 1, service_contract: boolean}` | The counts. The size word is never written, only computed |
| `surfaces` | list of `page`, `message`, `service`, `scheduled-job`; may be empty | What picks the `ux` and `scalability` lenses |

| Counts | Before flags | With any risk flag |
|---|---|---|
| 1 happy path, 1 component, no service contract, at most 5 criteria | S (T1) | M (T2) |
| 2 or 3 happy paths, or 2 or more components, or 6 or more criteria | M (T2) | L (T2) |
| 4 or more happy paths, or `service_contract: true` | L (T2) | L (T2) |

The derived flag `live` counts as a flag, as it does today (`scripts/spec_v3.py:79-81`).

## C3. Sections the gate reads in the README

| Section | Exact header | Needed when |
|---|---|---|
| `## Probe` | a link to a file under `evidence/` (today's rule, `scripts/spec_v3.py:430-440`) | sizes M and L, from `reviewed` |
| `## Grill answers` | `# / Question / Owner's answer / Date`, at least 1 row | sizes M and L, from `reviewed` |
| `## Review answers` | `Finding / Answer / Where in the spec`, one filled row per blocking finding, no unknown id | the design record has a blocking finding, from `spec-locked` |

## C4. Records

`contracts/review-record.v1.json`, additive: every record on disk stays valid.

**Kind `design`**, new optional keys, always written by `review_record.py write` from now on:

| Key | Type | Writer |
|---|---|---|
| `findings` | list of `{id: F-n, lens, likely: bool, impact: low, high or severe, widespread: bool, result: blocks, amendment or backlog}` | the script, read from the report; `result` is computed, never read |
| `lenses` | list of lens names | the script, from the report's `LENSES:` line |
| `dispatch` | `logged` or `unlogged` | the script: whether a round folder exists for the item |

The merged report adds two things to today's format: a line `LENSES: adversarial, security` outside code fences, and one
table under `## Findings` with the header `ID / Lens / Finding / Likely / Impact / Widespread` (zero rows means no finding).

| Question | Value | Answer it so |
|---|---|---|
| Likely? | yes, no | Ordinary use reaches it, or a bad day we have evidence for |
| High impact? | low, high, severe | `high`: a wrong result, or a build that cannot start. `severe`: leaked data, irreversible loss or a widened permission |
| Widespread? | yes, no | On the main flow, or hits more than one job, page or consumer |

**Kind `spec-approval`**, the first owner kind. It carries the D56 audit fields and the command that `agentic-loop` D-L
specifies; that item's M2 later adds its own kinds to the same command.

| Key | Type | Writer |
|---|---|---|
| `content` | the item hash being approved | the script |
| `question` | string; must contain the item id | the agent: the question exactly as asked |
| `owner_words` | string, not empty | the agent: copied, never retyped |
| `channel` | `chat`, `!` or `telefi` | the agent |
| `session_id` | string | the script, from `CLAUDE_CODE_SESSION_ID`; `--session` overrides it |
| `words_checked` | boolean | the script: true when the words were found in the session's transcript |
| `recorded`, `verdict`, `reviewer` | existing keys; `verdict` is `pass`, `reviewer` is `owner` | the script |

For `chat`, the words must appear in a message the transcript marks as typed or queued by the owner, or in an answer to a
question dialog; otherwise `approve` refuses. For `!` and `telefi`, `words_checked` is false. The reviewer-is-not-the-owner
rule (`scripts/review_record.py:194`) does not apply to owner kinds. The record-name pattern (`:64`) must admit a hyphen in
the kind.

## C5. The dispatch tag

The first line of the body, alone on its line:

```text
[design-review:adversarial D:/repo/Lib/example/docs/work/my-item]
[build D:/repo/Lib/example/docs/work/my-item]
[none]
```

| Part | Rule |
|---|---|
| mode | a key of `loop.dispatch.modes` |
| lens | only and always with `design-review`; must be a lens this item needs |
| item | the absolute folder of one work item. Forward or back slashes. Absent only for `none` |
| look-alikes, refused | the tag on a later line; text before or after it on the line; a relative path; a path ending in `README.md`; two items; an unknown mode; `[design-review review-records]`, today's description style |
| who needs a tag | `edna`, `bob` and `reviewer` always. Any other agent type when its body names `docs/work/` and an id. Every `SendMessage`, except one to `main`. Every `Workflow` |
| `none` | refused when the body names a `docs/work/` item and the agent is `edna`, `bob` or `reviewer`, and on a `SendMessage` naming one |
| `SendMessage` | the agent type is unknown, so the mode and status rules apply and the type rule does not |
| `Workflow` | only `none` and `research`, read from `args.tag`. A review or a build is sent with `Agent` |

## C6. The round folder

`state/loop/` under `~/.claude` (not in git, `.gitignore:83`), one folder per item, named by the item id and 8 characters of
the hash of the repo's git common directory. So two worktrees of one repo share a count.

| File | Content | Rule |
|---|---|---|
| `round.json` | `v`, `item`, `common_dir`, `content` (the staged item's hash), `opened`, `session_id` | Created once, by the first `design-review` dispatch. Never rewritten |
| `LENS-1.json`, `LENS-2.json` | `v`, `opened`, `session_id`, `tool` | One file per attempt: the first and one retry |

Files are built under a temporary name and linked into place, as `scripts/review_record.py:510` already does, so two hooks
running at once cannot both win and no reader sees half a file. A committed design-class record also counts as an opened
round, so clearing the folder does not give a reviewed item a second round.

## C7. Public signatures

| Module | Signature | Callers |
|---|---|---|
| `scripts/loop.py` (new, pure: no git, no writes) | `load_config() -> LoopConfig`, raises `ContractError` naming the file and key | all below |
| | `size_of(counts: SizeCounts, flags: Sequence[str], ac_count: int) -> str` | `spec_v3.computed_tier`, `spec_v3.lock_exempt` |
| | `required_lenses(size: str, flags: Sequence[str], surfaces: Sequence[str]) -> frozenset[str]` | record writer, move rule, dispatch check |
| | `triage(finding: Finding) -> str` | record writer |
| | `parse_tag(body: str) -> Tag`, raises `TagProblem` naming the fault | dispatch check |
| | `edges_for(item_type: str, on_loop: bool) -> list[list[str]]` | `spec_gate.reachable`, `move_allowed`, `chain` |
| `scripts/loop_move.py` (new) | `move_problem(tree: Tree, item_dir: str, frm: str, to: str, *, last: bool) -> str or None`; `last` is false for a step inside a merge's chain | `spec_gate.record_problem`, its own command |
| | command `loop_move.py --item PATH --to STATE`; `loop_move.py --item PATH` prints the next move and what it lacks. Exit 0, 1 refused, 2 cannot tell | main session |
| `scripts/loop_dispatch.py` (new) | `dispatch_problem(event: dict) -> str or None`; claims the lens when it returns None | `hooks/guard.py` |
| `scripts/review_record.py` | `write` unchanged in arguments; new `approve --item --kind --question --owner-words --channel [--session]` | main session |
| `hooks/guard.py` | new argument `--dispatch`: judge only the three dispatch tools, and refuse on any failure | `settings.json` |

`review_record.required_records` keeps its signature and its ship rule. Its lock branch (`:320-322`) calls `move_problem`.
Callers checked: `scripts/spec_gate.py:358`, `tests/test_review_records.py`, `tests/test_spec_gate_review.py`.

## C8. Hook registration (`settings.json`)

A second `PreToolUse` entry beside today's, so a broken dispatch check never blocks the shell and edit tools needed to mend it.

```json
{
  "matcher": "Agent|SendMessage|Workflow",
  "hooks": [
    {
      "type": "command",
      "command": "python \"$USERPROFILE/.claude/hooks/guard.py\" --dispatch",
      "timeout": 15,
      "onFailure": "block"
    }
  ]
}
```

## C9. Fixtures

Under `contracts/fixtures/loop/`. Each comes from a real file or run, trimmed of private content.

| Fixture | Source |
|---|---|
| `lifecycle-valid.json`, `lifecycle-unknown-state.json`, `lifecycle-no-loop.json` | C1, then one fault each |
| `dispatch-three-reviews.json` | the 2027-01-01 sequence on `external-jobs-m1` and `jobs-overview`: tool, agent type, order. Bodies replaced, except the first line |
| `record-mislabelled.md` | the shape of `watch-replay-v1`'s only design record: kind `design`, body opening "Verify of the second fix round" |
| `record-design-logged.md`, `record-spec-approval.md`, `record-spec-approval-no-words.md` | written by the real script, then one field removed |
| `event-agent.json`, `event-send-message.json`, `event-workflow.json` | captured from the installed Claude Code by track B's first step |
