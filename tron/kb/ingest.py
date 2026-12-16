"""Markdown ingest for the tron KB. Idempotent: unchanged entries stay, changed ones update, vanished ones go.

- seed   kb/seed/<domain>.md      PM method notes, one entry per H2 and H3 section, citations kept
- local  kb/local_sources.json    read-only files outside the repo (strategy repo, feature docs), as excerpts with
                                  the file path as source
- prd    TRON_HOME/prd-corpus     human-written PRDs from Confluence (scripts/prd_corpus.py)
"""
from __future__ import annotations

import glob as _glob
import json
import os
import re
from pathlib import Path

import store

REPO = store.REPO
REF_HEADINGS = re.compile(r"^(sources|references|citations|bibliography|works cited|links|further reading)\b", re.I)
URL = re.compile(r"https?://[^\s)\]>\"'`]+")
MD_LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FOOTNOTE = re.compile(r"\[\^?(\d{1,3})\]")
SRC_CITE = re.compile(r"\(src:\s*([^)]+)\)")
SOURCES_LINE = re.compile(r"^\s*(?:\*\*|_)?(?:sources?|citations?|refs?|evidence)(?:\*\*|_)?\s*:\s*(.+)$", re.I | re.M)
REF_LINE = re.compile(r"^\s*(?:[-*]\s*)?(?:\[\^?(\d{1,3})\]:?|(\d{1,3})[.)])\s+(.*\S)")
LOCAL_EXCERPT = 1200


def seed_dir() -> Path:
    return Path(os.environ.get("TRON_SEED_DIR", REPO / "kb" / "seed"))


def prd_dir() -> Path:
    return store.home() / "prd-corpus"


def local_config() -> Path:
    return Path(os.environ.get("TRON_LOCAL_SOURCES", REPO / "kb" / "local_sources.json"))


# ---------- parsing ----------

def parse_frontmatter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.S)
    if not m:
        return {}, text
    raw, body = m.group(1), text[m.end():]
    try:
        import yaml
        meta = yaml.safe_load(raw) or {}
        if not isinstance(meta, dict):
            meta = {}
    except Exception:  # noqa: BLE001 - no PyYAML or bad YAML: a tolerant key: value reader
        meta = {}
        for line in raw.splitlines():
            k, sep, v = line.partition(":")
            if sep and k.strip() and not k.startswith(" "):
                v = v.split(" #", 1)[0].strip()
                if v.startswith("[") and v.endswith("]"):
                    meta[k.strip()] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
                else:
                    meta[k.strip()] = v.strip("'\"")
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in meta.items()}, body


def headings(text: str) -> list[tuple[int, int, str]]:
    """(line index, level, title) of every ATX heading outside fenced code blocks."""
    out, fence = [], None
    for i, line in enumerate(text.splitlines()):
        s = line.lstrip()
        if s.startswith("```") or s.startswith("~~~"):
            mark = s[:3]
            fence = None if fence == mark else (fence or mark)
            continue
        if fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if m:
            out.append((i, len(m.group(1)), m.group(2).strip()))
    return out


def split_sections(text: str, levels: tuple[int, ...] = (2, 3)) -> tuple[str, list[tuple[list[str], str]]]:
    """(title, [(heading path, body)]): the H1 title and one section per heading whose level is in `levels`.
    Text before the first split heading becomes a section under the title. Deeper headings stay in their
    section's body."""
    lines = text.splitlines()
    hs = headings(text)
    title = next((t for _, lv, t in hs if lv == 1), "")
    cut = [(i, lv, t) for i, lv, t in hs if lv in levels]
    out: list[tuple[list[str], str]] = []
    first = cut[0][0] if cut else len(lines)
    intro = "\n".join(l for j, l in enumerate(lines[:first]) if not any(j == i and lv == 1 for i, lv, _ in hs))
    if intro.strip():
        out.append(([title] if title else [], intro.strip()))
    stack: dict[int, str] = {}
    for n, (i, lv, t) in enumerate(cut):
        stack = {k: v for k, v in stack.items() if k < lv}
        stack[lv] = t
        end = cut[n + 1][0] if n + 1 < len(cut) else len(lines)
        body = "\n".join(lines[i + 1:end]).strip()
        path = ([title] if title else []) + [stack[k] for k in sorted(stack)]
        out.append((path, body))
    return title, out


