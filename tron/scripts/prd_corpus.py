#!/usr/bin/env python3
"""Fetch human-written PRDs from Confluence into TRON_HOME/prd-corpus as markdown, with your own login.

  prd_corpus.py fetch [--before 2026-03-01] [--min-chars 5000] [--limit 400]
  prd_corpus.py sections            how often each section heading appears across the corpus

"Human-written" means created before the cut-off date, when AI drafting was not yet in use (an assumption; change the
date, or list page ids under "exclude" in TRON_HOME/prd-corpus.json). Read-only. Nothing is written to the repo.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import urllib.parse
from collections import Counter
from pathlib import Path

SKILL = Path.home() / ".claude" / "skills" / "confluence" / "scripts"


def to_markdown(storage: str) -> str:
    """Confluence storage format to plain markdown: headings, lists and table rows survive, macros and links go."""
    s = re.sub(r"<ac:(?:structured-macro|image|link|emoticon)[^>]*?/>|<ac:parameter.*?</ac:parameter>", "", storage, flags=re.S)
    s = re.sub(r"<h([1-6])[^>]*>(.*?)</h\1>",
               lambda m: f"\n\n{'#' * max(2, int(m[1]))} {' '.join(re.sub('<[^>]+>', '', m[2]).split())}\n", s, flags=re.S)
    s = re.sub(r"<tr[^>]*>(.*?)</tr>", lambda m: "\n| " + " | ".join(
        " ".join(re.sub(r"<[^>]+>", " ", c).split()) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", m[1], re.S)) + " |",
        s, flags=re.S)
    s = re.sub(r"<li[^>]*>", "\n- ", s)
    s = re.sub(r"<(?:p|br|div)[^>]*>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    s = "\n".join(line.rstrip() for line in s.splitlines())
    s = re.sub(r"(?m)^#+\s*$", "", s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def corpus() -> Path:
    return Path(os.environ.get("TRON_HOME", Path.home() / ".tron")) / "prd-corpus"


def fetch(before: str, min_chars: int, limit: int) -> dict:
    sys.path.insert(0, str(SKILL))
    import confluence_query as q
    env = q.load_env()
    base = env.get("DK_CONF_BASE_URL", "").rstrip("/")
    hdr = {"Authorization": q.auth_header(env), "Accept": "application/json"}
    cfg = corpus().with_suffix(".json")
    skip = set(json.loads(cfg.read_text()).get("exclude", [])) if cfg.exists() else set()
    corpus().mkdir(parents=True, exist_ok=True)
    cql = f'type = page and title ~ "PRD" and created < "{before}" order by created asc'
    kept, start, small = set(), 0, 0
    while start < limit:
        d = q.get(f"{base}/rest/api/content/search?" + urllib.parse.urlencode(
            {"cql": cql, "limit": 50, "start": start, "expand": "history,space,body.storage"}), hdr)
        if not d.get("results"):
            break
        for p in d["results"]:
            md = to_markdown(p["body"]["storage"]["value"])
            if len(md) < min_chars or p["id"] in skip:
                small += 1
                continue
            head = {"domain": "prd", "page": p["id"], "space": p["space"]["key"],
                    "author": (p["history"].get("createdBy") or {}).get("displayName", ""),
                    "created": p["history"]["createdDate"][:10]}
            url = base + p["_links"]["webui"]
            (corpus() / f"{p['id']}.md").write_text(
                "---\n" + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in head.items())
                + f"---\n# {p['title']}\n\nSource: {url}\n\n{md}\n", encoding="utf-8")
            kept.add(p["id"])
        start += len(d["results"])
    for f in corpus().glob("*.md"):
        if f.stem not in kept:
            f.unlink()
    return {"kept": len(kept), "skipped_short_or_excluded": small, "folder": str(corpus())}


def sections() -> Counter:
    c: Counter = Counter()
    for f in corpus().glob("*.md"):
        c.update({re.sub(r"[\d.:()\-–]+", " ", h).strip().lower()
                  for h in re.findall(r"^#{2,4}\s+(.+)$", f.read_text(encoding="utf-8"), re.M)})
    return c


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="prd_corpus.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--before", default="2026-03-01")
    f.add_argument("--min-chars", type=int, default=5000)
    f.add_argument("--limit", type=int, default=400)
    sub.add_parser("sections")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        print(json.dumps(fetch(a.before, a.min_chars, a.limit), ensure_ascii=False))
    else:
        for h, n in sections().most_common(60):
            print(n, h)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
