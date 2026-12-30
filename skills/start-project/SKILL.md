---
name: start-project
description: Start a new project from a fleet starter (web = Next.js, python = service) so a proof of concept begins from a working, tested base. Copies the starter, stamps where it came from, renames it, runs its gate and adds the add-ons asked for (Neon database, Auth.js sign-in, Supabase heartbeat, hibernating notice). Use for "/start-project", "start a new project", "scaffold X", "new POC for X".
---

# /start-project <name> [web|python] [add-ons]

```mermaid
flowchart LR
  A["Pick theme folder<br/>and starter"] --> B["Copy and stamp"]
  B --> C["Rename, install,<br/>run the gate"]
  C --> D["Add-ons asked for"]
  D --> E["First commit,<br/>index row"]
```

Proven once by hand, 2026-12-29 (web starter copied, gate green, add-ons applied by `check_starters.py`). Unproven: a real
project started through this skill; a real Neon database or OAuth sign-in.

The source of truth for the commands is `D:/repo/Lib/starters/README.md`. Read it first; if it disagrees with this file,
it wins.

## Steps

1. **Place.** The project goes in `D:/repo/<Theme>/<name>` (themes: `C:/Users/Michael/.claude/CLAUDE.md` section 2), name
   in lowercase kebab-case. Say which theme and why. The folder must be empty or new. A product or service still starts
   with `C:/Users/Michael/.claude/playbooks/product-development.md`: this skill only gives its POC a base.
2. **Copy and stamp.** Run the three commands under "Copy a starter" in the starters README from the new folder (Git
   Bash). They copy the starter without its add-ons, run `git init -b main` and write `.starter.json`.
3. **Rename, install, gate.** Follow README steps 1 and 2. Web: `pnpm install`, `pnpm gate`. Python: venv, install,
   `pytest`. The gate must pass before anything else is added.
4. **Add-ons, only those asked for.** For each, follow `D:/repo/Lib/starters/web/addons/<name>/README.md` exactly and
   add its name to `addons` in `.starter.json`. Run the gate again after each.
   - `database-neon`: the default database for new projects (it wakes itself; Supabase free pauses after about 7 days).
   - `auth-authjs`: sign-in.
   - `supabase-heartbeat` and `hibernating-notice`: only for a project that uses Supabase. The two repository secrets are
     set with `python D:/repo/Lib/starters/scripts/set_heartbeat_secrets.py <project dir>`, which never prints a value.
5. **Finish.** Fill `docs/POC.md`, set `deploymentTier:` in the project's `CLAUDE.md`, make the first commit, and add one
   row for the project to `D:/repo/docs/context/projects.md` and `D:/repo/docs/REPOS.md`.

## Rules

| Rule | Reason |
|---|---|
| Never type, print or pipe a secret value; `.env.example` holds names only | Fleet rule; the heartbeat script exists for this |
| No GitHub remote, Vercel project or database is created without the owner's yes | Outward-facing and account-creating actions |
| Done means the gate passed and the app was opened locally; after a publish, the remote was opened too | Owner 2026-12-29 |
| A gap found in a starter is fixed in `D:/repo/Lib/starters` (its check must pass), not only in the new project | The next project would hit it again |

## Later updates

`git -C D:/repo/Lib/starters diff <commit from .starter.json>..HEAD -- <starter>`; port by hand, then update `commit`.
