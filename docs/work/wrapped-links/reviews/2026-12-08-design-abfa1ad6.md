---
kind: "design"
reviewer: "reviewer"
verdict: "pass"
content: "sha256:abfa1ad6c71f06be30e3a25c2dc4c156250c37a164e4544393406d4ae6612a47"
recorded: "2026-12-08T02:13:22Z"
---
# wrapped-links design verify, round 3

Lifecycle: pre-traffic personal terminal config; triggered by the owner clicking a link in WezTerm; many times a day; touches pane text only (opens a browser or VS Code).

Checks run (uncommitted tree on top of 88790e3):
- Item hash recomputed: matches the brief.
- spec_check.py on the README: rc 0.
- run-pathlink-tests.ps1: 45 passed, 0 failed.
- terminal.lua loads in the installed WezTerm (20260606-114717-8a8cf6a7) via show-keys, exit 0.
- pane:get_dimensions exists in that build: the strings get_dimensions, viewport_rows and scrollback_top are in wezterm-gui.exe; documented since 20220624.
- Mutants on temp copies:
  - Drop the joined-width clause: killed by "join fits on the continuation row".
  - Replace the row-width clause with true: killed by "row did not reach the width".
  - Drop the alone guard: killed by "link then a new paragraph".
  - Change `>= cols - 1` to `>= cols`: survives.
- Live panes, read-only (wezterm cli list and get-text):
  - Pane 8, 69 cols: Claude Code prose rows reach 69 columns.
  - Pane 10, 69 cols: prose rows reach 69 columns.
  - Pane 0, 72 cols: prose rows reach 70-71 columns, with emoji counted as 2 columns.
  - So word-wrapped rows do reach `cols - 1`. Claude Code's prose has no extra right margin, and the join can fire.
  - Not measured: the column where Claude Code hard-breaks a token longer than the row. The scrollback held no cut web link.
  - In Claude Code's diff view, rows stop at 62 of 69 columns, and a URL was cut mid-token at that width. A link cut there is never joined and opens cut, the accepted safe outcome.

Prior findings:
1. Closed. The joined-width clause is now pinned (mutant killed). `if not c or not c.alone` is correct: backward joins carry no `alone` and no `indent`, so the guard also stops arithmetic on a nil `indent`.
2. Closed in code. terminal.lua:1512 returns `pane:get_dimensions().cols`, and pathlink.lua:124 compares against it. The new test only partly pins this; see finding 1 below.
3. Closed. README L2 row reads "fills a row to within one column".

Findings:
1. tests/pathlink.test.lua:125. H, breaking: no, class C. Gap category: tautological-test (class test).
   - "pane wider than its content -> no join" passes on the joined-width clause (64 <= 80 - 2), not the column test. The mutant that removes the row-width test still passes it.
   - The row-width rule is pinned only by the older "row did not reach the width" check.
   - The actual fix, returning cols rather than the widest row (terminal.lua:1512), is covered by no test.
   - A fixture with a short link row and a long next word at cols 80 would pin the rule. One example: a prompt such as `PS D:\some\long\path>`.
2. pathlink.lua:124. H, breaking: no, class C. Gap category: new: unpinned-tolerance (class test).
   - The one-column tolerance (`cols - 1`) has no fixture at exactly `cols - 1` that is trusted. The `>= cols` mutant survives.
   - Live prose rows reach cols itself, so the tolerance's effect is not shown either way.
3. docs/work/wrapped-links/README.md:79 and tests/pathlink.test.lua:109. D, breaking: no. Gap category: stale-doc (class spec).
   - The assumption's claim column still says "as wide as the widest row in the pane", but its flag column and the code now use the pane's column count.
   - The test comment `W = 40 -- widest row in the pane` is stale in the same way.

Spec deltas (for the parent, discovery only, no behaviour change; Test: none, a live measurement):
- qa: in live panes, Claude Code's word-wrapped prose reaches the full column count (69 of 69). Its diff view wraps at 62 of 69, so a link cut inside a diff is never joined.

Backlog: findings 1-3; one live sample of a hard-broken long URL in Claude Code to confirm the break column.

REVIEWED: sha256:abfa1ad6c71f06be30e3a25c2dc4c156250c37a164e4544393406d4ae6612a47
VERDICT: pass
