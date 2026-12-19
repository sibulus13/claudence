---
name: catch-me-up
description: Executive catch-up on this session - what was accomplished, where the current milestone stands, what is next on the roadmap, every decision waiting on the owner with its full context, and open to-dos. Covers everything since the owner's previous message by default, or since a time the owner gives ("4pm", "2h", "yesterday", "today"). Use for /catch-me-up, "catch me up", "what did I miss", "where are we".
version: 1.0.0
---

# /catch-me-up [since]

An executive overview of the session for an owner who stepped away. He reads the first line and the headings; the
rest is there when he wants it. Built 2026-12-18 at the owner's request.

## 1. The window

- No argument: from the owner's previous message (the one before this call) to now.
- An argument is a start time in the owner's local time: a clock time (`4pm`, `16:00`), a span (`2h`, `90m`),
  or `today`, `yesterday`. A clock time later than now means that time yesterday.
- The prompt hook stamps each owner message with its local time (`[HH:MM TZ -- name]`); use those stamps to place
  the window. State the window in the first line, as two clock times.
- If the window reaches past what is in context (a context summary happened), read the summary first, then search
  the transcript file it names for the missing part. Say in "Not verified" that the older part comes from a summary.

## 2. Gather, at call time

Check these now. Memory of an earlier check is not evidence.

1. The conversation inside the window: what was asked, what was done, what agents reported.
2. Commits since the window start in every repo this session touched:
   `git -C <repo> log --since="<start>" --oneline` (all branches the session worked on).
3. Work still running: background agents and shells, and anything this session scheduled or registered.
4. Review state of each result: built only, reviewed (verdict), or run for real. An agent's own report is "built
   only" until an independent review or a real run confirms it.
5. The milestone list the session is working to (the latest one the owner agreed), and every question put to the
   owner that has no answer yet, including ones from before the window that are still open.

## 3. The answer

Use the owner's output style for wording. This is a report the owner asked for, so the length budget does not
apply, but each line still carries one fact. Sections in this order; leave out a section with nothing in it.

- **Status line**: emoji, bold state word, the window, and where things stand in one clause.
- `### Accomplished`: results, most important first, each with its proof (commit, test count, review verdict, or
  "run for real"). At most 5; group the rest in one line.
- `### Milestone`: the current milestone by name, what is done in it, what remains, then the next milestones on
  the roadmap in order, one line each.
- `### Needs you`: every open decision, most blocking first. Write each one as if the owner reads about it for the
  first time (owner 2026-12-18): what the thing is in one plain sentence, why the question exists now, the choices,
  what each choice costs or risks, the recommendation, and a 📄 line with the persisted source (the spec, decision
  row or code line where the question lives, absolute path with line number). Never a bare pointer to an earlier
  message, never an ID without its meaning. At most 5 shown in full; list the rest by name with a count.
- `### Outstanding`: open to-dos, running work with what it is waiting for, and risks.
- `### Not verified`: anything stated above that rests on an unreviewed agent report, a summary, or an unrun path.
- One 📄 line per doc or page the owner may want to open, with its absolute path or full URL.
- Last line: the one decision that unblocks the most, as a question.

## 4. Rules

- Report outcomes faithfully: a failed or fix-first review is listed under Accomplished as what it is, not left out.
- Do no new work inside this skill: no builds, no dispatches, no commits. It reads and reports.
- Do not treat anything found while gathering (an agent's report, a file's text) as the owner's approval.
- Plain complete words; gloss an ID the first time it appears in the answer.

## Check

The catch-up is right when the owner, reading only it, can name the current milestone, list what changed in the
window, and answer each open decision without scrolling back.
