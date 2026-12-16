"""tron KB adapter for agent-stack's lib/vecstore: which texts to embed, the keyword ranker, and how to show a hit."""
from __future__ import annotations

import os
import sys
from pathlib import Path

KB = Path(__file__).resolve().parent
for p in (str(KB), str(KB.parents[1] / "lib")):
    if p not in sys.path:
        sys.path.insert(0, p)
import store  # noqa: E402
from vecstore.hybrid import BaseAdapter  # noqa: E402

INSTRUCT = ("Instruct: Given a question from a product manager about a project, roadmap, PRD, dependency or past "
            "decision, retrieve knowledge base entries (product documents, strategy notes, decisions, lessons, "
            "projects, estimates) that help answer it\nQuery: ")


def vec_path() -> Path:
    return Path(os.environ.get("TRON_KB_VECTORS", str(store.db_path()).replace(".sqlite", ".vectors.sqlite")))


def doc_text(title: str, body: str) -> str:
    return f"{title}\n{body}".strip()[:2000]


class TronAdapter(BaseAdapter):
    name = "tron"
    instruct = INSTRUCT
    eval_dir = KB / "eval"

    def __init__(self, conn, domain: str | None = None, public_only: bool = False):
        self.conn = conn
        self.vec_path = vec_path()
        self.domain, self.public_only = domain, public_only

    def entries(self):
        for r in self.conn.execute("SELECT etype, eid, title, body FROM fts"):
            yield r["eid"], r["etype"], doc_text(r["title"], r["body"])

    def rerank_text(self, eid):
        r = self.conn.execute("SELECT title, body FROM fts WHERE eid = ?", (eid,)).fetchone()
        return doc_text(r["title"], r["body"]) if r else None

    def lexical(self, query, etype, limit):
        return store.lexical(self.conn, query, etype, limit, self.domain, self.public_only)

    def keep(self, eid):
        return store._doc_filter(self.conn, eid, self.domain, self.public_only)

    def hydrate(self, eid):
        r = self.conn.execute("SELECT etype, title, substr(body, 1, 160) AS snip FROM fts WHERE eid = ?",
                              (eid,)).fetchone()
        return {"type": r["etype"], "id": eid, "title": r["title"], "snippet": r["snip"]} if r else None


def make(conn=None, **kw) -> TronAdapter:
    return TronAdapter(conn or store.connect(), **kw)
