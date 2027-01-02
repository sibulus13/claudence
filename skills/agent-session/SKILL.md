---
name: agent-session
description: Start, list or stop a named headed Claude session in its own pane of the WezTerm tab "🤖 io", with Remote Control on by default. Use to take an off-topic thread out of the main session, to open a second agent to confer with on one topic, or to hand a piece of work to a session the owner can watch and talk to. Triggers "/agent-session", "spin up a session for X", "open a new agent for this", "start a headed agent", "stop the X session".
version: 1.0.0
---

# /agent-session up <name> | down <name> | status

One script does the work: `~/.claude/scripts/agent_session.py` (work item `~/.claude/docs/work/agent-session/README.md`).
Do not call `wezterm cli` by hand for this. Run the commands below with the Bash tool (PowerShell does not
expand the path), one at a time: two starts in parallel can lose a record.

## When
- The conversation leaves the main thread's topic and the side topic deserves its own context.
- The owner wants a second agent to discuss one question in depth.
- A piece of work should continue in a session the owner can see, name and reach from his phone.

Not for work with a clear spec and no owner conversation: that is a subagent (`playbooks/agent-dispatch.md`).

## Start
1. Pick a name: a lower-case slug that says the topic (`grid-layout`, `mexico-flights`). It becomes the session
   name and the Remote Control name, so no personal data in it.
2. Write the brief to a file. The new session starts with none of this conversation, so the brief carries: the goal,
   what is already known (with file paths), what was tried and failed, the caveats, the first step, and what done
   looks like. Say which session sent it.
3. Run it from this session's own folder, so the new session gets the same rules and memory (a fleet session
   stays a fleet session). Pass `--cwd <dir>` only when the owner names another folder; files elsewhere are
   named in the brief by absolute path.
   `python "$HOME/.claude/scripts/agent_session.py" up <name> --brief <file>`
   (`--no-rc` leaves Remote Control off.)
4. Report the pane id the script prints. A refusal (exit 1) is reported with its text, not retried another way.
   If the text names a pane that runs unrecorded, tell the owner: only he closes it.

The script finds the tab titled `🤖 io` in the terminal; with none it opens one in the caller's window, otherwise it
splits that tab's largest pane along its longer side. A name that is already running is refused.

## Stop and list
- `python "$HOME/.claude/scripts/agent_session.py" status` lists live sessions (name, pane, folder, start time).
- `python "$HOME/.claude/scripts/agent_session.py" down <name>` closes that session's pane. The transcript stays, so
  `claude --resume` finds it by name. Stop only sessions the owner asked to stop or this session started.

## Limits
- The tab is full when its largest pane would fall under 60 columns or 15 rows: stop a session first.
- Panes are never moved. Tests of this script use a fake `wezterm`; never test it against the live terminal.