def parse_refs(text: str) -> dict[str, str]:
    """Numbered references anywhere in the file ("[3]: url", "3. Title, url", "- [3] Title url") -> number: text.
    Only lines inside a references-style section count, so numbered lists in the body are not mistaken for refs."""
    refs: dict[str, str] = {}
    _, secs = split_sections(text, (2, 3))
    for path, body in secs:
        if path and REF_HEADINGS.match(path[-1]):
            for line in body.splitlines():
                m = REF_LINE.match(line)
                if m:
                    refs[m.group(1) or m.group(2)] = m.group(3).strip()
    for line in text.splitlines():  # markdown footnote definitions are refs wherever they are
        m = re.match(r"^\[\^(\d{1,3})\]:\s*(.*\S)", line)
        if m:
            refs[m.group(1)] = m.group(2).strip()
    return refs


def extract_sources(body: str, refs: dict[str, str] | None = None) -> list[str]:
    """Citations in one section: markdown links, bare URLs, numbered refs resolved through `refs`, and
    `(src: id, file:line)` citations. Order kept, duplicates dropped."""
    found: list[str] = []
    for _, url in MD_LINK.findall(body):
        if not url.startswith("#"):
            found.append(url)
    found += URL.findall(MD_LINK.sub(" ", body))
    for num in FOOTNOTE.findall(body):
        r = (refs or {}).get(num)
        if r:
            urls = URL.findall(r) or [u for _, u in MD_LINK.findall(r)]
            found += urls or [r]
    for line in SOURCES_LINE.findall(body):  # "Sources: `path` (note); https://...; Title, 2026"
        for item in re.split(r"\s;\s|;\s+", line):
            item = item.strip().strip(".")
            code = re.findall(r"`([^`]+)`", item)
            if URL.search(item) or MD_LINK.search(item):
                continue  # already collected above
            found += code or ([item[:160]] if item else [])
    for cite in SRC_CITE.findall(body):
        found += [c.strip() for c in cite.split(",") if c.strip() and not re.match(r"^\d+$", c.strip())]
    return list(dict.fromkeys(u.rstrip(".,;") for u in found))


# ---------- writing ----------

def _rel(p: Path) -> str:
    p = Path(p).resolve()
    try:
        return str(p.relative_to(REPO))
    except ValueError:
        home = str(Path.home())
        s = str(p)
        return "~" + s[len(home):] if s.startswith(home) else s


def _entries_for(path: Path, kind: str, domain: str, private: str, levels: tuple[int, ...], excerpt: int | None,
                 extra_meta: dict | None = None, text: str | None = None) -> list[dict]:
    text = path.read_text(encoding="utf-8", errors="replace") if text is None else text
    meta, body = parse_frontmatter(text)
    refs = parse_refs(body)
    title, secs = split_sections(body, levels)
    source = _rel(path)
    seen: dict[str, int] = {}
    file_sources = [str(s) for s in (meta.get("sources") or [])] if isinstance(meta.get("sources"), list) else []
    out = []
    for hpath, sbody in secs:
        if hpath and REF_HEADINGS.match(hpath[-1]):
            continue
        if not re.sub(r"<!--.*?-->", "", sbody, flags=re.S).strip():
            continue  # empty, or only writer markers
        heading = " › ".join(hpath) or Path(path).stem
        seen[heading] = seen.get(heading, 0) + 1
        if seen[heading] > 1:
            heading = f"{heading} ({seen[heading]})"
        cites = extract_sources(sbody, refs)
        m = {**(extra_meta or {}), **({"frontmatter": meta} if meta else {})}
        stored = sbody
        if excerpt and len(sbody) > excerpt:
            stored = sbody[:excerpt].rstrip() + f"\n… (excerpt; {len(sbody)} chars in {source})"
            m["excerpt"] = True
        out.append({"kind": kind, "domain": str(meta.get("domain") or domain), "source": source,
                    "heading": heading, "body": stored, "sources": list(dict.fromkeys(file_sources + cites)),
                    "private": str(meta.get("private") or private or ""), "meta": m,
                    "as_of": str(meta.get("verified_at") or "")})
    return out


