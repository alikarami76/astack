#!/usr/bin/env python3
"""Collect the sources a script can read for the sweep: Jira and the ticket queue. Mail, calendar and the
sheets come through connectors, so the sweeper agent reads those itself.

  collect.py [--days 3] [--only jira,tickets]      writes TRON_HOME/sweeps/<date>/<source>.json and summary.json

TRON_JIRA_CMD and TRON_TICKETS_CMD replace the two commands. The first is called with
`search --jql <q> --limit <n>` and prints {"issues": [...]}; the second with `sweep` and prints {"<group>": [...]}.
Read-only. A source that fails is recorded as failed, with the reason; it is never reported as "nothing new".
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
JIRA = HOME / ".claude" / "skills" / "jira" / "scripts" / "jira_tool.py"
TICKETS = HOME / ".claude" / "skills" / "ticket-desk" / "scripts" / "tickets.py"
PROJECT = os.environ.get("TRON_JIRA_PROJECT", "KEY")


def _cmd(var: str, script: Path) -> list[str]:
    if os.environ.get(var):
        return shlex.split(os.environ[var])
    if not script.exists():
        raise FileNotFoundError(f"{script} is missing; install it or set {var}")
    return [sys.executable, str(script)]


def _json(cmd: list[str], timeout: int) -> dict:
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        tail = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["no output"]
        raise RuntimeError(tail[0][:200]) from None
    if isinstance(out, dict) and out.get("error"):
        raise RuntimeError(str(out["error"])[:200])
    return out


def jira(days: int) -> dict:
    def q(jql, n=60):
        return _json([*_cmd("TRON_JIRA_CMD", JIRA), "search", "--jql", jql, "--limit", str(n)], 90)["issues"]
    return {"changed": q(f"project = {PROJECT} AND updated >= -{days}d ORDER BY updated DESC"),
            "stale_in_progress": q(f'project = {PROJECT} AND statusCategory = "In Progress" AND updated <= -14d '
                                   "ORDER BY updated ASC"),
            "open_bugs": q(f"project = {PROJECT} AND issuetype = Bug AND statusCategory != Done ORDER BY created DESC")}


def tickets() -> dict:
    return _json([*_cmd("TRON_TICKETS_CMD", TICKETS), "sweep"], 420)


def run(sources: dict, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for name, fn in sources.items():
        try:
            data = fn()
            (out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
            summary[name] = {"ok": True, "file": str(out / f"{name}.json"),
                             "counts": {k: len(v) for k, v in data.items() if isinstance(v, list)}}
        except Exception as e:  # noqa: BLE001 - any failure is the result for that source
            summary[name] = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}"}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="collect.py")
    ap.add_argument("--days", type=int, default=3)
    ap.add_argument("--only", default="jira,tickets")
    a = ap.parse_args(argv)
    every = {"jira": lambda: jira(a.days), "tickets": tickets}
    out = Path(os.environ.get("TRON_HOME", HOME / ".tron")) / "sweeps" / _dt.date.today().isoformat()
    print(json.dumps(run({k: every[k] for k in a.only.split(",") if k in every}, out), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
