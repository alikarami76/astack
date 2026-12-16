#!/usr/bin/env python3
"""Roadmap rules in code. Reads the two roadmap sheets as snapshots; never writes a sheet itself.

  roadmap.py snapshot --year 1405      save what the Sheets connector just returned in this session (no retyping)
  roadmap.py snapshot --year 1405 --file values.json
  roadmap.py check [--year Y] [--quarter "1405 Q4"] [--json]     missing fields, sizes, overdue, overload, order
  roadmap.py calendar 1405 4           the two 40-day spikes and the rest period
  roadmap.py status [--quarter "1405 Q4"]                        one line per project
  roadmap.py diff --year 1405          what changed between the last two snapshots
  roadmap.py edit --year 1405 --title "<exact>" --field Status --value "..." [--expect "<old>"]
                                       the exact cell, old and new value, to show the user before any write

Sheet ids and ranges: TRON config/roadmap.json. Snapshots: TRON_HOME/roadmap/<year>/<timestamp>.json.
Sizes are the user's: S under one sprint, M 1-2, L 2-4, XL one spike, each for one person.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MONTHS = {m: i + 1 for i, m in enumerate(
    ("farvardin", "ordibehesht", "khordad", "tir", "mordad", "shahrivar", "mehr", "aban", "azar", "dey", "bahman",
     "esfand"))}
ALIASES = {
    "year": ["Year"], "quarter": ["Quarter"], "title": ["Title"], "description": ["Description"],
    "objective": ["Objective (1406)", "Objective (H2 1405 OKR)", "Objectives"],
    "key_result": ["Key Result", "Key Results"], "kpis": ["KPIs and Targets"], "experiment": ["Experiment Design"],
    "design": ["Needs Design", "Design"], "frontend": ["Frontend Changes", "Frontend"], "ai": ["AI Dev"],
    "size": ["Size (S/M/L/XL)"], "priority": ["Priority"], "product": ["Product PIC"], "tech": ["Tech PIC"],
    "status": ["Status"], "progress": ["Progress %"], "deadline": ["Final Deadline"], "spike": ["Spike"],
    "depends": ["Depends On"], "prd": ["PRD"], "impact": ["Impact Analysis Report Link"],
}
REQUIRED = ("objective", "key_result", "description", "kpis", "experiment", "design", "frontend", "ai", "size")
LOAD = {"S": 1.0, "M": 2.0, "L": 4.0, "XL": 40 / 7}  # sprints at the top of each size
CAPACITY = 2 * 40 / 7  # two 40-day spikes of 7-day sprints


def to_gregorian(jy: int, jm: int, jd: int) -> _dt.date:
    jy += 1595
    days = -355668 + 365 * jy + (jy // 33) * 8 + ((jy % 33) + 3) // 4 + jd
    days += (jm - 1) * 31 if jm < 7 else (jm - 7) * 30 + 186
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    return _dt.date(gy, 1, 1) + _dt.timedelta(days=days)


def calendar(jy: int, q: int) -> dict:
    """Spike 1 is days 1-40 of the quarter, rest is the next 10 days, spike 2 runs to the end of the quarter."""
    start = to_gregorian(jy, 3 * q - 2, 1)
    end = (to_gregorian(jy, 3 * q + 1, 1) if q < 4 else to_gregorian(jy + 1, 1, 1)) - _dt.timedelta(days=1)
    d = _dt.timedelta
    return {"spike1": (start, start + d(days=39)), "rest": (start + d(days=40), start + d(days=49)),
            "spike2": (start + d(days=50), end)}


def deadline(text: str, year: int) -> _dt.date | None:
    """The last Jalali day-month in the cell; earlier ones are kept in the sheet as history."""
    hits = re.findall(r"(\d{1,2})\s+([A-Za-z]+)", text or "")
    good = [(int(d), MONTHS[m.lower()]) for d, m in hits if m.lower() in MONTHS and 1 <= int(d) <= 31]
    return to_gregorian(year, good[-1][1], good[-1][0]) if good else None


def parse(values: list[list]) -> list[dict]:
    header = [str(h).strip() for h in values[0]]
    cols = {f: [header.index(n) for n in names if n in header] for f, names in ALIASES.items()}
    out = []
    for i, r in enumerate(values[1:], start=2):
        # a field can live in two columns (the 1405 sheet has an old and a new objective): the first filled one wins
        cell = {f: next((str(r[c]).strip() for c in cs if c < len(r) and str(r[c]).strip()), "") for f, cs in cols.items()}
        if cell["title"]:
            out.append({**cell, "row": i, "has": {f for f, cs in cols.items() if cs}})
    return out


def _quarters(r: dict) -> list[tuple[int, int]]:
    if not r["year"].isdigit():
        return []
    return [(int(r["year"]), int(q)) for q in re.findall(r"Q([1-4])", r["quarter"])]


def finished(r: dict) -> bool:
    p = re.match(r"\d+", r["progress"])
    return r["status"].startswith("17") or bool(p and int(p.group()) >= 100)


def _size(r: dict) -> str:
    return (re.match(r"(XL|S|M|L)\b", r["size"]) or [""])[0]


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 2 and not re.fullmatch(r"q[1-4]|14\d\d", w)}


def _resolve(dep: str, rows: list[dict]) -> dict | None:
    same = next((r for r in rows if r["title"].lower() == dep.lower()), None)
    if same:
        return same
    want = _words(dep)
    best, score = None, 0.0
    for r in rows:
        have = _words(r["title"])
        s = len(want & have) / max(1, min(len(want), len(have)))
        if s > score:
            best, score = r, s
    return best if score >= 0.6 else None


def check(rows: list[dict], today: _dt.date | None = None) -> list[dict]:
    today = today or _dt.date.today()
    out: list[dict] = []

    def add(kind, title, detail, row=None):
        out.append({"kind": kind, "title": title, "detail": detail, "row": row})

    live = [r for r in rows if not finished(r) and not r["status"].startswith("18")]
    for r in rows:
        own = {q for _, q in _quarters(r)}
        named = re.match(r"(14\d\d)?\s*Q([1-4])", r["spike"])  # "S1 to Q2 S1" starts in the row's own quarter
        if own and named and (int(named[2]) not in own or named[1] not in (None, r["year"])):
            add("shifted", r["title"], f"row is {r['quarter']} but its spike cell says '{r['spike'][:40]}': the columns "
                "may have moved against the rows", r["row"])
    for r in live:
        missing = [f for f in REQUIRED if f in r["has"] and not r[f]]
        if missing:
            add("missing", r["title"], "missing " + ", ".join(missing), r["row"])
        if r["size"] and not _size(r) and r["size"].upper() != "TBD":
            add("size", r["title"], f"size '{r['size']}' is not S, M, L or XL", r["row"])
        if r["deadline"] and r["year"].isdigit():
            d = deadline(r["deadline"], int(r["year"]))
            if d and d < today:
                add("overdue", r["title"], f"due {d.isoformat()}, progress {r['progress'] or 'not recorded'}, "
                    f"status {r['status'] or 'not recorded'}", r["row"])
    load: dict[tuple, float] = {}
    for r in live:
        qs = _quarters(r)
        for who in {w.strip() for w in re.split(r"[,/\n]", r["tech"]) if w.strip()}:
            for q in qs:
                load[(who, *q)] = load.get((who, *q), 0) + LOAD.get(_size(r), 0) / len(qs)
    for (who, y, q), n in sorted(load.items()):
        if n > CAPACITY + 0.01:
            add("overload", f"{who} {y} Q{q}", f"about {n:.1f} sprints of work for {CAPACITY:.1f} sprints of time")
    graph: dict[str, list[str]] = {}
    for r in live:
        for dep in [d.strip() for d in r["depends"].split(";") if d.strip()]:
            t = _resolve(dep, [x for x in rows if x is not r])
            if not t:
                add("unknown-dependency", r["title"], f"'{dep}' matches no project on the sheets", r["row"])
                continue
            graph.setdefault(r["title"], []).append(t["title"])
            mine, theirs = _quarters(r), _quarters(t)
            if mine and theirs and min(theirs) > min(mine) and not finished(t):
                add("late-dependency", r["title"], f"needs '{t['title']}', planned later ({t['year']} {t['quarter']})",
                    r["row"])

    def reaches(a, goal, seen):
        return any(n == goal or (n not in seen and reaches(n, goal, seen | {n})) for n in graph.get(a, []))
    for t in graph:
        if reaches(t, t, set()):
            add("cycle", t, "depends on itself through " + " -> ".join(graph[t]))
    return out


def _col(n: int) -> str:
    s = ""
    n += 1
    while n:
        n, m = divmod(n - 1, 26)
        s = chr(65 + m) + s
    return s


def edit(values: list[list], title: str, field: str, new: str, expect: str | None = None, tab: str = "Projects") -> dict:
    header = [str(h).strip() for h in values[0]]
    if field not in header:
        raise ValueError(f"no column '{field}'; columns: {', '.join(header)}")
    t, c = header.index("Title"), header.index(field)
    hits = [i for i, r in enumerate(values[1:], start=2) if len(r) > t and str(r[t]).strip() == title.strip()]
    if len(hits) != 1:
        raise ValueError(f"{len(hits)} rows are titled '{title}'; name one exactly")
    r = values[hits[0] - 1]
    old = str(r[c]) if c < len(r) else ""
    if expect is not None and old.strip() != expect.strip():
        raise ValueError(f"the cell changed since it was read: expected '{expect}', found '{old}'")
    return {"range": f"{tab}!{_col(c)}{hits[0]}", "title": title, "field": field, "old": old, "new": new}


def diff(a: list[list], b: list[list]) -> dict:
    def table(v):
        h = [str(x).strip() for x in v[0]]
        rows: dict[str, dict] = {}
        for r in v[1:]:
            cells = {k: (str(r[i]).strip() if i < len(r) else "") for i, k in enumerate(h)}
            key = cells.get("Title", "")
            while key in rows:
                key += " (again)"
            if cells.get("Title"):
                rows[key] = cells
        return rows
    A, B = table(a), table(b)
    changed = [(t, f, A[t].get(f, ""), v) for t in A if t in B for f, v in B[t].items() if A[t].get(f, "") != v]
    return {"changed": changed, "added": [t for t in B if t not in A], "removed": [t for t in A if t not in B]}


# ---------- snapshots ----------

def config() -> dict:
    p = Path(os.environ.get("TRON_ROADMAP_CONFIG", REPO / "config" / "roadmap.json"))
    if not p.exists():
        raise ValueError(f"no roadmap config at {p}")
    return json.loads(p.read_text())["sheets"]


def snap_dir(year: str) -> Path:
    return Path(os.environ.get("TRON_HOME", Path.home() / ".tron")) / "roadmap" / str(year)


def snapshots(year: str) -> list[Path]:
    return sorted(snap_dir(year).glob("*.json"))


def _result_text(block: dict) -> str:
    c = block.get("content")
    return c if isinstance(c, str) else "".join(x.get("text", "") for x in c or [] if isinstance(x, dict))


def from_transcripts(sheet_id: str, files: list[Path]) -> list[list] | None:
    """The newest full Projects read of this sheet in the given transcripts (a connector result is only visible to
    the model, so it is recovered from the session file instead of being typed out again)."""
    for f in files:
        ids, found = set(), None
        for line in f.open(encoding="utf-8", errors="replace"):
            if sheet_id not in line and not (ids and "tool_result" in line):
                continue
            try:
                content = (json.loads(line).get("message") or {}).get("content")
            except ValueError:
                continue
            for b in content if isinstance(content, list) else []:
                if b.get("type") == "tool_use" and (b.get("input") or {}).get("spreadsheetId") == sheet_id \
                        and re.match(r"'?Projects'?!A1:", str(b["input"].get("range"))):
                    ids.add(b["id"])
                elif b.get("type") == "tool_result" and b.get("tool_use_id") in ids:
                    text = _result_text(b)
                    saved = re.search(r"saved to: (\S.*\.(?:txt|json))", text)
                    if saved and Path(saved.group(1)).exists():
                        text = Path(saved.group(1)).read_text(encoding="utf-8")
                    m = re.search(r'\{"range".*\}', text, re.S)
                    try:
                        v = json.loads(m.group()).get("values") if m else None
                    except ValueError:
                        v = None
                    if v and len(v) > 1 and (found is None or len(v) >= len(found)):
                        found = v
        if found:
            return found
    return None


def recent_transcripts(hours: int = 6) -> list[Path]:
    cut = _dt.datetime.now().timestamp() - hours * 3600
    fs = [p for p in (Path.home() / ".claude" / "projects").rglob("*.jsonl") if p.stat().st_mtime > cut]
    return sorted(fs, key=lambda p: -p.stat().st_mtime)


def load(year: str | None) -> list[dict]:
    rows = []
    for y in config():
        s = snapshots(y)
        if s:
            rows += [{**r, "sheet": y} for r in parse(json.loads(s[-1].read_text()))]
    if not rows:
        raise ValueError("no snapshot yet: read the sheets with the Sheets connector, then `roadmap.py snapshot`")
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="roadmap.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("snapshot", "check", "status", "diff", "edit"):
        s = sub.add_parser(c)
        s.add_argument("--year", required=c in ("snapshot", "diff", "edit"))
        if c in ("check", "status"):
            s.add_argument("--quarter", help='e.g. "1405 Q4"')
            s.add_argument("--json", action="store_true")
        if c == "snapshot":
            s.add_argument("--file")
        if c == "edit":
            for f in ("title", "field", "value"):
                s.add_argument(f"--{f}", required=True)
            s.add_argument("--expect")
    k = sub.add_parser("calendar")
    k.add_argument("jyear", type=int)
    k.add_argument("q", type=int, choices=[1, 2, 3, 4])
    a = ap.parse_args(argv)
    try:
        if a.cmd == "calendar":
            for n, (x, y) in calendar(a.jyear, a.q).items():
                print(f"{n}: {x} to {y} ({(y - x).days + 1} days)")
        elif a.cmd == "snapshot":
            v = json.loads(Path(a.file).read_text()) if a.file else from_transcripts(config()[a.year]["id"],
                                                                                    recent_transcripts())
            v = v.get("values") if isinstance(v, dict) else v
            if not v:
                raise ValueError(f"no read of the {a.year} sheet found in the last 6 hours; call get_values on "
                                 f"{config()[a.year]['id']} range {config()[a.year]['range']} first")
            d = snap_dir(a.year)
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{_dt.datetime.now():%Y-%m-%dT%H%M%S}.json"
            p.write_text(json.dumps(v, ensure_ascii=False))
            print(f"{p} ({len(v) - 1} rows)")
        elif a.cmd == "diff":
            s = snapshots(a.year)
            if len(s) < 2:
                raise ValueError("needs two snapshots")
            print(json.dumps(diff(*(json.loads(p.read_text()) for p in s[-2:])), ensure_ascii=False, indent=1))
        elif a.cmd == "edit":
            s = snapshots(a.year)
            if not s:
                raise ValueError("no snapshot of this sheet")
            cfg = config()[a.year]
            print(json.dumps({"spreadsheetId": cfg["id"], "snapshot": s[-1].stem,
                              **edit(json.loads(s[-1].read_text()), a.title, a.field, a.value, a.expect)},
                             ensure_ascii=False, indent=1))
        else:
            rows = load(a.year)
            want = re.match(r"(14\d\d)\s*Q([1-4])", a.quarter or "")
            sel = [r for r in rows if (not a.year or r["sheet"] == a.year)
                   and (not want or (int(want[1]), int(want[2])) in _quarters(r))]
            if a.cmd == "status":
                if a.json:
                    print(json.dumps([{k: v for k, v in r.items() if k != "has"} for r in sel], ensure_ascii=False))
                for r in [] if a.json else sel:
                    print(f"{r['year']} {r['quarter']}  {r['title']}  | {r['priority'] or '-'} | {_size(r) or '-'} | "
                          f"{r['product'] or '-'} / {r['tech'] or '-'} | {r['status'] or '-'} | {r['progress'] or '-'}"
                          f" | due {' / '.join(r['deadline'].split(chr(10))) or '-'}")
            else:
                titles = {r["title"] for r in sel}
                fs = [f for f in check(rows) if f["title"] in titles or f["kind"] == "overload"]
                if a.json:
                    print(json.dumps(fs, ensure_ascii=False))
                shifted = [f for f in fs if f["kind"] == "shifted"]
                if not a.json and len(shifted) > 3:
                    print(f"shifted: {len(shifted)} rows have a spike cell for another quarter, so the columns after it "
                          f"probably moved against their rows: rows {', '.join(str(f['row']) for f in shifted)}")
                    fs = [f for f in fs if f["kind"] != "shifted"]
                for f in [] if a.json else fs:
                    print(f"{f['kind']}: {f['title']}: {f['detail']}" + (f" (row {f['row']})" if f["row"] else ""))
                if not a.json:
                    print(f"{len(fs)} finding(s)")
    except (ValueError, KeyError) as e:
        print(f"roadmap.py {a.cmd}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
