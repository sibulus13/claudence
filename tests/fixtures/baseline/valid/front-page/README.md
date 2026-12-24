---
id: demo
type: feature
status: spec-locked
touches: [core]
layers:
  architecture: added
  component: added
  functional: added
  data: none
evidence: { demo: evidence/demo.webm }
created: "2026-10-31"
owner: harness
lifecycle: false
---
# Demo feature

## Overview

```mermaid
flowchart TD
  U[User] --> S[Demo]
  S --> X[External system]
```

The demo answers one request from the user through one external system. It covers CAP-1 to CAP-5 in milestone M1.

### Call chains

```mermaid
sequenceDiagram
  participant U as user
  participant S as demo
  U->>S: request
  S-->>U: answer
```

| Path | Calls in order | Ends in |
|---|---|---|
| normal | `demo.answer`, external call | answered |
| crash and resume | `demo.answer` killed; run again | answered once |
| failure | external call fails | refused with a named reason |

Detail: [architecture.md](architecture.md)

### Function designs

| Function | Inputs | Output | Writes | Fails how |
|---|---|---|---|---|
| `demo.answer` | request | answer | nothing | refuses a malformed request |

Detail: [components.md](components.md)

### Data schema

n/a: the demo stores no data.

### State machine

```mermaid
stateDiagram-v2
  waiting --> answering: request
  answering --> waiting: answer sent
```

| State | Entered when | Leaves to |
|---|---|---|
| waiting | started, or an answer was sent | answering |
| answering | a request arrived | waiting |

Detail: [architecture.md](architecture.md)

### User workflow

```mermaid
flowchart LR
  U[user] --> R[request]
  R --> A[answer]
```

Detail: [functional.md](functional.md)

### Milestones and status

| Step | Done when | Window | Status | Evidence | Audit |
|---|---|---|---|---|---|
| M1 | AC-1 to AC-4 green | 2026-11-01 to 2026-11-02 | not started | - | pending |
| AC-1 | - | - | not started | - | - |

Owner questions: none.

Detail: [functional.md](functional.md)

## References

### Local

| Source (file:line) | Status (working / partial / broken) | What it shows | Decision (extract / wrap / replace / ignore) + reason |
|---|---|---|---|
| docs/work/demo/README.md:1 | working | the parent item | extract: reuse it |

### Web

| Source (URL) | Date checked | What it shows | Decision |
|---|---|---|---|
| https://example.org/demo | 2026-10-31 | a convention | ignore: not relevant |

## Operating envelope

| Assumption | How it is observed (not hoped) | If violated |
|---|---|---|
| one user at a time | AC-1 | refuse: exit 1 with a named reason |

## Purpose
Show a valid work item laid out with the front-page views.

## Non-goals
- Anything beyond the fixtures.

## Capabilities
| CAP | Statement |
|---|---|
| CAP-1 | The user can run the demo |
| CAP-2 | The service must answer requests |
| CAP-3 | The service must not lose a request |
| CAP-4 | The service must answer fast |
| CAP-5 | The service must keep its boundary |

## Non-functional requirements
| NFR | Target | Method | Evidence |
|---|---|---|---|
| NFR-1 | p95 latency <= 200 ms | latency-bench: time the answer | AC-3 |
| NFR-2 | no import from core into plugins | fitness: import rule | AC-4 + config:rules/rules.cfg |

Evidence format: `AC-<n>` and/or `config:<path>` and/or `decision:<R-id>` joined by ` + `. Method kinds: fault-injection, latency-bench, cost-budget, extensibility, fitness, observability, clock-kill, spike (evidence = DECISIONS.md row, status confirmed).

## Trade-offs
| Option | Latency | Cost | Maintenance | Extensibility | Refactorability | Verdict |
|---|---|---|---|---|---|---|
| Inline | low | low | medium | low | low | chosen |
| Queue | medium | medium | high | high | high | rejected: too heavy |

## Patterns applied
| Pattern | Where | Why |
|---|---|---|
| adapter | comp-b | isolates the external system |

## Components chosen
| Need | Chosen (off the shelf) | Rejected | Why rejected |
|---|---|---|---|
| parsing | PyYAML | hand-rolled parser | cannot read nested keys |

## Gate plan
| Risk | Kind (deterministic / qualitative) | Check | Blocking / advisory |
|---|---|---|---|
| wrong answer | deterministic | pytest | blocking |
