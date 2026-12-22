# spec-front-page-baseline: L1 architecture

```mermaid
flowchart LR
  subgraph Before
    E0[designer] -->|item| G0[gate]
    G0 -->|item| C0[checker]
  end
  subgraph After
    E1[designer] -->|item| B1[baseline]
    B1 -->|copy| G1[gate]
    G1 -->|item| C1[checker + CK-50..57]
    G1 -->|paths| F1[add-only]
  end
```

## Components

- spec-tooling: `review_record.py` (hash, baseline, diff), `spec_check.py` (the rules), `spec_gate.py` (the add-only
  rule), plus the two scanner skips. One component: see [components.md](components.md#spec-tooling).

## Lifecycle

```mermaid
stateDiagram-v2
  draft --> locked: baseline taken
  locked --> draft: reopen, kept
  locked --> building: rows per change
  building --> shipped: all passing
```

`locked` is `spec-locked`. `baseline/` is taken once, at the first lock, and kept through reopen, kill and ship.

## Call chains

Normal: lock with a baseline.

```mermaid
sequenceDiagram
  participant D as designer
  participant R as review_record
  participant G as spec_gate
  participant C as spec_check
  D->>R: hash, write
  D->>R: baseline
  R-->>D: copy staged
  D->>G: commit (locked)
  G->>C: STATIC check
  C-->>G: CK-55, CK-56 pass
  G->>R: required_records
  R-->>G: fresh: accepted
```

Crash and resume: `baseline` killed.

```mermaid
sequenceDiagram
  participant D as designer
  participant R as review_record
  participant T as temp folder in git dir
  D->>R: baseline --item
  R->>T: write blobs
  Note over R: killed before rename
  D->>R: baseline --item (again)
  R->>T: delete leftover, write again, rename
  R-->>D: baseline/ staged
```

Failure: a frozen file edited during the build.

```mermaid
sequenceDiagram
  participant B as builder
  participant G as spec_gate
  participant C as spec_check
  B->>G: git commit (edit of baseline/README.md)
  G->>G: baseline_problem: HEAD path modified
  G-->>B: refused, frozen at hash8
  B->>C: spec_check (working tree)
  C-->>B: CK-55 hash differs, names the file
```
