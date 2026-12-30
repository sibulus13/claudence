# Playbooks and rules (index)

```mermaid
flowchart TD
  W["work starts"] --> F{"cue"}
  F -->|"file type touched"| R["~/.claude/rules/*.md<br/>auto-load by paths: glob"]
  F -->|"task or tool"| P["~/.claude/playbooks/*.md<br/>read when the cue fires"]
```

| file | loads | covers |
|---|---|---|
| `~/.claude/rules/python.md` | `*.py` | imports, deps, typing, errors, I/O, pytest |
| `~/.claude/rules/javascript.md` | `*.js/mjs/cjs`, package.json | Node ESM |
| `~/.claude/rules/typescript.md` | `*.ts/tsx` | strict, zod, React/Next boundaries |
| `~/.claude/rules/shell.md` | `*.ps1/sh/cmd/vbs` | PowerShell 5.1 + bash, Windows tasks, live workspaces |
| `~/.claude/rules/testing.md` | test files | the three test kinds, minimal asserts, see it fail |
| `~/.claude/rules/docs.md` | `*.md` | Mermaid-first, one canonical doc, decision rows |
| `~/.claude/rules/nextjs-vercel.md` | next/vercel config, app tsx | smoke before handoff, provisioning, env |
| `~/.claude/rules/hooks.md` | settings / hooks | fail-closed hooks, loops, tests |
| `notion.md` | any Notion tool | write permission, field minimization |
| `reliability.md` | guards, monitors, "done?" | verify the effect, quality floors |
| `first-principles.md` | designing, fixing, reviewing; a fix that keeps finding new holes | authoritative layer, root cause, convergence stop |
| `notifications.md` | writing or changing any message sent through TeleFi | plain title, context, what to do; when not to ping; `python -m telefi check-wording` |
| `refactor-pass.md` | a large milestone is done, or code goes public | simplify, constants, minimal tests, mutation check, fresh review |
| `agent-dispatch.md` | Agent / Workflow | dispatch order, fan-out pre-flight, isolation |
| `product-development.md` | a new product, service, platform or large feature, before any full spec | how to POC an app: purpose intake (problem, value or fun, objective, strategy), riskiest assumption with a pass bar, core use cases, time-boxed POC, kill or invest, pre-revenue pushback |
| `hosting-choice.md` | a new app needs a database, an app goes offline, or a managed free slot is full | Supabase (2 active slots) versus Neon versus AWS: rules, scorecard, factors per project |

A rule is a default: a deviation carries a one-line comment saying why. Copying a legacy local pattern is not a reason. The language files that used to live here are pointer stubs now.
