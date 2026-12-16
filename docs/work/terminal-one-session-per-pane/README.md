---
id: terminal-one-session-per-pane
type: bugfix
standard: 3
risk: []
status: draft
touches: [harness]
layers: {architecture: none, component: none, functional: none, data: none}
created: "2026-12-15"
owner: harness
---
# After a restart, two panes of one tab never open the same Claude session

```mermaid
flowchart TD
  S[Saved pane command] --> K{Claude command already launched in this tab?}
  K -->|no| L[Launch it]
  K -->|yes| P[Open a shell, log it]
  M[Pane saved without its session id] --> W[Reason written to WezTerm's log]
```

## Symptom

The restart of 2026-12-15 18:48 opened session `ced398bc` in all three panes of the home tab. Feature item: `docs/work/terminal-layout-restore/README.md`.

## Reproduce

Save a tab whose recipe in `~/.claude/repos.json` holds `claude --continue --permission-mode auto` in two panes, then restart WezTerm.

## Expected

| AC | Traces | Given / when | Pass when | Fail when | Test |
|---|---|---|---|---|---|
| AC-1 | - | A tab restores panes that hold `claude --continue` twice, or one session id twice | The first pane launches it and each repeat opens a shell | Two panes launch the same Claude command | `tests/layout.test.lua` |

## Actual

The home tab launched one `claude --resume ced398bc...` and two `claude --continue`. `--continue` opens the newest conversation of the directory, and every pane of a tab starts in the tab's directory, so both opened `ced398bc` as well (three `SessionStart:resume` events at 18:48:26 to 18:48:27 in its transcript).

## Must not change

| ID | Must not change | Test |
|---|---|---|
| MNC-1 | Layout save and restore: rectangles, split order, legacy recipes | `tests/layout.test.lua` |
| MNC-2 | Programs other than Claude may run in several panes of a tab | `tests/layout.test.lua` |

## Root cause

`pane_resume_cmd` in `terminal.lua` falls back to `claude --continue` when a pane has no usable session id, and nothing stopped two panes of one directory from using that fallback together.

Not known: why the two panes were saved without their ids. Before shutdown they held `799bdab8` and `70cf86ea`, both transcripts exist, and the saved recipe was overwritten by the next autosave. Ruled out: the memory plugin's nested `claude -p` (it does not rewrite the pane record), a process outliving the old terminal run with a pane id in its environment (none found), and PowerShell history as a source of the id (restore passes the command through `-Command`, which history does not record; the file was last written 2026-12-12). Each save that lacks a session id now logs its reason through `wezterm.log_warn`, so the next occurrence names its cause in `~/.local/share/wezterm/wezterm-gui.exe-log-<pid>.txt`.
