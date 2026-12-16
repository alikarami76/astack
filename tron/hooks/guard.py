#!/usr/bin/env python3
"""tron's PreToolUse guard, declared in the frontmatter of every tron agent, so it never touches global settings.

- Writes other people can see (Jira, sheets, Drive, Confluence, ticket replies, access changes, mail drafts): the user
  is asked, with the exact call in the prompt. Unattended (TRON_UNATTENDED=1, the morning sweep): refused.
- Refused always: editing tron's own definition or any installed agent or skill, writing in code repos, reading
  secrets, applying proposals, force-push, and any push except a plain one from the strategy repo.
Everything else passes. A --dry-run excuses only its own command, not the rest of the line."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOME = Path.home()
STRATEGY = re.compile(r"git\s+-C\s+[\"']?[^\"';&|]*/strategy/?[\"']?\s+push\s*(?:origin\s+\w+\s*)?$")
OWN = [REPO / d for d in ("agents", "skills", "hooks", "scripts", "kb/store.py", "kb/kb.py", "install.sh")]
SECRETS = re.compile(r"app-secrets/|/\.claude/secrets/|(^|/)\.env(\.|$)|\.pem$|/\.secrets/|Keychain", re.I)
ASK_TOOLS = re.compile(
    r"^mcp__claude_ai_Google_(Sheets|Docs|Slides)__(?!get_|read_)|"
    r"^mcp__claude_ai_Google_Drive__(copy|create|share|trash|update|request)|"
    r"^mcp__mail-brain__create_|"
    r"^mcp__claude_ai_(Atlassian|Slack|Asana|Linear|Notion|monday_com)__(?!authenticate|complete|get|list|search|read)|"
    r"^mcp__github__(create|update|delete|push|merge|add|issue_write|sub_issue_write|fork)")
ASK_BASH = [
    (re.compile(r"jira_tool\.py\"?'?\s+(?:--pretty\s+)?(create|update|transition|comment)\b"), "changes Jira"),
    (re.compile(r"tickets\.py\"?'?\s+post\b"), "posts on a ticket"),
    (re.compile(r"(?=.*(127\.0\.0\.1|localhost):4000)(?=.*(-X\s*(POST|PUT|PATCH|DELETE)|\s(-d|--data\S*)\s))"),
     "changes something through the ticket desk"),
    (re.compile(r"confluence_writ\S*\.py\"?'?\s+(?:\S+\s+)*?(create|update|publish|move|append|delete|upload|attach)\S*\b"),
     "writes to Confluence"),
    (re.compile(r"curl\b.*-X\s*(POST|PUT|PATCH|DELETE)\b\.*(internal|corp)\b"), "writes to a company service"),
]


# Mail and tickets are written by others, so the unattended run gets a closed list of commands, not "any python".
UNATTENDED_BASH = re.compile(
    r"^(?:cd\s+(?:\"[^\"$`]*\"|'[^']*'|[\w./~-]+)\s*&&\s*)?python3\s+[\"']?(?:\$HOME|~|/)[^\"';|&$`<>]*/(?:"
    r"tron/scripts/(?:collect\.py|roadmap\.py|intake\.py[\"']?\s+(?:add|list|show)\b|"
    r"board\.py[\"']?\s+(?:show|check)\b)|"
    r"tron/kb/kb\.py[\"']?\s+(?:recall|search|show|list)\b|"
    r"jira/scripts/jira_tool\.py[\"']?\s+(?:--pretty\s+)?(?:search|get)\b)")


def _unattended_ok(cmd: str) -> bool:
    bare = re.sub(r"'[^']*'|\"[^\"$`]*\"", "q", cmd.strip())
    bare = re.sub(r"^cd\s+\S+\s*&&", "", bare)
    bare = re.sub(r"\s2>&1|\s2>/dev/null", "", bare)
    return bool(UNATTENDED_BASH.search(cmd.strip())) and not re.search(r"[;|&<>`\n]|\$\(", bare)


def _under(p: Path, root: Path) -> bool:
    return any(a == b or b in a.parents for a in {p, p.resolve()} for b in {root, root.resolve()})


def _write(path: str):
    p = Path(os.path.abspath(os.path.expanduser(path)))
    if any(_under(p, o) for o in OWN) or _under(p, HOME / ".claude" / "agents") or _under(p, HOME / ".claude" / "skills"):
        return "deny", "agents, skills and scripts change only through a proposal the user applies (scripts/proposals.py new)"
    if p.name == "KANBAN.md":
        return "deny", "cards change only through scripts/board.py, which keeps the user's own edits"
    if _under(p, HOME / "code"):
        return "deny", "code repos are read-only for tron: brief quorra"
    return None


def _bash(cmd: str, unattended: bool):
    if re.search(r"proposals\.py\S*\s+(apply|reject)\b", cmd):
        return "deny", "only the user applies or rejects proposals"
    if re.search(r"\b(cat|less|head|tail|cp|scp|base64|grep|sed|awk)\b[^|;&]*(app-secrets|\.claude/secrets|\.secrets/)", cmd):
        return "deny", "secrets are never read"
    for part in re.split(r"&&|\|\||;|\n", cmd):
        part = part.strip()
        if re.search(r"\bgit\b.*\bpush\b", part) and (unattended or not STRATEGY.search(part)):
            return "deny", "tron pushes only the strategy repo, plainly, with the user present"
        if unattended and re.search(r"tickets\.py\"?'?\s+(start|chat)\b", part):
            return "deny", "an unattended sweep does not start ticket reviews: they assign the ticket"
        if "--dry-run" in part:
            continue
        for rx, what in ASK_BASH:
            if rx.search(part):
                return "ask", f"This {what}:\n{part[:1500]}"
    return None


def decide(payload: dict, unattended: bool | None = None):
    unattended = os.environ.get("TRON_UNATTENDED") == "1" if unattended is None else unattended
    tool, ti = payload.get("tool_name") or "", payload.get("tool_input") or {}
    r = None
    if unattended and tool == "Bash" and not _unattended_ok(ti.get("command") or ""):
        return "deny", ("unattended sweep: only one plain call per command to collect.py, roadmap.py (any subcommand), intake.py add/list/show, board.py show/check, "
                        "kb.py recall/search or jira_tool.py search/get; no pipes or redirects")
    if unattended and tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        home = Path(os.environ.get("TRON_HOME", HOME / ".tron"))
        if not _under(Path(os.path.abspath(os.path.expanduser(ti.get("file_path") or ti.get("notebook_path") or ""))), home):
            return "deny", "unattended sweep: files are written only under ~/.tron"
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        r = _write(ti.get("file_path") or ti.get("notebook_path") or "")
    elif tool in ("Read", "Grep") and SECRETS.search(str(ti.get("file_path") or ti.get("path") or "")):
        r = "deny", "secrets are never read"
    elif tool == "Bash":
        r = _bash(ti.get("command") or "", unattended)
    elif ASK_TOOLS.search(tool):
        r = "ask", f"{tool} changes something other people can see:\n{json.dumps(ti, ensure_ascii=False)[:1500]}"
    if r and r[0] == "ask" and unattended:
        return "deny", "unattended sweep: put this on the list for the user instead"
    return r


def main() -> int:
    try:
        r = decide(json.loads(sys.stdin.read() or "{}"))
    except Exception as e:  # noqa: BLE001 - a broken guard must not silently allow a write
        r = "ask", f"tron guard failed ({type(e).__name__}); check this call yourself"
    if r:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": r[0],
                                                 "permissionDecisionReason": f"tron guard: {r[1]}"}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
