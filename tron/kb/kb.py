#!/usr/bin/env python3
"""tron knowledge base CLI.

  kb.py recall "<question words, English and Persian>" [--brief]     everything relevant, grouped by type
  kb.py search "<q>" [--type T] [--domain D] [--k 8] [--mode auto|lexical|hybrid] [--public-only] [--json] [--brief]
  kb.py show <id> | list <type> | stats | topics
  kb.py add <type> --json '{...}' [--tags a,b]   |   add-many --file batch.json [--origin run:<id>]
  kb.py ingest-seed | ingest-local | ingest-prd | ingest-all     [--no-embed]
  kb.py embed [--rebuild] [--quiet]      vectors for new or changed entries (local model)
  kb.py eval [--save-baseline] [--check] recall@5/10, MRR: lexical vs hybrid
  kb.py export | rebuild | init

Use scripts/intake.py, not `add intake`, to change the list. TRON_KB_EMBED=0 skips embedding after ingest."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ingest  # noqa: E402
import store  # noqa: E402


def embed(conn, rebuild: bool = False, quiet: bool = True, embed_fn=None) -> str:
    """Sync the vector file. Never raises: without the model, keyword search still answers."""
    if os.environ.get("TRON_KB_EMBED") == "0":
        return "vectors: skipped (TRON_KB_EMBED=0)"
    try:
        import vec_adapter
        from vecstore import client
        from vecstore.vecfile import VecFile
        ad = vec_adapter.make(conn)
        vf = VecFile(ad.vec_path)
        if rebuild:
            vf.clear()
        res = vf.sync(ad.entries(), embed_fn or client.embed, progress=not quiet)
        return "vectors: " + json.dumps(res)
    except Exception as e:  # noqa: BLE001
        return f"vectors: not updated ({type(e).__name__}: {str(e)[:160]}); keyword search still works"


def search(conn, query: str, etype=None, k: int = 8, mode: str = "auto", domain=None, public_only=False,
           embed_fn=None) -> list[dict]:
    if mode == "lexical":
        return store.lexical(conn, query, etype, k, domain, public_only)
    try:
        import vec_adapter
        from vecstore import hybrid
        ad = vec_adapter.make(conn, domain=domain, public_only=public_only)
        return hybrid.search(ad, query, etype, k, mode, embed_fn=embed_fn)
    except ImportError:
        return store.lexical(conn, query, etype, k, domain, public_only)


def _print(conn, res: list[dict], brief: bool) -> None:
    for r in res:
        line = f"{r['id']}  [{r['type']}] {r.get('title') or ''}"
        if r["type"] == "doc":
            d = conn.execute("SELECT source, private, sources FROM docs WHERE id = ?", (r["id"],)).fetchone()
            if d:
                n = len(json.loads(d["sources"] or "[]"))
                line += f"  ({d['source']}{', private: ' + d['private'] if d['private'] else ''}, {n} cites)"
        if not brief:
            line += f"\n    {' '.join(str(r.get('snippet') or '').split())[:220]}"
        print(line)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="kb.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    for c in ("init", "export", "rebuild", "stats", "topics", "ingest-seed", "ingest-local", "ingest-prd",
              "ingest-all"):
        sp = sub.add_parser(c)
        if c.startswith("ingest") or c == "rebuild":
            sp.add_argument("--no-embed", action="store_true")
    a = sub.add_parser("add")
    a.add_argument("etype", choices=sorted(store.CURATED))
    a.add_argument("--json", required=True)
    a.add_argument("--tags", default="")
    a.add_argument("--origin", default="tron")
    am = sub.add_parser("add-many")
    am.add_argument("--file", required=True, help='JSON list of {"type": ..., "row": {...}, "tags": [...]}')
    am.add_argument("--origin", default="tron")
    for name in ("search", "recall"):
        s = sub.add_parser(name)
        s.add_argument("query")
        s.add_argument("--k", type=int, default=8)
        s.add_argument("--mode", choices=["auto", "lexical", "hybrid"], default="auto")
        s.add_argument("--domain")
        s.add_argument("--public-only", action="store_true")
        s.add_argument("--json", action="store_true")
        s.add_argument("--brief", action="store_true")
        if name == "search":
            s.add_argument("--type", choices=sorted(store.TYPES))
    ls = sub.add_parser("list")
    ls.add_argument("etype", choices=sorted(store.TYPES))
    ls.add_argument("--json", action="store_true")
    sh = sub.add_parser("show")
    sh.add_argument("id")
    em = sub.add_parser("embed")
    em.add_argument("--rebuild", action="store_true")
    em.add_argument("--quiet", action="store_true")
    ev = sub.add_parser("eval")
    ev.add_argument("--save-baseline", action="store_true")
    ev.add_argument("--check", action="store_true")
    ev.add_argument("--rerank", action="store_true")
    args = p.parse_args(argv)
    try:
        return _run(args)
    except (ValueError, KeyError, FileNotFoundError, RuntimeError) as e:
        print(f"kb.py {args.cmd}: {e}", file=sys.stderr)
        return 1


def _ingest(c, which: str, no_embed: bool) -> int:
    out = {}
    if which in ("seed", "all"):
        out["seed"] = ingest.ingest_seed(c)
    if which in ("local", "all"):
        out["local"] = ingest.ingest_local(c)
    if which in ("prd", "all"):
        out["prd"] = ingest.ingest_prd(c)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if not no_embed:
        print(embed(c))
    return 0


def _run(args) -> int:
    if args.cmd == "rebuild":
        p = store.db_path()
        for suffix in ("", "-wal", "-shm"):
            Path(str(p) + suffix).unlink(missing_ok=True)
        c = store.connect()
        n = store.restore_curated(c)
        print(f"restored {n} curated rows")
        return _ingest(c, "all", args.no_embed)
    c = store.connect()
    if args.cmd == "init":
        print(store.db_path())
    elif args.cmd.startswith("ingest-"):
        return _ingest(c, args.cmd.split("-", 1)[1], args.no_embed)
    elif args.cmd == "embed":
        print(embed(c, rebuild=args.rebuild, quiet=args.quiet))
    elif args.cmd == "add":
        eid = store.upsert(c, args.etype, json.loads(args.json), origin=args.origin,
                           tags=[t for t in args.tags.split(",") if t])
        store.export(c, args.etype)
        print(eid)
    elif args.cmd == "add-many":
        ids, bad, types = [], 0, set()
        for it in json.loads(Path(args.file).read_text(encoding="utf-8")):
            try:
                if it.get("type") not in store.CURATED:
                    raise ValueError(f"type {it.get('type')!r} is not curated; docs come from markdown ingest")
                ids.append(store.upsert(c, it["type"], it["row"], origin=it.get("origin", args.origin),
                                        tags=it.get("tags")))
                types.add(it["type"])
            except (ValueError, KeyError) as e:
                print(f"kb.py add-many: skipped {json.dumps(it, ensure_ascii=False)[:120]}: {e}", file=sys.stderr)
                bad += 1
        for t in sorted(types):
            store.export(c, t)
        print(json.dumps(ids))
        return 1 if bad else 0
    elif args.cmd == "search":
        res = search(c, args.query, args.type, args.k, args.mode, args.domain, args.public_only)
        print(json.dumps(res, ensure_ascii=False)) if args.json else _print(c, res, args.brief)
    elif args.cmd == "recall":
        sections = [("Knowledge", "doc", args.k), ("Lessons", "lesson", 5), ("Decisions", "decision", 5),
                    ("Projects", "project", 4), ("Dependencies", "dependency", 4), ("Estimates", "estimate", 4),
                    ("On the list", "intake", 4), ("Past runs", "run", 3)]
        bundle = {}
        for title, t, k in sections:
            res = search(c, args.query, t, k, args.mode, args.domain if t == "doc" else None, args.public_only)
            if res:
                bundle[title] = res
        standing = [r for r in store.rows(c, "lesson") if (r.get("applies_to") or "") in ("all", "step:contract")]
        if args.json:
            print(json.dumps({"sections": bundle, "standing_lessons": standing}, ensure_ascii=False))
            return 0
        for title, res in bundle.items():
            print(f"## {title}")
            _print(c, res, args.brief)
        if standing:
            print("## Standing lessons (apply to every contract)")
            for r in standing[:10]:
                print(f"{r['id']}  {r['rule']}  — \"{r.get('trigger_quote') or ''}\"")
        if not bundle:
            print("(nothing found; try other words, Persian and English, or `kb.py topics`)")
    elif args.cmd == "list":
        res = store.rows(c, args.etype)
        if args.json:
            print(json.dumps(res, ensure_ascii=False))
        else:
            key = store.TYPES[args.etype]["key"]
            for r in res:
                print(f"{r['id']}  " + " | ".join(str(r.get(k) or "")[:90] for k in key))
    elif args.cmd == "topics":
        for r in store.rows(c, "topic"):
            print(f"{r['name']}  ({r['entries']} entries, {r['seed_file']})  {(r['summary'] or '')[:140]}")
    elif args.cmd == "show":
        print(json.dumps(store.get(c, args.id), ensure_ascii=False, indent=2))
    elif args.cmd == "export":
        print("\n".join(store.export(c)))
    elif args.cmd == "stats":
        print(json.dumps(store.stats(c), indent=2))
    elif args.cmd == "eval":
        return _eval(c, args)
    return 0


def _eval(c, args) -> int:
    import vec_adapter
    from vecstore import evalkit
    ad = vec_adapter.make(c)
    if not (Path(ad.eval_dir) / "recall_set.jsonl").exists():
        print("kb.py eval: no kb/eval/recall_set.jsonl", file=sys.stderr)
        return 1
    scores = evalkit.run(ad, rerank=args.rerank)
    for m, s in scores.items():
        print(json.dumps({"mode": m, **s}))
    base = Path(ad.eval_dir) / "baseline.json"
    if args.save_baseline:
        evalkit.save_baseline(base, scores)
        print(f"saved {base}", file=sys.stderr)
    if args.check:
        if not base.exists():
            print("kb.py eval: no baseline yet; run with --save-baseline", file=sys.stderr)
            return 1
        bad = evalkit.regressions(scores, json.loads(base.read_text()))
        for b in bad:
            print(f"REGRESSION {b}", file=sys.stderr)
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
