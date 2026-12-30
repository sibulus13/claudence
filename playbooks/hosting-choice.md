# Hosting choice (where a new app's database and backend live)

Cue: a new app needs a database, an app goes offline or loses priority, or a managed free slot is full.

```mermaid
flowchart LR
  B{"earns a<br/>slot?<br/>(rule 1)"} -->|"no"| N["Neon free"]
  B -->|"yes"| D{"slot<br/>free?"}
  D -->|"yes"| S["Supabase free"]
  D -->|"no"| E["demote one,<br/>or go Pro"]
```

AWS sits outside this flow: rule 4.

## Rules

1. **Supabase holds at most 2 active projects.** A slot goes to an app that both needs Supabase features and has real users or is the current top priority.
2. **Everything else goes on Neon free** (100 projects, sleeps after 5 idle minutes, wakes on the next query).
3. **An app with user data is not migrated to save a slot.** Demote an app with no real usage instead. If both slot holders have real users, pay for Supabase Pro before migrating either.
4. **AWS only when a requirement forces it**: the client's own account or compliance, a long-running worker, a private network, or usage past the managed plans. Then use a managed database (Aurora Serverless with pause at zero, or RDS), never a self-run Postgres on a server.
5. **Demotion is a pause, not a delete.** A paused Supabase project can be restored for 90 days. Take a backup first. Deleting needs the owner's explicit yes.
6. **Keep the app portable** so rules 1 to 5 stay cheap: plain Postgres SQL migrations, one `DATABASE_URL`, sign-in through Auth.js unless Supabase sign-in is the reason for the slot, and the timer behind one HTTP route any scheduler can call.

## Scorecard (re-check prices before deciding; checked 2026-12-29)

Sizes are S, M, L, XL. Prices in US dollars per month.

| option | running cost | build | upkeep | spin-up | risk | choose when |
|---|---|---|---|---|---|---|
| Supabase free | 0, 2 active projects, pauses after 7 idle days | S | S | S | a paused demo; the slot limit | slot holder per rule 1 |
| Supabase Pro | 25 for the first project, about 10 for each further one | S | S | S | a fixed bill before revenue | a third app has real users and needs Supabase features |
| Neon free | 0, 100 projects | S (M if the app used Supabase sign-in, storage or timer) | S | S | no built-in timer or sign-in; first query after sleep is slow | the default for everything else |
| AWS managed database | Aurora Serverless: storage only while paused; RDS smallest: about 12 plus storage; new accounts get 100 to 200 in credits for 6 months | M | M | M | bill surprises, network and access setup are ours | rule 4 |
| AWS self-run Postgres on a server | about 5 to 15 | L | L | L | backups, patches, security and outages are all ours | not recommended; no case found yet |

## Factors to score for one project

Score each S to XL, in the project's own decision row:

1. Users and data today (none, test, real). Real data makes migration risk L.
2. Supabase features in use (sign-in, storage, realtime, timer, secret store). Each one is rework on any other host.
3. Timer need. Without Supabase: a job on an always-on machine, or a paid scheduler.
4. Running cost against revenue. Before the first paying client: free plans only.
5. Who pays when it breaks at night. Managed means the provider; AWS self-run means us.
6. Exit cost. Plain Postgres and SQL migrations keep it at S.

## Record

One row in the repo's `docs/DECISIONS.md`: the option, the factor scores, and the trigger to revisit (first real user, slot freed, free limit reached).

Sources: Neon free plan limits (neon.com/faqs/free-plan-limits-and-quotas), Supabase billing FAQ (supabase.com/docs/guides/platform/billing-faq), Supabase paused projects (supabase.com/docs/guides/platform/paused-projects), Aurora Serverless pause at zero (docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html), AWS free plan terms (aws.amazon.com/free/terms).
