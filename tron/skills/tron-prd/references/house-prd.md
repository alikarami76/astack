# The house PRD

A starting structure. Replace it with your own after reading PRDs that people on your team wrote: `scripts/prd_corpus.py fetch` collects them and `sections` counts their headings.

| # | Section | What good ones contain |
|---|---|---|
| 1 | Metadata and change history | writer, team, other teams, status, requester, links; a dated change table |
| 2 | Frame | strategy axis, company objective, success metric, estimated impact, delivery date |
| 3 | Problem | how it works today, step by step, including the manual parts and who does them; then each pain point with its cause and a real example |
| 4 | Supporting data | questions and answers with the number and its window; interviews; benchmarks; assumptions marked |
| 5 | Goals and success metrics | business goal, key result, value today, target; plus guardrails that must not get worse |
| 6 | Users | each role, what it can do now, why, what changes for it. Include internal roles |
| 7 | Proposed solution | options and why the others lost; then user stories by area with priority |
| 8 | Requirements | per story: the rule, the fields, the states, exact error text, acceptance criteria, a worked example |
| 9 | Edge cases | from `edge-cases.md`, only those that apply, each with the decided behaviour |
| 10 | Out of scope | what is left out and why |
| 11 | Designs | links, old against new |
| 12 | Technical notes | systems touched, data sources, load, jobs, migration, permissions, monitoring |
| 13 | Dependencies | what is needed, from whom, by when, agreed or not |
| 14 | Constraints and risks | risk, early sign, what we do |
| 15 | Open questions | question, who answers it, by when, what it blocks |
| 16 | Rollout | phases, pilot group, experiment, what to watch in the first days, stop and rollback rule |
| 17 | Reviewers and checklist | reviewers by role, sign-off |

Numbering: `FR-1`, `FR-2` (functional), `NFR-1` (speed, limits, access). An id is never reused.

## What makes the human ones useful
- They describe the current process in enough detail that an outsider could run it by hand.
- They define terms where they are used: what counts as an "active user", which field, which condition.
- They give small worked examples: "this page has 4 slots; 2 are filled; the column shows 2".
- They write the actual message the user sees, and say what the user should do next.
- They say how filters combine (AND between groups, OR inside one).
- They admit what is undecided, in place.

## What to fix, because the human ones often lack it
- targets with no value for today, or a metric with a question mark;
- no guardrail, no rollback rule;
- acceptance criteria that repeat the requirement;
- impact with no source;
- what happens to data that already exists when the rule changes.

## What gives away a generated PRD. Remove it
- sentences that fit any product; a benefit nobody measured; three adjectives in a row;
- every section the same length; a risk table of generic risks;
- requirements that restate the goal ("the system should be user-friendly");
- invented personas, quotes, dates or percentages;
- headings kept with nothing decided under them. Say `TBD` and who decides.
