---
id: persona-rename-workflows
type: bugfix
status: draft
touches: [harness]
layers:
  architecture: none
  component: none
  functional: none
  data: none
created: "2026-12-05"
owner: harness
lifecycle: false
---
# Two workflow scripts dispatch agent types that no longer exist after the persona rename

```mermaid
flowchart TD
  R[Rename D80: implementer to bob, designer to edna] --> F[agents/bob.md, agents/edna.md]
  W[Workflow scripts name an agentType] --> C{agents/NAME.md exists?}
  C -->|yes| D[Dispatch works]
  C -->|no| X[Dispatch fails at run time]
```

## References

### Local

| Source (file:line) | Status (working / partial / broken) | What it shows | Decision (extract / wrap / replace / ignore) + reason |
|---|---|---|---|
| C:/Users/Michael/.claude/workflows/cycle.js:1 | broken | dispatches `agentType: 'designer'` and `'implementer'`, which have no agent file since D80 | replace: the identifiers become `edna` and `bob` |
| C:/Users/Michael/.claude/workflows/fanout-design-build-audit.js:1 | broken | dispatches `agentType: 'implementer'` twice | replace: the identifier becomes `bob` |
| C:/Users/Michael/.claude/tests/test_personas.py:1 | partial | checks the persona files against the registry, not the workflows that dispatch them | wrap: one test ties every workflow `agentType` to an existing agent file |

### Web

| Source (URL) | Date checked | What it shows | Decision |
|---|---|---|---|
| none found | 2026-12-05 | a local rename; no outside source applies | n/a |

## Operating envelope

| Assumption | How it is observed (not hoped) | If violated |
|---|---|---|
| A workflow names its agent as a single-quoted `agentType: '<name>'` | the test asserts it finds at least one such name, so a change of style fails the test instead of passing empty | refuse: the test fails and names the cause |

## Root cause

The owner renamed two personas on 2026-12-05 (D80). The agent files and the docs moved in commit 4afec58; the two workflow scripts still carried the old identifiers, and nothing checked that a workflow's agent type exists.

## Observed vs expected

- **Observed:** with the old scripts, the new test fails: `cycle.js` and `fanout-design-build-audit.js` name `designer` and `implementer`, and `agents/designer.md` and `agents/implementer.md` do not exist.
- **Expected:** every `agentType` in `workflows/*.js` names an existing `agents/<name>.md`. Role words in prompts and phase details ("Bob (implementer) builds") may stay as prose.

## Acceptance criteria

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | - | every `agentType: '<name>'` in `workflows/*.js` | each name has an `agents/<name>.md`, and at least one name is found | a name has no agent file, or none is found | tests/test_personas.py `test_persona_rename_workflows_AC1_every_workflow_agent_type_names_a_persona_file` |

## Gate plan

| Risk | Kind (deterministic / qualitative) | Check | Blocking / advisory |
|---|---|---|---|
| a workflow dispatches an agent that does not exist | deterministic | python -m pytest tests/test_personas.py -q | blocking |
| a script edit breaks its syntax | deterministic | node --check workflows/cycle.js and workflows/fanout-design-build-audit.js | blocking |