def _apply(conn, kind: str, entries: list[dict]) -> dict:
    """Upsert this kind's entries and delete every doc of this kind that the files no longer produce."""
    keep = set()
    for e in entries:
        keep.add(store.upsert(conn, "doc", e, origin=f"{kind}:{e['source']}", commit=False))
    gone = 0
    for r in conn.execute("SELECT id FROM docs WHERE kind = ?", (kind,)).fetchall():
        if r["id"] not in keep:
            store.delete(conn, r["id"], commit=False)
            gone += 1
    conn.commit()
    return {"entries": len(keep), "deleted": gone}


def ingest_seed(conn, root: Path | None = None) -> dict:
    root = Path(root or seed_dir())
    files = sorted(p for p in root.glob("*.md") if not p.name.startswith(("_", ".")) and p.name != "README.md")
    entries, topics = [], []
    for f in files:
        es = _entries_for(f, "seed", f.stem, "", (2, 3), None)
        entries += es
        text = f.read_text(encoding="utf-8", errors="replace")
        _, body = parse_frontmatter(text)
        title, secs = split_sections(body, (2, 3))
        intro = next((b for p, b in secs if len(p) <= 1), "")
        summary = " ".join(re.sub(r"[#>*_`]", "", intro).split())[:400]
        topics.append({"name": f.stem, "summary": (title + ": " if title else "") + summary,
                       "seed_file": _rel(f), "entries": len(es)})
    res = _apply(conn, "seed", entries)
    keep = {store.upsert(conn, "topic", t, origin="seed", commit=False) for t in topics}
    for r in conn.execute("SELECT id FROM topics").fetchall():
        if r["id"] not in keep:
            store.delete(conn, r["id"], commit=False)
    conn.commit()
    uncited = [f"{e['source']} › {e['heading']}" for e in entries if not e["sources"]]
    return {"files": len(files), **res, "topics": len(topics), "uncited": len(uncited), "uncited_sample": uncited[:8]}


def load_local_config(path: Path | None = None) -> list[dict]:
    p = Path(path or local_config())
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8")).get("sources", [])


def ingest_local(conn, cfg: list[dict] | None = None) -> dict:
    cfg = load_local_config() if cfg is None else cfg
    entries, missing, files = [], [], 0
    for item in cfg:
        pat = os.path.expanduser(item.get("path") or item.get("glob") or "")
        matches = sorted(_glob.glob(pat)) if any(c in pat for c in "*?[") else ([pat] if Path(pat).exists() else [])
        if not matches:
            missing.append(item.get("path") or item.get("glob"))
            continue
        for m in matches:
            files += 1
            entries += _entries_for(Path(m), "local", item.get("domain", "local"), item.get("private", ""),
                                    tuple(item.get("levels", (2, 3))), int(item.get("excerpt", LOCAL_EXCERPT)),
                                    {"read_only": True})
    res = _apply(conn, "local", entries)
    return {"files": files, **res, "missing": missing}


def ingest_prd(conn, root: Path | None = None) -> dict:
    """Human-written PRDs fetched by scripts/prd_corpus.py into TRON_HOME/prd-corpus, one entry per section."""
    root = Path(root or prd_dir())
    files = sorted(root.glob("*.md")) if root.exists() else []
    entries = []
    for f in files:
        entries += _entries_for(f, "prd", "prd", "company", (1, 2, 3), 2000)
    return {"files": len(files), **_apply(conn, "prd", entries)}
