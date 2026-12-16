---
name: prove-then-playbook
description: After a new process has been proven once end to end (an idea taken through design, build, owner review and delivery by hand), turn the sequence that actually worked into a playbook, or propose an update to the playbook or skill that was used. Use at the wrap-up of any first-time process, when the owner says "make this a playbook", "let's automate this next time", "wrap this up", or when a session used a playbook and departed from it.
version: 1.0.0
---

# /prove-then-playbook

```mermaid
flowchart TD
  A["1 Was it proven?<br/>one real run, owner accepted"] --> B["2 Replay the sequence<br/>steps, gates, corrections"]
  B --> C{"3 Playbook or skill<br/>already exists?"}
  C -->|no| D["4a Write the playbook<br/>next to the work"]
  C -->|yes| E["4b Propose the update<br/>as a diff"]
  D --> F["5 Report: sequence,<br/>what is automated, what is not"]
  E --> F
```

A process is written down only after it has worked once. A playbook written before the first run records a guess.

## Steps

1. **Check it was proven.** One real run reached its end (delivered, sent, scheduled or shipped) and the owner accepted
   the result. If the run is not finished, say what is left and stop: finish first.
2. **Replay the sequence from the session, not from memory of the plan.** List, in order:
   - each step that produced something the next step used;
   - each owner gate (where the owner chose, corrected or approved);
   - each correction the owner made, and the rule it implies ("the notes matched but the feel was wrong" becomes
     "measure tempo and swing before the first test");
   - each dead end, with the reason, so the next run skips it.
   Drop steps that were detours and produced nothing.
3. **Look for an existing home before writing a new one.** Search the project's docs, `~/.claude/skills/`,
   `~/.claude/playbooks/` and the context index (`python ~/.claude/scripts/context_index.py lookup <terms>`). State:
   "Searched <places> for <role>: found <X>; updating <X> / none fit because <reason>."
4. **Write or update.**
   - **4a, none exists:** write the playbook beside the work it describes (a project process goes in that project's
     `docs/`; a fleet-wide one in `~/.claude/playbooks/`). It opens with a Mermaid diagram and holds: the sequence as a
     table (step, what runs, what the owner sees, automated today yes or no), the owner gates, the rules learned, where
     the scripts and files are, and the open items. Mark it "proven once" with the date and what is still unproven.
   - **4b, one exists:** do not rewrite it and do not edit it yet. Show the owner each major change (step added, step
     reordered, rule added, rule dropped because its reason no longer holds) as one line, `before 👉 proposed`, or as
     a table with a Before and a Proposed column. Ask for a yes and edit the playbook or skill only after it. This
     holds for changes that only record what happened too.
   - A skill is proposed only when the sequence has a clear trigger and runs mostly without the owner. Otherwise it
     stays a playbook. Proposing a skill means naming its trigger, its steps and its owner gates; the owner approves it
     before it is created.
5. **Report.** The sequence in one screen: numbered steps, the owner gates marked, and for each step whether it is
   automated today. End with the one or two steps that would remove the most manual work if automated next.

## Rules

- Record what happened, including what failed. A playbook that hides the failed attempts repeats them.
- A rule carries its reason, so a later run can tell whether the reason still holds.
- Nothing personal in a playbook stored in a public repo: no names, accounts, handles or file contents.
- One playbook per process. If two describe the same process, merge them and mark the older one `SUPERSEDED`.
- The playbook's author is not its only reviewer: name an independent review as an open item if none has happened.
