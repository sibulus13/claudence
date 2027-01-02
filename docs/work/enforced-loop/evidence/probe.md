# Probe: enforced loop (2027-01-01)

```mermaid
flowchart LR
  R["research report"] --> C["every cited line<br/>opened again"]
  C --> M["measured: items,<br/>hooks, tool calls"]
  M --> S["the spec"]
```

Research (fleet-private, unreviewed): `D:/repo/docs/reports/2027-01-01-enforced-design-loop-research.md:1`. It holds the web
survey with dated links. Below is only what this draft checked again or added.

## Report claims opened again

| Claim | Result |
|---|---|
| The lock needs the newest design record to be `pass` on the current hash | Holds: `scripts/review_record.py:336-351` |
| `write` accepts any number of design records | Holds: `scripts/review_record.py:455-507` |
| The guard ignores `Agent` | Holds: `hooks/guard.py:658-667`, and the matcher in `settings.json` |
| `git commit -n` is not denied | Holds: `hooks/guard.py:619` |
| The governance paths leave out four folders | Holds: `hooks/guard.py:28-33`. They bind subagents only (`:614`, `:662`) |
| `onFailure: "block"` exists | Holds: [hooks reference](https://code.claude.com/docs/en/hooks), read 2027-01-01, needs 2.1.295; installed 2.1.358 |
| Neither M1 item has a `reviews/` folder | Holds |
| The `watch-replay-v1` design record is mislabelled | Holds: kind `design`, body "Verify of the second fix round" |

## Measured

| What | Result |
|---|---|
| Items on disk, worktrees included | draft 38, spec-locked 17, building 57, shipped 33, `built` 5, `findings-ready` 2, `backlog` 1, killed 1, no front matter 18. The report counted 35, 22, 50, 38 and 5 with another set of copies |
| The 5 `built` items | all in `foreman`, all v2: `alerting-notifier`, `factory-scorecard`, `pipeline-metrics-producer`, `recovery-observability-gaps`, `run-activity-capture` |
| Repos with `docs/work` and no commit-msg hook | `homecue`, `catwalk`, `factory`, `augur`, `crucible`, `weaver` (and its worktree), `cashcow`, `nuwa`, and two repos under `SaaS/pylon` |
| Dispatch calls in the 40 newest fleet transcripts | `Agent` 802, `SendMessage` 461, `Workflow` 0. `Agent` always has `description`, `prompt`, `subagent_type`. `SendMessage` always has `to`, `message`, `summary` |
| Session id | `CLAUDE_CODE_SESSION_ID` is set in a subagent's shell |
| Owner messages in a transcript | `promptSource` is `typed` or `queued`; answers to a question dialog arrive as tool results without it |

## New findings that shaped the design

1. The status list exists five times: the lifecycle file, `contracts/work-item.v2.json:16`, `contracts/work-item.v3.json:36`,
   `D:/repo/Factory/catwalk/src/lib/work-item-schema.ts:8`, and as rules in `D:/repo/Factory/factory/src/git/commits.js:32`. Catwalk would
   reject a `reviewed` item; factory would file its lock commit as a squash.
2. Raising the tier or adding a flag after the lock demands a new design pass (`scripts/spec_gate.py:351-352`). That is a second review.
3. Adding `scripts/` to the shell pattern as it works today would refuse a subagent's ordinary command: the rule matches the
   path and a write verb anywhere in the line (`hooks/guard.py:45-52`), and every reviewer runs scripts from that folder.
4. The installer finds only folders whose `.git` is a directory (`scripts/install_fleet_hooks.py`, `repos`), and a hook
   installed in a repo also runs in its worktrees, whose branch may lack the config file. `pre-commit` then refuses every commit there.
5. An open report says a hook matching `Agent` never fired for the main session
   ([issue 56151](https://github.com/anthropics/claude-code/issues/56151)); a later one measured a working denial on 2.1.352
   ([issue 534](https://github.com/jamesernet/agent-harness/issues/534)). Both read as search summaries only. So track B starts with a live probe.

## Not checked

`SendMessage` and `Workflow` reaching `PreToolUse` on the installed version, and the event shape of `Workflow`.
