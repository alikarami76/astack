# Where everything lives

Fill in the paths for your own setup.

| What | Where | How |
|---|---|---|
| Strategy repo | `$HOME/strategy` | your notes on strategy, roadmap, decisions, projects and open questions; its own README says where each fact goes |
| Roadmap sheets | `$TRON/config/roadmap.json` | read with a Google Sheets connector, then `roadmap.py snapshot` |
| Feature documentation | listed in `$TRON/kb/local_sources.json` | in `kb.py recall`; gaps go to quorra |
| Human-written PRDs | `~/.tron/prd-corpus/` | in `kb.py recall`; refresh with `scripts/prd_corpus.py fetch` |
| Confluence or your wiki | your own skill or connector | dry run, show, approve, write, read back |
| Jira | your own command, `TRON_JIRA_CMD` | reading is free; show a new issue before you create it |
| Email and calendar | a mail connector | read only |
| Tickets | your own command, `TRON_TICKETS_CMD` | reading is free; a reply or status change needs a yes |
| Personal board | `$TRON/config/board.json` | `scripts/board.py` and the `tron-board` skill; the user's own to-dos, not team tasks |
| The list, briefs, snapshots | `~/.tron/` | private; never copied into a repo |

**People and owners:** use only names found in the strategy repo, the sheet or Jira.
