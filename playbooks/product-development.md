# Product development: prove it first (how to POC an app)

```mermaid
flowchart TD
  I[Intake: problem, value or fun, objective] --> R[Riskiest assumption + pass bar]
  R --> E[Check what exists]
  E --> P[Cheapest test, then POC in a time box]
  P --> G{Bar met by the stop date?}
  G -->|no| K[Kill or change the idea]
  G -->|yes| B[Only now: spec, harden, scale]
```

Owner's standard, 2026-11-08; intake and objective table added 2026-11-23 from
`D:/repo/docs/reports/2026-11-23-poc-practice.md:1`. Read this before starting any new product, service, platform or large
feature. It runs before `/dark-factory` or a full spec. Bug fixes, config and small changes skip it.

A POC (proof of concept) shows an idea can work. It is not a prototype (something people can handle), a pilot (live, a few
real users) or an MVP (the smallest thing that tests demand). Say which one you are building.

## Steps

1. **Intake.** Ask the owner; write the answers on one page, `<repo>/docs/POC.md`. "Unknown" is an allowed answer and
   becomes an assumption to test. No code before this page exists.
   1. Who has the problem? Name the narrowest group, or say "me".
   2. What is the problem, in their words, and when does it bite?
   3. How bad is it: what do they use or pay for today instead?
   4. Value or fun? If value: whose, and how would we know?
   5. Objective: pick ONE primary from the table below. A second objective is `later`.
   6. Strategy: how does this project serve that objective (who finds it, what happens next, what it leads to)?
   7. Why you, why now, and who tried before?
   8. Appetite: hours and dollars you would spend before knowing. Not an estimate, a limit.
   9. One-line vision. Every requirement traces to it.
2. **Riskiest assumption and the bar.** List what must be true (wanted, usable, buildable, worth it). Pick the one with
   the least evidence that would kill the idea. Write the pass bar before any test, as a number and a date: "at least X of
   Y will do Z by <date>".
3. **Core use cases.** At most 5, each with a pass and a fail condition.
4. **Check what exists.** Local research first, then GitHub, web and community threads. Prefer running an existing product
   over writing one, and say which sources could not be searched.
5. **Cheapest test first.** If the riskiest assumption is about people, test it without code: a conversation about what they
   did last time, a fake door, or doing it by hand. If it is about feasibility, go to step 6.
6. **POC.** Build or configure only what runs the use cases, on one real case, end to end. Time box, stop date, spend cap.
   It is throwaway unless step 7 says otherwise. No real user data, no secrets in code, nothing public without sign-in
   checked.
7. **Decide, and record it** in `docs/POC.md`: bar met or not, the evidence, then kill, change or invest. Not done by the
   stop date means stop, unless the owner extends it once with a new date. If investing: say rebuild or promote the POC code.

## Objective sets the test

Our synthesis; no outside source gives this mapping.

| Objective | The POC must show | Counts as evidence | Does not count |
|---|---|---|---|
| Monetization | someone pays | a pre-payment, a paid pilot, a signed intent | compliments, waitlist sign-ups |
| Growth | people come back and bring others | use in week 2, referrals | sign-ups, launch-day traffic |
| Outreach or reputation | strangers engage | replies, inbound contacts, outside contributors | stars, likes from friends |
| Valuation | a steady curve | weekly growth in revenue or active users | one spike |
| Learning | the skill was gained | the named skill used on a real case | finishing the app |
| Fun | you enjoyed it | you still want to work on it | none needed; set a time limit only |

A fun or learning project skips steps 2 and 5 but keeps the appetite and the stop date. Do not judge a fun project as a
business, or excuse a business as fun: changing the objective is a new intake.

## Pitfalls and their guards

| Pitfall (most reported first) | Guard |
|---|---|
| Building what nobody has asked for | intake 1-3; step 5 before step 6 |
| The POC quietly becomes production | throwaway by default; step 7 names rebuild or promote |
| An AI-built prototype looks finished but is not | done means a real path ran end to end, with the evidence kept |
| Security holes in AI-built apps | step 6: no real data, no secrets, sign-in checked before outsiders |
| Fake validation | the "does not count" column |
| Overbuilding (sign-in, infrastructure, polish) | tag each requirement `POC`, `later` or `never` |
| Testing the easy part | step 2 picks the assumption that kills the idea |
| No bar, no time box, never killing | bar and stop date written first; stop is the default |

## Pushback (the owner asked for it)

While there is no revenue, tag each requirement `POC`, `later` or `never`, and say so when the owner asks for detail that no
core use case needs. Give the evidence and a recommendation, then respect the owner's call.

- No framework or general language before a third real instance needs it.
- No migration of something that works until the replacement has passed its POC.
- Documents cost attention: one page per step at most.

## Limits

A POC shows that something can work. Only people show that it is wanted: for anything meant to earn money, customer
discovery comes first or alongside (`D:/repo/docs/research_notes/solo-founder-playbook-2026-10-28.md:1`). Past a point
more validation stops paying off: when the bar is met, build.
