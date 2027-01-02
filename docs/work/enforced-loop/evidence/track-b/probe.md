# Track B probe: what reaches the hook (2027-01-01, Claude Code 2.1.358)

```mermaid
flowchart LR
  S["headless session,<br/>own settings file"] -->|"Agent, SendMessage,<br/>Workflow"| H["hook that only<br/>saves its input"]
  H --> F["event-*.json fixtures"]
  S -->|"refused, failed,<br/>started"| T["transcript and<br/>agent meta files"]
```

Method: `claude -p --model haiku --setting-sources "" --settings <temp file> --strict-mcp-config` in an empty folder, with a time
limit and a cost limit. The real settings were not read or changed.

## Result

| Call | From the main thread | From inside a subagent |
|---|---|---|
| `Agent` | reaches `PreToolUse` | reaches it |
| `SendMessage` | reaches it | reaches it |
| `Workflow` | reaches it | cannot happen: a subagent has no `Workflow` tool |

No gap for the three tools.

## Fields delivered

| Where | Fields |
|---|---|
| every event | `session_id`, `transcript_path`, `cwd`, `prompt_id`, `permission_mode`, `effort`, `model`, `context_window`, `hook_event_name`, `tool_name`, `tool_input`, `tool_use_id` |
| only inside a subagent | `agent_id`, `agent_type` (of the caller). `transcript_path` still names the session's file, not the subagent's |
| `Agent` input | `prompt`, `description`; `subagent_type` and `run_in_background` when given |
| `SendMessage` input | `to`, `summary`, `message`; repeated as `recipient`, `content`, `type`; `recipient_kind` is `agent` for an agent id, `name` for anything else |
| `Workflow` input | `script`, `args` |

## What the build rests on

| Observed | Used for |
|---|---|
| `subagents/agent-<id>.meta.json` holds `toolUseId` equal to the launch's `tool_use_id`, also for a nested launch | the join of a message to its launch |
| A name, a 7-character id prefix and an unknown name reach no agent ("No agent named ... is reachable") | a `to` without a meta file is not judged |
| `subagent_type: "General-Purpose"` starts `general-purpose` | the agent type is compared without letter case |
| A launch that fails (unknown type) or is denied leaves a `tool_result` with `is_error: true` in the caller's transcript, and no meta file | giving a claim back. A subagent's own launches are in `subagents/agent-<id>.jsonl` |

## The real hook, live

A temp copy of the harness with a date in `loop.from`, its `guard.py --dispatch` registered with `onFailure: block`:

| Call | Came back |
|---|---|
| `Agent`, reviewer, no tag | "PreToolUse:Agent hook error: refused: the first line must be the dispatch tag alone, ..." |
| `Agent`, reviewer, `[design-review:holistic <item>]` | ran, one log line |
| `SendMessage` naming an item, to a helper launched without one | "refused: the body names a work item, which mode `none` may not carry. ..." |
| `SendMessage` naming none, to the same helper | delivered, one log line |
| three tagged launches of a type that does not exist | each allowed by the hook, each failed to start, each gave its place back (limit: two) |
| any call, hook replaced by a script that exits 1 | "failed; blocking because onFailure is "block"" |
