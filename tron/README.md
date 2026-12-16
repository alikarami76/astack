# tron

The product and project management agent. It writes PRDs, shapes ideas, keeps the strategy repo and the roadmap sheets current, follows up projects, and watches mail, tickets and Jira for new work. It brings in clu (data), quorra (code), flynn (design) and rinzler (testing) instead of doing their jobs.

```
tron                      talk to it directly
/tron <brief>             from any session or agent
/tron sweep               what is new in mail, tickets, Jira and the roadmap
/tron list                go through the list waiting for your yes
/tron board               your kanban board: size, status, due, next step, and what needs attention
/tron prd <project>       write or review a PRD
/tron grill me on <idea>  one hard question at a time
/tron status 1405 Q4      sheet against evidence, gaps and who to ask
```

## What it may do by itself
| Without asking | Only after your yes to the exact text or value |
|---|---|
| read everything it has access to; draft; put items on the list; investigate your own or unassigned tickets; update, commit and push the strategy repo by its rules | Jira issues, sheet cells, Confluence pages, ticket replies and status, mail drafts, cards on your board |

A hook in every tron agent enforces this (`hooks/guard.py`). It also stops tron from editing itself, writing in code repos, reading secrets and force-pushing. In the unattended morning run everything in the right column is refused, and only a short list of read and list commands works, because mail and tickets are written by other people.

## Parts
| Path | What |
|---|---|
| `agents/` | tron, and its researcher, writer, challenger, sweeper and curator |
| `skills/` | the protocol (`tron-core`) and one skill each for PRDs, brainstorming, roadmap, and sweep and triage |
| `kb/` | searchable memory, keywords and vectors: method notes, strategy and feature excerpts you list in `kb/local_sources.json`, human PRDs, lessons, decisions, dependencies, estimates against actuals |
| `scripts/intake.py` | the list: evidence required, duplicates flagged, dismissed items stay dismissed |
| `scripts/board.py` | your Obsidian kanban board: cards stay short, details live in their notes; keeps your own edits |
| `scripts/roadmap.py` | snapshot, check, diff, status, calendar, and the exact cell for an edit |
| `scripts/collect.py` | Jira and tickets for the sweep; a source that fails is named |
| `scripts/prd_corpus.py`, `prd_check.py` | human-written PRDs to learn from; mechanical checks on a draft |
| `scripts/schedule.sh` | the morning sweep: `run`, `install`, `uninstall`, `status` |
| `config/roadmap.json` | which sheets |
| `config/board.json` | where the board is |

Private data (the list, briefs, sheet snapshots, PRD text, the store) lives in `~/.tron/` and never enters this repo.

## Setup
```
python3 scripts/prd_corpus.py fetch     # needs the Confluence login
python3 kb/kb.py init && python3 kb/kb.py ingest-all
scripts/schedule.sh install             # optional
python3 -m pytest -q
```
Fill in `config/roadmap.json` and `kb/local_sources.json` first. Sheets come through a Google Sheets connector and mail through a mail connector; sign in to those in Claude Code. Set `TRON_JIRA_CMD` and `TRON_TICKETS_CMD` to your own read commands (see `scripts/collect.py`); without them the sweep names those sources as not read.
