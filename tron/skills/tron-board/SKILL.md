---
name: tron-board
description: tron's protocol for the user's personal kanban board (Obsidian, To Do / In Progress / Done) - show it, add, start, finish and archive cards, keep size, status, due date, next step, checklist, links and log on each card, fill in missing details, and suggest moves from what mail, tickets, Jira and the roadmap show. Load for "board", "kanban", "my tasks", "to-do", "start X", "X is done", "what am I working on".
---

# The board

`$TRON` = `$HOME/agent-stack/tron`; `B` is `python3 "$TRON/scripts/board.py"`. Where the board is: `$TRON/config/board.json`. It holds the user's own work, all contexts. Team work stays in Jira and the roadmap.

## Suggest first
You change the board when the user asks for it, or says yes to the exact change. Evidence that work moved (a release note went out, a Jira issue closed) is a suggestion, with its source. One yes covers the cards it names. Commits and pushes of the board are already authorised: the script makes them. An unattended run only reads: `B show`, `B check`.

## A card
The title is a short action that starts with the project. Everything else goes in the card's note, through the fields. The plugin shows the first four on the card.

| Field | Rule |
|---|---|
| `--size` | S up to a day, M 2 to 5 working days, L more. The user's own effort, not the team's. Your guess gets a `?` until the user confirms it |
| `--status` | one line on where it stands: "waiting for <person>", "blocked: <by what>", "draft ready". Not the lane's name |
| `--due` | a date the user gave or a source states. Never guess one |
| `--next` | the next action the user can take |
| `--why`, `--todo`, `--link` | the purpose; checklist steps; Jira key, ticket id, mail subject and date, PRD, folder |
| `--tag` | the context, such as `work` or `personal` |

No mail or ticket text in a note: name it and link it. The board may be pushed to a remote repo.

## Commands
`B list` syncs, then shows the board. `B show` only shows it. `B add "<title>" --tag <t> [fields]`, `B set "<words from the title>" [fields]`, `B start|done|remove "<words>"`, `B move "<words>" todo`. `--dry-run` first when you are not sure. If several cards match, ask which. If it prints `conflict` or `PUSH FAILED`, tell the user; never edit the file by hand and never force.

## From the list to the board
A yes to a list item that leaves work for the user becomes a card: look for an existing card first (`B show`) and update that one. Put the list id in `--link`. What another person or agent does is not a card, unless the user has to follow it up; then the status is "waiting for <person>". Items without an answer stay off the board.

## Filling in details
1. `B show --json`, and read the notes that exist.
2. Look for each card's facts: the list, Jira, the roadmap snapshot, mail, the strategy repo, the project's folder. Nothing found: leave the field out and say so.
3. Write `~/.tron/board/<date>-details.json` for `B fill`. Show the user all of it as a table, with the source of each fact. After the yes: `B fill --file <it> --dry-run`, then without it. It never overwrites a field or text that is already there.

## Keeping it true (in the sweep and when asked)
`B check` finds overdue, due within 3 days, 7 days in progress without a change, unticked in Done, and cards without a size. "No change" is about the card, not the work: look for evidence before calling it stuck. Then compare cards with today's evidence and suggest at most 5 changes: card, change, why, source.

## Showing it
Three tables, In Progress first: card, size, status, due, next. Then what needs attention, at most 5 lines. Done: the last 7 days only.
