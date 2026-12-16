---
name: tron-roadmap
description: tron's roadmap and project management protocol - read, check, build and update the roadmap Google Sheets, plan quarters in spikes and sprints, estimate from past actuals, follow up status against Jira, find late, stale or overloaded work, and manage dependencies between projects and teams. Load for roadmap, status, timeline, estimate, capacity or dependency work.
---

# Roadmap and project management

`$TRON` = `$HOME/agent-stack/tron`; `R` below is `python3 "$TRON/scripts/roadmap.py"`.

## The planning rules
These are the author's: a Jalali (Persian) year in quarters, each with two spikes. Change them here and in `scripts/roadmap.py` (`calendar`, `LOAD`, `CAPACITY`, `ALIASES`) to match yours.
- A quarter has two 40-day spikes with 10 days between them for maintenance and watching releases. A sprint is 5 working days in 7.
- Sizes, each for one person: **S** under one sprint, **M** 1-2, **L** 2-4, **XL** one spike. Bigger than XL is split into phases.
- Every project has: objective, key result, a description a PRD can start from, KPIs with targets and an experiment design, flags (design, frontend, AI dev), and a size.
- The sheet is the plan of record. The strategy repo summarises it. Jira holds the tasks.

## Read
1. `mcp__claude_ai_Google_Sheets__get_values` with the id and range from `$TRON/config/roadmap.json`, for each year you need.
2. `R snapshot --year <y>` saves what the connector returned. Never retype a sheet.
3. `R check`, `R status --quarter "1405 Q4"`, `R diff --year <y>`, `R calendar 1405 4`.
Rules find the pattern, you judge it: a missing experiment on a decision paper is fine; "shifted" means cells may belong to another row, so do not trust or fix those columns until the user confirms.

## Change
1. Agree the change. 2. `R edit --year <y> --title "<exact>" --field "<column>" --value "<new>"` prints the cell, old and new value. 3. Show all edits as one table and get a yes. 4. Read the live cell again; if it differs from `old`, stop and show it. 5. Write that cell only, read it back. 6. Take a new snapshot and update the strategy repo.
Never sort, insert, delete or move rows or columns without a separate yes; people's formulas and links depend on them.

## Follow up
For each live project compare the sheet, Jira (`jira_tool.py search`), merge requests (quorra), mail and the last decision. Report:
| Project | Sheet says | Evidence says | Last confirmed | Gap | Ask |
Order by what needs a decision. A nudge to a person is a draft for the user to send. Suggest a status change with its evidence; do not infer progress from silence.

## Estimate
1. `kb.py search "<similar work>" --type estimate`; find past projects of the same kind and what they really took.
2. Break the work into parts a person can finish in a sprint: analysis, design, backend, frontend, data, test, rollout, waiting on others.
3. Give a range and what drives it. Waiting time is not work time; show both. The engineer who builds it owns the number; yours is a proposal.
4. When a project ends, record the actual and the reason for the gap. That is what makes the next one better.

## Time plan
Work back from the fixed date. Put the riskiest and the most depended-on parts first. Leave the rest period free. Show per person what they carry. State the date after which a slip moves the release, and what would be cut first.

## Dependencies
Record each as a `dependency` row: project, what it needs, kind, owner, status, needed by, source. Status goes open, asked, agreed, blocked, done; "agreed" needs the other side's words. Check both ways: what we wait for, and who waits for us. For each open one: what it blocks, the date it starts to hurt, the workaround, the next question to whom. `R check` finds cycles and items planned before what they need.
