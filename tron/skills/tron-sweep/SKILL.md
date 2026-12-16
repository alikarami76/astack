---
name: tron-sweep
description: tron's watch and triage protocol - sweep email, calendar, tickets (through your ticket tool), Jira and the roadmap for new requirements, bugs, issues, risks and stalled work; keep one de-duplicated list that waits for the user's yes; triage bugs with evidence; answer tickets through your ticket tool or turn them into Jira tasks. Load for "sweep", "what's new", "the list", ticket handling, bug triage or task creation.
---

# Watch, triage, act

`$TRON` = `$HOME/agent-stack/tron`; `I` is `python3 "$TRON/scripts/intake.py"`. Everything here stays in `~/.tron/`. Run one plain command per call, with the full path and no pipes: the unattended run refuses anything else.

## The sweep
1. **Tickets and Jira:** `python3 "$TRON/scripts/collect.py" --days 3` (allow 8 minutes). Read `summary.json`, then the files of the sources that worked.
2. **Mail and calendar** (a mail connector; `mail-brain` is the example here): `sync_status` first; if the last sync is over 3 hours old, say so in the brief. Then `whats_new` (since the last brief), `calendar_changes`, and `list_items` once each for `issue`, `missing_requirement` and `deadline` with `limit: 30` and `min_confidence: medium` (for deadlines also `due_before` in 7 days). The unfiltered lists are too long to read, and they start with old items: `whats_new` decides what is new. If an output is still cut off, narrow it and say what you left out. Open a thread (`get_thread`) only when its quote is not enough to judge.
3. **Roadmap:** load `mcp__claude_ai_Google_Sheets__get_values` with ToolSearch if it is not loaded, read each sheet in `config/roadmap.json` and snapshot it (`tron-roadmap`), then check. One command at a time, all allowed unattended: `python3 "$TRON/scripts/roadmap.py" snapshot --year <y>` (it finds what the connector just returned), `... diff --year <y>`, `... check`.
4. **Judge.** Keep what is about the user's product, or asks the user for something. Drop newsletters, thanks, and what Jira or the list already has. Search Jira for the same thing before calling it new: `jira_tool.py search --jql 'project = KEY AND text ~ "<words>"'`.
5. **List.** Run `I list` first and leave out anything already on it, even when the source or wording differs; say in the brief what changed about it instead. Then write `~/.tron/sweeps/<date>/items.json` and run `I add --file <it>`. Per item:
   `source` (exactly one of mail, ticket, jira, roadmap, meeting, manual), `source_id` (mail thread id, ticket id, Jira key, roadmap title), `kind` (requirement, bug, issue, risk, follow-up, decision, question), `title`, `summary`, `evidence` (verbatim quote, original language), `severity` (S1 money or sales stopped, S2 many affected or a deadline, S3 limited, S4 minor), `related`, `proposed_action` (one of: create Jira task, add to roadmap, answer ticket, reply by mail, ask someone, investigate, close, watch), `payload` (the draft, if short).
   Merge what `possible_duplicates` points at. The same request by mail and ticket is one item with both ids in `related`.
6. **Board.** `python3 "$TRON/scripts/board.py" check` and `... show`: compare the user's cards with what you found. Suggest, never change (`tron-board`).
7. **Brief.** `~/.tron/briefs/<date>.md`, one page:
   - sources not read, and why (or "all sources read");
   - **Decide today**: at most 7, most urgent first, each with the proposed action and item id;
   - **New**: requirements, bugs, issues;
   - **Late or stuck**: project or task, since when, who is waiting;
   - **Board**: at most 5 suggested changes to cards, each with the reason and the source;
   - **Today**: meetings that need preparation, deadlines in 3 days.
   Leave out an empty part. If nothing needs the user, say that in one line.

## The list with the user
`I list`. Go through it most urgent first, a few at a time: what it is, the quote, what you would do, what it costs to wait. Record the answer in their words: `I approve|dismiss|snooze|duplicate <id> --words "..."`. Do only what was approved, then `I done <id> --ref <key or link>`. Work that falls to the user also gets a card on the board (`tron-board`).

## Tickets
Use your ticket skill (set `TRON_TICKETS_CMD`, see `scripts/collect.py`). In short:
1. `sweep`, then sort each ticket: access, issue, waiting, other team, a teammate's.
2. An issue ticket that is the user's or unassigned: investigate it with your ticket skill (if that assigns the ticket, never in an unattended run). Check the claims its answer rests on against live data.
3. Then one of: **reply** (exact text and target status, the user's yes, post, read back); **task** (below), with a reply that says it is logged and promises no date; **route** to the team that owns it.
4. The same complaint three times is a product problem: put one `issue` on the list with the ticket ids and the count, and suggest a size check by clu.

## Bug triage
1. **Real?** Reproduce or trace it: quorra for code, clu for live rows. Expected behaviour comes from the PRD or the feature docs. "Works as built but surprises people" is a requirement, not a bug.
2. **Size:** who is affected, since when, how much money, still happening? A number from clu or "unknown".
3. **Severity** is the harm. **Priority** is when to fix it, and the user decides it.
4. **Known?** Jira, the list, rinzler's bug records.
5. Rinzler verifies before anything S1 or S2 is filed. If money is being lost now, tell the user at once, before the paperwork.

## Creating a task
Draft it, show it, get a yes, then `jira_tool.py create` (`--dry-run` first), read it back, and link it to its project, PRD and ticket. One task is one outcome a person can finish in a sprint.
```
Summary: <verb + object, under 80 characters>
Why: <the problem and who has it, with the link>
What: <the behaviour wanted; for a bug: steps, expected, actual, since when>
Done when: <checks someone can run>
Out of scope: <if it could be misread>
Depends on: <keys, teams>
Evidence: <PRD section, query, ticket id, screenshot>
```
Leave assignee, estimate and date empty unless the user gave them. No personal data in a task.

## The morning run
`scripts/schedule.sh install` runs the sweep on working days at 08:30 (edit the days in the script) with `TRON_UNATTENDED=1`: it reads, lists and writes the brief, and the hook refuses everything else. `scripts/schedule.sh status` shows the last result.
