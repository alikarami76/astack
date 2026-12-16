"""tron knowledge store. Stdlib plus agent-stack's lib/vecstore for text normalisation.

Derived rows (doc, topic) are rebuilt from markdown and never exported. Curated rows are exported to
kb/export/<type>.jsonl, except the intake list: it holds mail and ticket text, so it is exported under TRON_HOME
(~/.tron). The database itself also lives there, because it indexes private text. Ids are hashed from each type's
natural key, so writing the same thing twice updates one row."""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LIB = REPO.parent / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))
from vecstore import config as _vcfg  # noqa: E402  (pure Python: no numpy, no model)
from vecstore.normalize import normalize as _normalize  # noqa: E402

SCHEMA = Path(__file__).with_name("schema.sql")

TYPES: dict[str, dict] = {
    "doc": dict(table="docs", prefix="doc", key=["source", "heading"], derived=True,
                cols=["kind", "domain", "source", "heading", "body", "sources", "private", "meta", "as_of"],
                text=["heading", "domain", "body"]),
    "topic": dict(table="topics", prefix="top", key=["name"], derived=True,
                  cols=["name", "summary", "seed_file", "entries"], text=["name", "summary"]),
    "lesson": dict(table="lessons", prefix="les", key=["rule"],
                   cols=["rule", "why", "trigger_quote", "applies_to", "run_id"],
                   text=["rule", "why", "trigger_quote", "applies_to"]),
    "decision": dict(table="decisions", prefix="dec", key=["statement"],
                     cols=["statement", "quote", "date", "source", "project", "run_id"],
                     text=["statement", "quote", "project", "source"]),
    "project": dict(table="projects", prefix="prj", key=["title"],
                    cols=["title", "year", "quarter", "stage", "owner", "summary", "links", "next_step", "run_id"],
                    text=["title", "summary", "stage", "owner", "next_step"]),
    "dependency": dict(table="dependencies", prefix="dep", key=["project", "needs"],
                       cols=["project", "needs", "kind", "owner", "status", "needed_by", "note", "source", "run_id"],
                       text=["project", "needs", "kind", "owner", "note"]),
    "estimate": dict(table="estimates", prefix="est", key=["project", "task"],
                     cols=["project", "task", "size", "estimate_days", "actual_days", "reason", "source", "run_id"],
                     text=["project", "task", "size", "reason"]),
    "run": dict(table="runs_index", prefix="run", key=["run_id"],
                cols=["run_id", "date", "type", "request", "outcome", "corrections_count"],
                text=["run_id", "type", "request", "outcome"]),
    "intake": dict(table="intake", prefix="itk", key=["source", "source_id", "kind"], local=True,
                   cols=["source", "source_id", "kind", "title", "summary", "evidence", "severity", "proposed_action",
                         "payload", "related", "status", "user_words", "snooze_until", "result_ref", "first_seen",
                         "last_seen"],
                   text=["title", "summary", "evidence", "source_id", "related"]),
}
PREFIX_TO_TYPE = {v["prefix"]: k for k, v in TYPES.items()}
CURATED = tuple(t for t, s in TYPES.items() if not s.get("derived"))
DEP_KINDS = ("project", "team", "data", "design", "tech", "legal", "finance", "vendor")
DEP_STATUS = ("open", "asked", "agreed", "blocked", "done")
SIZES = ("S", "M", "L", "XL")
INTAKE_SOURCES = ("mail", "ticket", "jira", "roadmap", "meeting", "manual")
INTAKE_KINDS = ("requirement", "bug", "issue", "risk", "follow-up", "decision", "question")
INTAKE_STATUS = ("new", "approved", "done", "dismissed", "duplicate", "snoozed")


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def _norm(v) -> str:
    return re.sub(r"\s+", " ", str(v if v is not None else "")).strip().lower()


def nz(text) -> str:
    """Farsi/Arabic normalisation of indexed text and queries; VECSTORE_NORMALIZE=0 turns it off."""
    return _normalize(text) if _vcfg.normalizing() else ("" if text is None else str(text))


def make_id(etype: str, row: dict) -> str:
    spec = TYPES[etype]
    natural = "|".join(_norm(row.get(k)) for k in spec["key"])
    return f"{spec['prefix']}_{hashlib.sha1(natural.encode()).hexdigest()[:12]}"


def db_path() -> Path:
    return Path(os.environ.get("TRON_KB_DB", home() / "kb.sqlite"))


