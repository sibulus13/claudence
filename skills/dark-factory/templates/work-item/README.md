---
id: <slug>
type: feature
status: draft
touches: []
layers:
  architecture: added
  component: added
  functional: added
  data: none
created: "YYYY-MM-DD"
owner: <name>
lifecycle: false
# parent: <id>              # nested spec only
# nestTrigger: [contract]   # contract | boundary | team | size
# nestWhy: <one sentence of evidence per trigger>
---
# <Title: what this change is>

## Overview
<!-- Every new item opens with the front page (WORK-ITEM-STANDARD.md, Front page): this system diagram and a summary readable alone, then the views below as H3s, in this order. A view that cannot occur is one line `n/a: <reason>`. Multi-package items: at most 300 words excluding the diagrams, naming every CAP-n id and milestone M<n>; it is the only holistic text a package agent receives. -->

```mermaid
flowchart TD
  U[User or caller] --> S[This thing]
  S --> X[External system A]
  S --> Y[External system B]
```

EXAMPLE (replace): <one paragraph: what changes, for whom and why, naming CAP-1..CAP-5 and milestones M1..M3.>

### Call chains

```mermaid
sequenceDiagram
  participant C as caller
  participant S as this thing
  C->>S: request
  S-->>C: result
```

| Path | Calls in order | Ends in |
|---|---|---|
| normal | <calls in order> | <end state> |
| crash and resume | <calls in order> | <end state> |
| failure | <calls in order> | <end state> |

Detail: [architecture.md](architecture.md#call-chains)

### Function designs

| Function | Inputs | Output | Writes | Fails how |
|---|---|---|---|---|
| <public function> | <inputs> | <output> | <what it writes> | <how it refuses> |

Detail: [components.md](components.md#interface)

### Data schema

```mermaid
erDiagram
  THING ||--o{ PART : holds
```

| Object | Field | Type | Required | Written by |
|---|---|---|---|---|
| <object> | <field> | <type> | <yes or no> | <writer> |

Detail: [data.md](data.md#schema)

### State machine

```mermaid
stateDiagram-v2
  [*] --> waiting
  waiting --> done: finished
```

| State | Entered when | Leaves to |
|---|---|---|
| <state> | <when> | <next states> |

Detail: [architecture.md](architecture.md#lifecycle)

### User workflow

```mermaid
flowchart LR
  U[user] --> A[action]
  A --> R[result]
```

Detail: [functional.md](functional.md)

### Milestones and status

| Step | Done when | Window | Status | Evidence | Audit |
|---|---|---|---|---|---|
| M1 | <what the owner can see or do> | YYYY-MM-DD to YYYY-MM-DD | not started | - | pending |
| AC-1 | - | - | not started | - | - |

Owner questions: none.

Detail: [functional.md](functional.md#acceptance-criteria)

## References

### Local

| Source (file:line) | Status (working / partial / broken) | What it shows | Decision (extract / wrap / replace / ignore) + reason |
|---|---|---|---|
| EXAMPLE D:/repo/<theme>/<repo>/src/<file>.js:<line> | working | EXAMPLE: the working code for the same role | extract: EXAMPLE lift it instead of rebuilding |

### Web

| Source (URL) | Date checked | What it shows | Decision |
|---|---|---|---|
| EXAMPLE https://<convention or tool docs> | YYYY-MM-DD | EXAMPLE: the current convention | wrap: EXAMPLE adopt it |

## Operating envelope

| Assumption | How it is observed (not hoped) | If violated |
|---|---|---|
| EXAMPLE one machine, one orchestrator | EXAMPLE AC-<n> | refuse: EXAMPLE reject and report a named reason |

## Purpose
<One paragraph for the owner: the problem and the outcome.>

## Non-goals
- <What this will not do.>

## Capabilities
| CAP | Statement |
|---|---|
| CAP-1 | The user can <...> |
| CAP-2 | The service must <...> |
| CAP-3 | The service must not <...> |
| CAP-4 | EXAMPLE (replace): The service must reject malformed input with a named error |
| CAP-5 | EXAMPLE (replace): The service must not lose a job on restart |

## Non-functional requirements
| NFR | Target | Method | Evidence |
|---|---|---|---|
| NFR-1 | EXAMPLE (replace): p95 latency <= 200 ms at 10 req/s | latency-bench: <what is timed> | AC-<n> |
| NFR-2 | EXAMPLE (replace): cost <= $0.05 per job | cost-budget: recorded tokens/$ | AC-<n> |
| NFR-3 | EXAMPLE (replace): a new plug-in needs 0 core file edits | extensibility: add a stub plug-in in a test | AC-<n> |
| NFR-4 | EXAMPLE (replace): no import of another package's internals (import-boundary rule) | fitness: dependency-cruiser / import-linter rule | AC-<n> + config:.dependency-cruiser.cjs |

Evidence format: `AC-<n>` and/or `config:<path>` and/or `decision:<R-id>` joined by ` + `. Method kinds: fault-injection, latency-bench, cost-budget, extensibility, fitness, observability, clock-kill, spike (evidence = DECISIONS.md row, status confirmed).

## Trade-offs
| Option | Latency | Cost | Maintenance | Extensibility | Refactorability | Verdict |
|---|---|---|---|---|---|---|
| <Option A> | <...> | <...> | <...> | <...> | <...> | chosen |
| <Option B> | <...> | <...> | <...> | <...> | <...> | rejected: <why> |

## Patterns applied
| Pattern | Where | Why |
|---|---|---|
| <e.g. outbox, adapter, state machine> | <component> | <reason> |

## Components chosen
| Need | Chosen (off the shelf) | Rejected | Why rejected |
|---|---|---|---|
| <need> | <library or service> | <alternative> | <reason> |

## Gate plan
| Risk | Kind (deterministic / qualitative) | Check | Blocking / advisory |
|---|---|---|---|
| <risk> | deterministic | <check> | blocking |
| package isolation (multi-package only) | deterministic | isolation: <gate command: sparse checkout from spec_check --sparse, then build and test> | blocking |

<!-- Integration adds `## External contract`; type-specific sections go here (see the profile table): bugfix root cause, experiment hypothesis/metric/result, etc. -->
