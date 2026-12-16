#!/usr/bin/env python3
"""The list: what tron found in mail, tickets, Jira, meetings and the roadmap, waiting for the user's yes.

  intake.py add --file items.json [--dry-run]      [{"source","source_id","kind","title","evidence","proposed_action",...}]
  intake.py list [--all] [--json]                  what waits for a decision now
  intake.py show <id>
  intake.py approve|dismiss <id> --words "<the user's own words>"
  intake.py snooze <id> --until YYYY-MM-DD --words "..."
  intake.py duplicate <id> --of <id|KEY-123> --words "..."
  intake.py done <id> --ref <KEY-123 | ticket id | URL | commit>       only after approval and after the work happened

source: mail | ticket | jira | roadmap | meeting | manual.  kind: requirement | bug | issue | risk | follow-up |
decision | question.  One row per (source, source_id, kind): seeing it again refreshes it and never reopens a
dismissed one. `evidence` is a verbatim quote. `payload` holds the exact draft (Jira fields, reply text).
Data stays in TRON_HOME (~/.tron); it is never written to the repo.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kb"))
import store  # noqa: E402

NEEDED = ("source", "source_id", "kind", "title", "evidence", "proposed_action")
RANK = {"S1": 0, "S2": 1, "S3": 2, "S4": 3}


def _today() -> str:
    return _dt.date.today().isoformat()


def add(conn, items: list[dict], dry_run: bool = False) -> dict:
    out = {"new": 0, "seen_before": 0, "ids": [], "refused": [], "possible_duplicates": []}
    for it in items:
        missing = [k for k in NEEDED if not str(it.get(k) or "").strip()]
        row = {k: v for k, v in it.items() if k not in ("status", "user_words", "result_ref", "snooze_until")}
        try:
            if missing:
                raise ValueError("missing " + ", ".join(missing))
            store.validate("intake", row)
        except ValueError as e:
            out["refused"].append(f"{str(it.get('title'))[:60]}: {e}")
            continue
        eid = store.make_id("intake", row)
        old = store.get(conn, eid)
        similar = [r for r in store.lexical(conn, row["title"], "intake", 4) if r["id"] != eid]
        if not old and similar:
            out["possible_duplicates"].append({"id": eid, "like": [f"{r['id']} {r['title']}" for r in similar[:3]]})
        out["seen_before" if old else "new"] += 1
        out["ids"].append(eid)
        if dry_run:
            continue
        row["last_seen"] = _today()
        if not old:
            row.update(status="new", first_seen=_today())
        store.upsert(conn, "intake", row)
    if not dry_run:
        store.export(conn, "intake")
    return out


def _set(conn, eid: str, **change) -> dict:
    r = store.get(conn, eid)
    if not r or r["type"] != "intake":
        raise ValueError(f"no list item {eid}")
    row = {k: r[k] for k in store.TYPES["intake"]["cols"]} | change
    store.upsert(conn, "intake", row)
    store.export(conn, "intake")
    return store.get(conn, eid)


def decide(conn, eid: str, status: str, words: str, until: str = "", of: str = "") -> dict:
    if not (words or "").strip():
        raise ValueError("a decision needs the user's own words (--words)")
    change = {"status": status, "user_words": words}
    if status == "snoozed":
        change["snooze_until"] = _dt.date.fromisoformat(until).isoformat()
    if of:
        change["result_ref"] = of
    return _set(conn, eid, **change)


def done(conn, eid: str, ref: str) -> dict:
    r = store.get(conn, eid)
    if not r or r.get("status") != "approved":
        raise ValueError("only an approved item can be done")
    if not (ref or "").strip():
        raise ValueError("done needs a reference to what was made (--ref)")
    return _set(conn, eid, status="done", result_ref=ref)


def waiting(conn, today: str | None = None) -> list[dict]:
    today = today or _today()
    rows = [r for r in store.rows(conn, "intake")
            if r["status"] == "new" or (r["status"] == "snoozed" and (r["snooze_until"] or "") <= today)]
    return sorted(rows, key=lambda r: (RANK.get(r.get("severity") or "", 9), r.get("first_seen") or "", r["id"]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="intake.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--file", required=True)
    a.add_argument("--dry-run", action="store_true")
    ls = sub.add_parser("list")
    ls.add_argument("--all", action="store_true")
    ls.add_argument("--json", action="store_true")
    for c in ("show", "approve", "dismiss", "snooze", "duplicate", "done"):
        s = sub.add_parser(c)
        s.add_argument("id")
        if c == "done":
            s.add_argument("--ref", required=True)
        elif c != "show":
            s.add_argument("--words", required=True)
        if c == "snooze":
            s.add_argument("--until", required=True)
        if c == "duplicate":
            s.add_argument("--of", required=True)
    args = ap.parse_args(argv)
    conn = store.connect()
    try:
        if args.cmd == "add":
            r = add(conn, json.loads(Path(args.file).read_text(encoding="utf-8")), args.dry_run)
            print(json.dumps(r, ensure_ascii=False, indent=1))
            return 1 if r["refused"] else 0
        if args.cmd == "list":
            rows = store.rows(conn, "intake") if args.all else waiting(conn)
            if args.json:
                print(json.dumps(rows, ensure_ascii=False))
            else:
                for r in rows:
                    print(f"{r['id']}  [{r['status']}] {r.get('severity') or '-'} {r['kind']}  {r['title']}"
                          f"  ({r['source']} {r['source_id']})  -> {r['proposed_action']}")
                print(f"{len(rows)} item(s)")
            return 0
        if args.cmd == "show":
            r = store.get(conn, args.id)
        elif args.cmd == "done":
            r = done(conn, args.id, args.ref)
        else:
            status = {"approve": "approved", "dismiss": "dismissed", "snooze": "snoozed"}.get(args.cmd, args.cmd)
            r = decide(conn, args.id, status, args.words, getattr(args, "until", ""), getattr(args, "of", ""))
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0
    except ValueError as e:
        print(f"intake.py {args.cmd}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