def home() -> Path:
    """Per-user data that must never reach the repo: the intake list, the PRD corpus, snapshots and briefs."""
    return Path(os.environ.get("TRON_HOME", Path.home() / ".tron"))


def export_dir(etype: str | None = None) -> Path:
    if etype and TYPES[etype].get("local"):
        return home() / "export"
    return Path(os.environ.get("TRON_KB_EXPORT", REPO / "kb" / "export"))


def connect(path: str | None = None) -> sqlite3.Connection:
    p = Path(path) if path else db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA.read_text())
    return conn


def validate(etype: str, row: dict) -> None:
    if etype not in TYPES:
        raise ValueError(f"unknown type {etype}; expected one of {sorted(TYPES)}")
    if not isinstance(row, dict):
        raise ValueError("row must be an object")
    if any(not _norm(row.get(k)) for k in TYPES[etype]["key"]):
        raise ValueError(f"empty natural key for {etype}: needs {TYPES[etype]['key']}")
    if etype == "lesson" and not _norm(row.get("trigger_quote")):
        raise ValueError("a lesson needs trigger_quote: the user's exact words")
    for et, col, allowed in (("dependency", "kind", DEP_KINDS), ("dependency", "status", DEP_STATUS),
                             ("estimate", "size", SIZES), ("intake", "source", INTAKE_SOURCES),
                             ("intake", "kind", INTAKE_KINDS), ("intake", "status", INTAKE_STATUS)):
        if etype == et and row.get(col) not in (None, "") and row[col] not in allowed:
            raise ValueError(f"{col} must be one of {allowed}, got {row[col]!r}")
    if etype == "estimate":
        for col in ("estimate_days", "actual_days"):
            if row.get(col) not in (None, ""):
                float(row[col])


def _title(etype: str, row: dict) -> str:
    return str(row.get(TYPES[etype]["text"][0]) or row.get(TYPES[etype]["key"][0]) or "")


def _fts_put(conn, etype: str, eid: str, row: dict) -> None:
    conn.execute("DELETE FROM fts WHERE eid = ?", (eid,))
    body = " ".join(str(row.get(c) or "") for c in TYPES[etype]["text"][1:])
    body += " " + " ".join(json.loads(row.get("tags") or "[]"))
    conn.execute("INSERT INTO fts(etype, eid, title, body) VALUES (?,?,?,?)",
                 (etype, eid, nz(_title(etype, row)), nz(body)))


