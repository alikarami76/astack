#!/usr/bin/env python3
"""Proposals for changes to tron itself (agents, skills, scripts, hooks) or to another agent's definition.
tron and its sub-agents only draft them; the user reviews the diff and decides.

  proposals.py new --slug <s> --title "<t>" --target <tron|path of the other repo> --motivation "<run ids + quotes>"
                   --risk "<what could break>" --test "<how to check>" --diff-file <unified diff>
  proposals.py list | show <id>
  proposals.py apply <id>      USER ONLY: git apply --check, then apply; moves the file to proposals/applied/
  proposals.py reject <id> --reason "<why>"   USER ONLY

The guard hook refuses `apply` and `reject` from the tron agents. Nothing is committed automatically.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PDIR = REPO / "proposals"


def _front(p: Path) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", p.read_text(), re.S)
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(": ")
        meta[k.strip()] = v.strip()
    return meta, m.group(2)


def _write(p: Path, meta: dict, body: str) -> None:
    p.write_text("---\n" + "".join(f"{k}: {v}\n" for k, v in meta.items()) + "---\n" + body)


def new(slug, title, target, motivation, risk, test, diff_text, pdir=None) -> Path:
    d = Path(pdir or PDIR)
    d.mkdir(parents=True, exist_ok=True)
    base = f"{_dt.date.today().isoformat()}-{re.sub(r'[^a-z0-9]+', '-', slug.lower()).strip('-')}"
    p, i = d / f"{base}.md", 2
    while p.exists():
        p, i = d / f"{base}-{i}.md", i + 1
    meta = {"id": p.stem, "title": title.replace("\n", " "), "target": target, "status": "pending",
            "created": _dt.datetime.now().isoformat(timespec="seconds")}
    diff_text = diff_text if diff_text.endswith("\n") else diff_text + "\n"
    body = (f"\n## Motivation\n{motivation}\n\n## Risk\n{risk}\n\n## Test\n{test}\n\n## Diff\n````diff\n{diff_text}"
            "````\n")
    _write(p, meta, body)
    return p


def _diff(body: str) -> str:
    m = re.search(r"````diff\n(.*?)````", body, re.S)
    if not m:
        raise ValueError("proposal has no ````diff block")
    return m.group(1)


def apply(pid: str, pdir=None) -> str:
    d = Path(pdir or PDIR)
    p = d / f"{pid}.md"
    meta, body = _front(p)
    repo = REPO.parent if meta.get("target") in ("tron", "") else Path(meta["target"]).expanduser()
    diff = _diff(body)
    chk = subprocess.run(["git", "-C", str(repo), "apply", "--check", "-"], input=diff, text=True,
                         capture_output=True)
    if chk.returncode:
        raise ValueError(f"diff does not apply: {chk.stderr.strip()[:300]}")
    subprocess.run(["git", "-C", str(repo), "apply", "-"], input=diff, text=True, check=True)
    meta.update(status="applied", decided=_dt.datetime.now().isoformat(timespec="seconds"))
    (d / "applied").mkdir(exist_ok=True)
    _write(d / "applied" / p.name, meta, body)
    p.unlink()
    return f"applied to {repo}; review and commit it yourself"


def reject(pid: str, reason: str, pdir=None) -> str:
    d = Path(pdir or PDIR)
    p = d / f"{pid}.md"
    meta, body = _front(p)
    meta.update(status="rejected", reason=reason.replace("\n", " "),
                decided=_dt.datetime.now().isoformat(timespec="seconds"))
    (d / "rejected").mkdir(exist_ok=True)
    _write(d / "rejected" / p.name, meta, body)
    p.unlink()
    return "rejected"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="proposals.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new")
    for f in ("slug", "title", "motivation", "risk", "test", "diff-file"):
        n.add_argument(f"--{f}", required=True)
    n.add_argument("--target", default="tron")
    sub.add_parser("list")
    s = sub.add_parser("show")
    s.add_argument("id")
    ap_ = sub.add_parser("apply")
    ap_.add_argument("id")
    rj = sub.add_parser("reject")
    rj.add_argument("id")
    rj.add_argument("--reason", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "new":
            print(new(a.slug, a.title, a.target, a.motivation, a.risk, a.test, Path(a.diff_file).read_text()))
        elif a.cmd == "list":
            for p in sorted(PDIR.glob("*.md")):
                m, _ = _front(p)
                print(f"{m.get('id')}  [{m.get('status')}] {m.get('title')}  (target {m.get('target')})")
        elif a.cmd == "show":
            print((PDIR / f"{a.id}.md").read_text())
        elif a.cmd == "apply":
            print(apply(a.id))
        elif a.cmd == "reject":
            print(reject(a.id, a.reason))
    except (ValueError, FileNotFoundError, AttributeError) as e:
        print(f"proposals.py {a.cmd}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
