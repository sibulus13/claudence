---
paths:
  - "**/*.md"
---
# Docs ground rules
- Open every doc with a Mermaid diagram (flowchart LR: wider than tall, because the editor preview is landscape, owner 2026-12-19; at most 5 participants per sequence). One diagram per question: merge two that show the same boxes. Shape: between 1 and 2.6 wide-to-tall and at most 1900 px wide as drawn; a longer flow wraps into rows (`flowchart TB` holding one `subgraph` per row with `direction LR`, at most 5 steps a row, rows linked subgraph to subgraph with the condition on the arrow; a link from a node inside a row to a node outside it breaks the row). Check: `python ~/.claude/scripts/diagram_ratio.py <file.md>`. Prose only for contracts, exact copy and tables.
- One canonical doc per concern: update it instead of creating a parallel one; mark an overlapping doc `SUPERSEDED` with a pointer.
- Decisions go in the repo's `docs/DECISIONS.md`, one row: `| id | date | decision | status (assumed/confirmed/superseded/needs-owner) | rationale | revisit-when |`.
- Repos with several living docs keep a table mapping each doc to its purpose and update trigger.
- File and folder names are lowercase kebab-case with no spaces (`2026-11-07-agent-audit.md`): a terminal link stops at a space. The `portable-filenames` commit hook refuses a space.
- Cite files as absolute forward-slash paths with a line number (`D:/repo/x/docs/Y.md:1`) so WezTerm makes them clickable.