def _write(conn, etype: str, merged: dict) -> None:
    spec = TYPES[etype]
    cols = ["id", *spec["cols"], "tags", "origin", "created_at", "updated_at"]
    conn.execute(f"INSERT OR REPLACE INTO {spec['table']} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                 [merged.get(c) for c in cols])


def upsert(conn, etype: str, row: dict, origin: str = "tron", tags: list[str] | None = None,
           commit: bool = True) -> str:
    row = dict(row)
    validate(etype, row)
    spec = TYPES[etype]
    eid = make_id(etype, row)
    cur = conn.execute(f"SELECT * FROM {spec['table']} WHERE id = ?", (eid,)).fetchone()
    merged = dict(cur) if cur else {"id": eid, "created_at": _now(), "tags": "[]", "origin": origin}
    changed = cur is None
    for c in spec["cols"]:
        v = row.get(c)
        if v is not None and v != "":
            nv = v if isinstance(v, (int, float)) else (
                json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else str(v).strip())
            if merged.get(c) != nv:
                merged[c], changed = nv, True
    new_tags = json.dumps(sorted(set(json.loads(merged.get("tags") or "[]")) | set(tags or [])), ensure_ascii=False)
    if new_tags != merged.get("tags"):
        merged["tags"], changed = new_tags, True
    if changed:
        merged["updated_at"] = _now()
        merged["origin"] = merged.get("origin") or origin
        _write(conn, etype, merged)
        _fts_put(conn, etype, eid, merged)
    if commit:
        conn.commit()
    return eid


def delete(conn, eid: str, commit: bool = True) -> None:
    etype = PREFIX_TO_TYPE.get(eid.split("_", 1)[0])
    if not etype:
        return
    conn.execute(f"DELETE FROM {TYPES[etype]['table']} WHERE id = ?", (eid,))
    conn.execute("DELETE FROM fts WHERE eid = ?", (eid,))
    if commit:
        conn.commit()


def get(conn, eid: str) -> dict | None:
    etype = PREFIX_TO_TYPE.get(eid.split("_", 1)[0])
    if not etype:
        return None
    r = conn.execute(f"SELECT * FROM {TYPES[etype]['table']} WHERE id = ?", (eid,)).fetchone()
    return dict(r) | {"type": etype} if r else None


def rows(conn, etype: str, **where) -> list[dict]:
    q, params = f"SELECT * FROM {TYPES[etype]['table']} WHERE 1=1", []
    for k, v in where.items():
        if v is not None:
            q += f" AND {k} = ?"
            params.append(v)
    return [dict(r) for r in conn.execute(q + " ORDER BY updated_at DESC", params)]


STOPWORDS = set("""a an the of to in on for by with and or is are was were be it this that from at as when not no
how what which why do does can should our we you
از به در که را با این آن و چه برای های ها یا تا هر است نمی می""".split())


def fts_query(q: str) -> str:
    terms = [t for t in re.findall(r"\w+", nz(q).lower(), flags=re.UNICODE) if t not in STOPWORDS]
    return " OR ".join(f'"{t}"*' if len(t) >= 3 else f'"{t}"' for t in dict.fromkeys(terms))


def _doc_filter(conn, eid: str, domain: str | None, public_only: bool) -> bool:
    """Domain filters keep only docs of that domain; public_only drops docs marked private (curated rows stay)."""
    if not (domain or public_only):
        return True
    if not eid.startswith("doc_"):
        return not domain
    r = conn.execute("SELECT domain, private FROM docs WHERE id = ?", (eid,)).fetchone()
    if not r:
        return False
    if domain and r["domain"] != domain:
        return False
    return not (public_only and r["private"])


def lexical(conn, query: str, etype: str | None = None, k: int = 10, domain: str | None = None,
            public_only: bool = False) -> list[dict]:
    fq = fts_query(query)
    if not fq:
        return []
    sql = ("SELECT etype, eid, title, snippet(fts, 3, '[', ']', '…', 14) AS snip, bm25(fts, 0, 0, 3.0, 1.0) AS score "
           "FROM fts WHERE fts MATCH ?" + (" AND etype = ?" if etype else "") + " ORDER BY score LIMIT ?")
    pool = k * 4 if (domain or public_only) else k
    out = []
    for r in conn.execute(sql, [fq, *([etype] if etype else []), pool]):
        if _doc_filter(conn, r["eid"], domain, public_only):
            out.append({"type": r["etype"], "id": r["eid"], "title": r["title"], "snippet": r["snip"],
                        "score": r["score"]})
            if len(out) >= k:
                break
    return out


def export(conn, etype: str | None = None) -> list[str]:
    written = []
    for t in [etype] if etype else list(CURATED):
        if t not in CURATED:
            continue
        data = [dict(r) for r in conn.execute(f"SELECT * FROM {TYPES[t]['table']} ORDER BY id")]
        d = export_dir(t)
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{t}.jsonl"
        lost = _ids(p) - {r["id"] for r in data}
        if lost:
            raise RuntimeError(f"export would drop {len(lost)} {t} row(s) that exist only in {p}; "
                               "run `kb.py rebuild` first")
        p.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in data),
                     encoding="utf-8")
        written.append(str(p))
    return written


def _ids(p: Path) -> set[str]:
    if not p.exists():
        return set()
    return {json.loads(line)["id"] for line in p.read_text(encoding="utf-8").splitlines() if line.strip()}


def restore_curated(conn) -> int:
    n = 0
    for t in CURATED:
        f = export_dir(t) / f"{t}.jsonl"
        if not f.exists():
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                _write(conn, t, r)
                _fts_put(conn, t, r["id"], r)
                n += 1
    conn.commit()
    return n


def stats(conn) -> dict:
    out = {t: conn.execute(f"SELECT COUNT(*) FROM {s['table']}").fetchone()[0] for t, s in TYPES.items()}
    out["doc_by_kind"] = {r[0]: r[1] for r in conn.execute("SELECT kind, COUNT(*) FROM docs GROUP BY kind")}
    out["doc_private"] = conn.execute("SELECT COUNT(*) FROM docs WHERE private != ''").fetchone()[0]
    out["doc_uncited"] = conn.execute("SELECT COUNT(*) FROM docs WHERE sources = '[]' AND kind = 'seed'").fetchone()[0]
    return out
