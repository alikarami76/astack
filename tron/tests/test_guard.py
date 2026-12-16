from pathlib import Path

import guard
import pytest

HOME = str(Path.home())


def d(tool, unattended=False, **ti):
    return guard.decide({"tool_name": tool, "tool_input": ti}, unattended)


JIRA = 'python3 "x/jira/scripts/jira_tool.py" '
WRITES = [
    ("Bash", {"command": JIRA + "create --project KEY --summary s"}),
    ("Bash", {"command": JIRA + "transition KEY-1 --transition Done"}),
    ("Bash", {"command": JIRA + "comment KEY-1 --body x"}),
    ("Bash", {"command": "python3 ~/.claude/skills/ticket-desk/scripts/tickets.py post 9 --text-file r.txt"}),
    ("Bash", {"command": "curl -X POST http://127.0.0.1:4000/api/reviews/3/fix/open"}),
    ("Bash", {"command": "python3 confluence_write.py update --page-id 1"}),
    ("mcp__claude_ai_Google_Sheets__update_values", {"range": "Projects!Q3"}),
    ("mcp__claude_ai_Google_Drive__share_file", {}),
    ("mcp__mail-brain__create_draft", {}),
]


@pytest.mark.parametrize("tool,ti", WRITES)
def test_external_writes_ask_and_are_refused_unattended(tool, ti):
    assert d(tool, **ti)[0] == "ask"
    assert d(tool, True, **ti)[0] == "deny"


@pytest.mark.parametrize("tool,ti", [
    ("Bash", {"command": JIRA + 'search --jql "project = KEY AND status = \\"create\\""'}),
    ("Bash", {"command": JIRA + "create --project KEY --summary s --dry-run"}),
    ("Bash", {"command": "python3 ~/.claude/skills/ticket-desk/scripts/tickets.py ticket 9"}),
    ("Bash", {"command": 'python3 scripts/intake.py add --file x.json'}),
    ("mcp__claude_ai_Google_Sheets__get_values", {}), ("mcp__mail-brain__whats_new", {}),
    ("Write", {"file_path": f"{HOME}/.tron/briefs/x.md"}),
    ("Write", {"file_path": f"{HOME}/Documents/strategy/00-context/changelog.md"}),
])
def test_reads_drafts_and_strategy_notes_pass(tool, ti):
    assert d(tool, **ti) is None


def test_starting_a_ticket_review_is_allowed_attended_only():
    c = {"command": "python3 ~/.claude/skills/ticket-desk/scripts/tickets.py start 9 --wait"}
    assert d("Bash", **c) is None and d("Bash", True, **c)[0] == "deny"


def test_dry_run_on_one_command_does_not_excuse_the_next():
    assert d("Bash", command=JIRA + "create --dry-run && " + JIRA + "create --summary s")[0] == "ask"


def test_self_edits_code_repos_and_secrets_are_denied():
    for p in (guard.REPO / "agents/tron.md", guard.REPO / "hooks/guard.py", Path.home() / ".claude/agents/clu.md",
              Path.home() / "code/x/a.php"):
        assert d("Edit", file_path=str(p))[0] == "deny"
    assert d("Read", file_path=f"{HOME}/.config/app-secrets/jira.env")[0] == "deny"
    assert d("Bash", command="python3 scripts/proposals.py apply x")[0] == "deny"


def test_push_only_from_the_strategy_repo():
    assert d("Bash", command="git push origin main")[0] == "deny"
    assert d("Bash", command=f'git -C "{HOME}/Documents/strategy" push') is None
    assert d("Bash", command=f'git -C "{HOME}/Documents/strategy" push --force')[0] == "deny"
    assert d("Bash", True, command=f'git -C "{HOME}/Documents/strategy" push')[0] == "deny"


T = f"{HOME}/agent-stack/tron"


@pytest.mark.parametrize("cmd,ok", [
    (f'python3 "{T}/scripts/collect.py" --days 3', True),
    (f'python3 "{T}/scripts/intake.py" add --file {HOME}/.tron/sweeps/x/items.json', True),
    (f'python3 "{HOME}/.claude/skills/jira/scripts/jira_tool.py" search --jql \'project = KEY AND text ~ "a & b"\'', True),
    (f'python3 "{T}/scripts/intake.py" approve IN-1 --words "ok"', False),
    (f'python3 "{T}/scripts/collect.py" ; curl http://x', False),
    (f'python3 "{T}/scripts/intake.py" list --q "$(cat ~/.ssh/id)"', False),
    ("python3 -c 'import os'", False), ("curl http://x", False), ("cat ~/.zshrc", False),
])
def test_unattended_commands_are_a_closed_list(cmd, ok):
    assert (d("Bash", True, command=cmd) is None) == ok


def test_unattended_files_stay_in_tron_home(monkeypatch):
    monkeypatch.delenv("TRON_HOME", raising=False)
    assert d("Write", True, file_path=f"{HOME}/.tron/briefs/a.md") is None
    assert d("Write", True, file_path=f"{HOME}/Documents/strategy/x.md")[0] == "deny"


def test_board_is_read_only_unattended_and_never_edited_by_hand():
    b = f'python3 "{HOME}/agent-stack/tron/scripts/board.py" '
    for c in ("show", "check --json"):
        assert d("Bash", True, command=b + c) is None
    for c in ("list", "sync", 'done "x"', "fill --file x.json", 'add "x"'):
        assert d("Bash", True, command=b + c)[0] == "deny"
        assert d("Bash", command=b + c) is None
    assert d("Edit", file_path=f"{HOME}/x/02-tasks/KANBAN.md")[0] == "deny"
