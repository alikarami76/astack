#!/usr/bin/env python3
"""tron run folders: runs/<date>-<slug>/run.json.

  run_record.py new --slug <kebab> --type <type> --question "<q>" [--mode direct|teammate]
  run_record.py log <dir> '{"set": {...}, "append": {"steps": [...], ...}}'
  run_record.py show <dir>
  run_record.py close <dir> --outcome "<one line>" [--commit]

Every command that takes <dir> also accepts a bare run id. `close` checks the protocol in code: a contract that was
confirmed (contract_confirmed_at) or skipped in the user's own words (contract_skipped), and a verification verdict
for PRDs, solution designs and impact work. With --commit it commits the run folder, kb/export and proposals.
Never put mail or ticket text in a run folder: the repo is shared. Use TRON_HOME (~/.tron) for that.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "kb"))
sys.path.insert(0, str(REPO / "scripts"))
import store  # noqa: E402

TYPES = ("lookup", "kb", "sweep", "follow-up", "brainstorm", "discovery", "prd", "solution", "impact", "roadmap",
         "strategy", "triage")
NEEDS_CONTRACT = ("discovery", "prd", "solution", "impact", "roadmap", "strategy")
NEEDS_VERIFY = ("prd", "solution", "impact")
VERDICTS = ("sustained", "partial", "refuted", "not_run")
LIST_KEYS = ("steps", "subagents", "corrections", "deliverables", "kb_writes", "strategy_writes", "handoffs", "approvals", "proposals",
             "challenges", "decisions")


def runs_dir() -> Path:
    return Path(os.environ.get("TRON_RUNS", REPO / "runs"))


def _now() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def resolve(d) -> Path:
    p = Path(d)
    if (p / "run.json").exists():
        return p
    q = runs_dir() / str(d)
    if (q / "run.json").exists():
        return q
    raise FileNotFoundError(f"no run.json at {d!s} or at runs/{d!s}")


def load(d) -> dict:
    return json.loads((resolve(d) / "run.json").read_text())


def save(d, rj: dict) -> None:
    (resolve(d) / "run.json").write_text(json.dumps(rj, ensure_ascii=False, indent=2) + "\n")


def new(slug: str, rtype: str, question: str, mode: str = "direct") -> Path:
    if rtype not in TYPES:
        raise ValueError(f"type must be one of {TYPES}")
    slug = re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")
    base = f"{_dt.date.today().isoformat()}-{slug}"
    d, i = runs_dir() / base, 2
    while (d / "run.json").exists():
        d, i = runs_dir() / f"{base}-{i}", i + 1
    d.mkdir(parents=True, exist_ok=True)
    rj = {"run_id": d.name, "created_at": _now(), "type": rtype, "mode": mode, "question": question,
          "status": "open", "contract_confirmed_at": None, "contract_skipped": None, "verification": None,
          **{k: [] for k in LIST_KEYS}}
    (d / "run.json").write_text(json.dumps(rj, ensure_ascii=False, indent=2) + "\n")
    return d


def log(d, patch: dict) -> dict:
    rj = load(d)
    for k, v in (patch.get("set") or {}).items():
        rj[k] = v
    for k, v in (patch.get("append") or {}).items():
        rj.setdefault(k, [])
        rj[k] += v if isinstance(v, list) else [v]
    save(d, rj)
    return rj


def check_close(rj: dict) -> list[str]:
    missing = []
    if rj.get("type") in NEEDS_CONTRACT and not (rj.get("contract_confirmed_at") or rj.get("contract_skipped")):
        missing.append("contract: set contract_confirmed_at after the user agreed, or contract_skipped with the "
                       "user's own words")
    if rj.get("type") in NEEDS_VERIFY:
        v = rj.get("verification") or {}
        if v.get("result") not in VERDICTS:
            missing.append(f"verification: set verification.result to one of {VERDICTS}")
        elif v.get("result") == "not_run" and not v.get("reason"):
            missing.append("verification: not_run needs a reason")
    return missing


def _git(*args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)


def commit(rj: dict, d: Path) -> str:
    paths = [str(d.relative_to(REPO)) if d.is_relative_to(REPO) else str(d)]
    paths += [p for p in ("kb/export", "kb/eval", "proposals") if (REPO / p).exists()]
    _git("add", "--", *paths)
    if _git("diff", "--cached", "--quiet", "--", *paths).returncode == 0:
        return "nothing to commit"
    r = _git("commit", "-m", f"tron run {rj['run_id']}: {rj.get('outcome', '')[:120]}", "--", *paths)
    return "committed" if r.returncode == 0 else f"commit failed: {r.stderr.strip()[:200]}"


def close(d, outcome: str, do_commit: bool = False) -> dict:
    d = resolve(d)
    rj = load(d)
    missing = check_close(rj)
    if missing:
        raise ValueError("cannot close: " + "; ".join(missing))
    rj.update(status="closed", closed_at=_now(), outcome=outcome)
    save(d, rj)
    c = store.connect()
    store.upsert(c, "run", {"run_id": rj["run_id"], "date": rj["created_at"][:10], "type": rj["type"],
                            "request": rj["question"], "outcome": outcome,
                            "corrections_count": len(rj.get("corrections") or [])}, origin="run_record")
    store.export(c, "run")
    if do_commit:
        rj["commit"] = commit(rj, d)
    return rj


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="run_record.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new")
    n.add_argument("--slug", required=True)
    n.add_argument("--type", required=True, choices=TYPES)
    n.add_argument("--question", required=True)
    n.add_argument("--mode", default="direct", choices=["direct", "teammate"])
    lg = sub.add_parser("log")
    lg.add_argument("dir")
    lg.add_argument("patch")
    sh = sub.add_parser("show")
    sh.add_argument("dir")
    cl = sub.add_parser("close")
    cl.add_argument("dir")
    cl.add_argument("--outcome", required=True)
    cl.add_argument("--commit", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "new":
            print(new(a.slug, a.type, a.question, a.mode))
        elif a.cmd == "log":
            log(a.dir, json.loads(a.patch))
            print("ok")
        elif a.cmd == "show":
            print(json.dumps(load(a.dir), ensure_ascii=False, indent=2))
        elif a.cmd == "close":
            rj = close(a.dir, a.outcome, a.commit)
            print(json.dumps({k: rj.get(k) for k in ("run_id", "status", "commit")}))
    except (ValueError, FileNotFoundError) as e:
        print(f"run_record.py {a.cmd}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
