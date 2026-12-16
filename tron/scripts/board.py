#!/usr/bin/env python3
"""The user's personal kanban board: an Obsidian Kanban file in its own git repo (config/board.json).

Read only, never touches git or files:
  board.py show [--json]                       lanes, cards and their size, status, due and next step
  board.py check [--json] [--days 7]           overdue, due soon, stuck in progress, unticked in Done, no size
Change (commits local Obsidian edits first, pulls, changes, commits only the board and its notes, pushes):
  board.py list | sync | pull
  board.py add "Title" [--lane todo|doing|done] [--tag work] [fields]
  board.py set "query" [fields]                fields below; "none" clears one
  board.py describe "query" --desc "text"      adds text to the card's note
  board.py start|done|remove "query"           remove = archive
  board.py move "query" todo|doing|done
  board.py fill --file cards.json              [{"card": "<query>", "size", "status", "due", "next", "why", "todo": [], "link": []}]
                                               adds only what is missing; one commit; one bad card stops all of it
Fields: --size S|M|L (add ? for a guess) --status "..." --due YYYY-MM-DD --next "..." --why "..." --todo "..." --link "..." --desc "..."
--dry-run prints and writes nothing. --no-push writes without git.

A card is a short title. Everything else lives in its linked note: size, status, due and next are note properties, which
the Kanban plugin shows on the card."""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CFG = json.loads((Path(__file__).resolve().parent.parent / "config" / "board.json").read_text(encoding="utf-8"))
LANES = {"todo": "To Do", "doing": "In Progress", "done": "Done"}
ALIASES = {"to do": "todo", "todo": "todo", "backlog": "todo", "doing": "doing", "in progress": "doing",
           "inprogress": "doing", "progress": "doing", "wip": "doing", "done": "done", "complete": "done"}
FIELDS = ("size", "status", "due", "next")
META_KEYS = [{"metadataKey": k, "label": k.capitalize(), "shouldHideLabel": False, "containsMarkdown": False} for k in FIELDS]
SETTINGS = ('%% kanban:settings\n```\n{"kanban-plugin":"board","list-collapse":[false,false,false],'
            '"show-checkboxes":true,"new-note-folder":"' + CFG["notes"] + '"}\n```\n%%\n')
CARD = re.compile(r"^- \[([ xX])\] ")
DONE = re.compile(r"\s*\(done \d{4}-\d{2}-\d{2}\)$")
META = re.compile(r"\s*(?:(?<!\S)#[\w/-]+|@\{[^}]*\})")
LINK = re.compile(r"^\[\[([^|\]]+)(?:\|([^\]]+))?\]\]$")


def today() -> _dt.date:
    return _dt.date.today()


def repo() -> Path:
    return Path(os.environ.get("KANBAN_REPO") or CFG["repo"]).expanduser()


def git(*args, check=True):
    return subprocess.run(["git", "-C", str(repo()), *args], check=check, capture_output=True, text=True)


# ---------- cards ----------
def card_text(card: str) -> str:
    return DONE.sub("", CARD.sub("", card.split("\n")[0]))


def split_card(card: str):
    """(plain title or link, tags and dates)"""
    t = card_text(card)
    return META.sub("", t).strip(), " ".join(m.strip() for m in META.findall(t))


def label(card: str) -> str:
    plain, _ = split_card(card)
    m = LINK.match(plain)
    return (m.group(2) or m.group(1)) if m else plain


def note_path(card: str) -> Path | None:
    m = LINK.match(split_card(card)[0])
    return repo() / CFG["notes"] / (os.path.basename(m.group(1)) + ".md") if m else None


def note_name(title: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|#^\[\]]', "", title)).strip()[:90].strip()


# ---------- notes ----------
def _split_note(text: str):
    m = re.match(r"^---\n(.*?)\n?---[ \t]*(?:\n|$)", text, re.S)
    return (m.group(1).split("\n") if m.group(1) else [], text[m.end():]) if m else ([], text)


def read_fields(text: str) -> dict:
    out = {}
    for line in _split_note(text)[0]:
        m = re.match(r"^(\w[\w-]*):\s*(.*?)\s*$", line)
        if m and m.group(1) in FIELDS and m.group(2):
            v = m.group(2)
            try:
                v = str(json.loads(v)) if v[0] == '"' else v[1:-1].replace("''", "'") if v[0] == v[-1] == "'" and len(v) > 1 else v
            except ValueError:
                pass
            out[m.group(1)] = v
    return out


def write_fields(text: str, change: dict) -> str:
    """Sets or clears (None) our properties; every other line of the note stays as it is."""
    front, body = _split_note(text)
    for k, v in change.items():
        line = None if v is None else f"{k}: {v if k == 'due' else json.dumps(v, ensure_ascii=False)}"
        at = next((i for i, l in enumerate(front) if re.match(rf"^{k}:", l)), None)
        if at is not None:
            front[at:at + 1] = [line] if line else []
        elif line:
            front.append(line)
    return ("---\n" + "\n".join(front) + "\n---\n" if front else "") + body


def add_section(text: str, head: str, lines: list[str]) -> str:
    """Adds lines under '## head', creating it before the log; lines already there are skipped."""
    have = {l.strip() for l in text.split("\n")}
    lines = [l for l in lines if l.strip() and l.strip() not in have]
    if not lines:
        return text
    gap = [""] if not lines[0].startswith("- ") else []
    rows = text.rstrip("\n").split("\n")
    heads = [i for i, l in enumerate(rows) if l.startswith("## ")]
    at = next((i for i in heads if rows[i].strip() == f"## {head}"), None)
    if at is not None:
        end = next((i for i in heads if i > at), len(rows))
        while end > at + 1 and not rows[end - 1].strip():
            end -= 1
        rows[end:end] = gap + lines
    else:
        log = next((i for i in heads if rows[i].strip() == "## Log"), len(rows))
        rows[log:log] = ([] if log and not rows[log - 1].strip() else [""]) + [f"## {head}", ""] + lines + ([""] if log < len(rows) else [])
    return "\n".join(rows) + "\n"


# ---------- board ----------
class Board:
    """Keeps the file's head, plugin settings and any line it does not know, and changes only cards."""

    def __init__(self, head, sections, tail):
        self.head, self.sections, self.tail, self.notes = head, sections, tail, {}

    @classmethod
    def parse(cls, text: str) -> "Board":
        i = text.find("%% kanban:settings")
        body, tail = (text[:i], text[i:]) if i >= 0 else (text, SETTINGS)
        head, sections = [], []          # section: [heading line, lines before cards, cards, lines after]
        for line in body.split("\n"):
            if line.startswith("## ") or line.strip() == "***":
                sections.append([line, [], [], []])
            elif not sections:
                head.append(line)
            elif CARD.match(line):
                s = sections[-1]
                if s[2] and any(x.strip() for x in s[3]):   # unknown text between cards stays with the card above it
                    s[2][-1] += "\n" + "\n".join(s[3])
                s[3] = []
                s[2].append(line)
            elif sections[-1][2] and line[:1] in (" ", "\t") and line.strip() and not sections[-1][3]:
                sections[-1][2][-1] += "\n" + line
            else:
                sections[-1][3 if sections[-1][2] else 1].append(line)
        return cls(head, sections, tail)

    @classmethod
    def load(cls) -> "Board":
        p = repo() / CFG["board"]
        if not p.exists():
            return cls.parse("---\n\nkanban-plugin: board\n\n---\n\n## To Do\n\n\n## In Progress\n\n\n## Done\n\n**Complete**\n\n" + SETTINGS)
        return cls.parse(p.read_text(encoding="utf-8"))

    def render(self) -> str:
        rows = list(self.head)
        for h, pre, cards, post in self.sections:
            rows += [h, *pre, *cards, *post]
        return "\n".join(rows) + self.tail

    def lanes(self):
        for s in self.sections:
            if s[0].strip() == "***":
                return
            yield s[0][3:].strip(), s

    def lane(self, name: str):
        for t, s in self.lanes():
            if t == name:
                return s
        at = next((i for i, s in enumerate(self.sections) if s[0].strip() == "***"), len(self.sections))
        self.sections.insert(at, [f"## {name}", [""], [], ["", ""]])
        return self.sections[at]

    @staticmethod
    def push(sec, card: str):
        if not sec[2]:                    # keep "**Complete**" directly above the cards, blank lines below them
            pre = sec[1]
            n = len(pre)
            while n > 1 and not pre[n - 1].strip():
                n -= 1
            sec[1], sec[3] = (pre[:n] or [""]), (pre[n:] or ["", ""]) + sec[3]
        sec[2].append(card)

    def archive(self, card: str):
        if not any(s[0].strip() == "***" for s in self.sections):
            self.sections += [["***", [""], [], []], ["## Archive", [""], [], ["", ""]]]
        self.push(self.sections[-1], card)

    def find(self, q: str):
        cards = [(t, s, i) for t, s in self.lanes() for i in range(len(s[2]))]
        low = q.lower().strip()
        tests = (lambda c: low in (label(c).lower(), split_card(c)[0].lower()), lambda c: low in c.lower(),
                 lambda c: all(w in c.lower() for w in low.split()))
        hits = []
        for t in tests:
            hits = [x for x in cards if t(x[1][2][x[2]])] if low else []
            if hits:
                break
        if len(hits) != 1:
            print(("No card matches" if not hits else "Several cards match") + f": {q!r}")
            for t, s, i in hits:
                print(f"  [{t}] {label(s[2][i])}")
            raise SystemExit(2)
        return hits[0]

    def note(self, card: str) -> str:
        p = note_path(card)
        return self.notes[p] if p in self.notes else p.read_text(encoding="utf-8") if p and p.exists() else ""

    def ensure_note(self, sec, i: int) -> Path:
        """Links the card to its own note; an existing file is never taken over or overwritten."""
        card = sec[2][i]
        p = note_path(card)
        if p:
            if p not in self.notes:
                self.notes[p] = self.note(card) or f"# {label(card)}\n"
            return p
        plain, meta = split_card(card)
        name = base = note_name(plain) or "Card"
        n = 2
        while (p := repo() / CFG["notes"] / f"{name}.md").exists() or p in self.notes:
            name, n = f"{base} {n}", n + 1
        first, *rest = card.split("\n")
        suffix = DONE.search(first)
        shown = re.sub(r"[\[\]|]", "", plain)
        link = f"[[{name}]]" if name == plain else f"[[{name}|{shown}]]"
        sec[2][i] = "\n".join([CARD.match(first).group(0) + link + (f" {meta}" if meta else "") + (suffix.group(0) if suffix else ""), *rest])
        self.notes[p] = f"# {plain}\n"
        return p

    def apply(self, sec, i: int, f: dict, only_missing=False) -> list[str]:
        said = []
        change = {k: f[k] for k in FIELDS if f.get(k) is not None}
        old = read_fields(self.note(sec[2][i]))
        date = re.search(r"@\{([^}]*)\}", sec[2][i].split("\n")[0])
        if date and "due" not in old:
            old["due"] = date.group(1)
        if only_missing:
            for k in [k for k in change if old.get(k)]:
                said.append(f"kept {k} {old[k]}")
                del change[k]
        extra = [(h, v) for h, v in (("Why", [f["why"]] if f.get("why") else []), ("Checklist", [f"- [ ] {t}" for t in f.get("todo") or []]),
                                    ("Links", [f"- {t}" for t in f.get("link") or []])) if v]
        if only_missing and any(h == "Why" for h, _ in extra) and re.search(r"^## Why\s*$", self.note(sec[2][i]), re.M):
            extra = [x for x in extra if x[0] != "Why"]
            said.append("kept why")
        if not change and not extra and not f.get("desc"):
            return said
        p = self.ensure_note(sec, i)
        text = self.notes[p]
        if f.get("desc"):
            front, body = _split_note(text)
            text = text[:len(text) - len(body)] + body.rstrip("\n") + "\n\n" + f["desc"].strip().replace("\\n", "\n") + "\n"
        for h, v in extra:
            text = add_section(text, h, v)
            said.append(f"{h.lower()}: " + "; ".join(x.removeprefix("- [ ] ").removeprefix("- ") for x in v))
        if change:
            if "due" in change:
                first, *rest = sec[2][i].split("\n")
                sec[2][i] = "\n".join([re.sub(r"\s*@\{[^}]*\}", "", first), *rest])
            text = write_fields(text, {k: None if v.lower() == "none" else v for k, v in change.items()})
            said += [f"{k}: {old.get(k, '-')} -> {v}" for k, v in change.items()]
            self.show_fields()
        self.notes[p] = text
        return said

    def moved(self, sec, i: int, lane: str):
        p = note_path(sec[2][i])
        if not p or not self.note(sec[2][i]):
            return
        text = self.note(sec[2][i])
        if read_fields(text):
            if lane == LANES["done"]:
                text = write_fields(text, {"status": f"Done {today()}", "next": None})
            elif read_fields(text).get("status", "").startswith("Done "):
                text = write_fields(text, {"status": None})
        self.notes[p] = add_section(text, "Log", [f"- {today()}: moved to {lane}"])

    def show_fields(self):
        """Tells the plugin to show our properties on cards; keeps every other setting."""
        m = re.search(r"```\n(.*?)\n```", self.tail, re.S)
        try:
            s = json.loads(m.group(1))
        except (AttributeError, ValueError):
            print("note: the board's settings could not be read; size and status will not show on cards")
            return
        have = s.get("metadata-keys") or []
        add = [k for k in META_KEYS if k["metadataKey"] not in {h.get("metadataKey") for h in have}]
        if add:
            s["metadata-keys"] = have + add
            self.tail = self.tail[:m.start(1)] + json.dumps(s, ensure_ascii=False, separators=(",", ":")) + self.tail[m.end(1):]


# ---------- git ----------
def paths() -> list[str]:
    d = repo() / CFG["notes"]
    return [CFG["board"]] + ([CFG["notes"]] if (d.is_dir() and any(d.iterdir())) or git("ls-files", CFG["notes"]).stdout.strip() else [])


def _pull():
    r = git("pull", "--rebase", "--autostash", check=False)
    gd = Path(git("rev-parse", "--absolute-git-dir").stdout.strip())
    if (gd / "rebase-merge").exists() or (gd / "rebase-apply").exists():
        git("rebase", "--abort", check=False)
        raise SystemExit("conflict: the board changed here and on GitHub in the same place. Nothing was changed; merge it by hand.")
    if git("ls-files", "-u").stdout.strip():
        raise SystemExit("conflict: unmerged files in the board's repo. Nothing was changed; resolve them first.")
    return r.returncode == 0


def _push() -> None:
    r = git("push", check=False)
    if r.returncode != 0:
        _pull()
        r = git("push", check=False)
    print("Pushed." if r.returncode == 0 else "PUSH FAILED (saved locally): " + r.stderr.strip())


def sync_local():
    if git("status", "--porcelain", "--", *paths()).stdout.strip():
        git("add", "-A", "--", *paths())
        git("commit", "-m", "Kanban: sync local edits (Obsidian)", "--", *paths())
        print("Committed local board edits.")
    if not _pull():
        print("note: could not pull (offline?); working on the local copy")
    if "ahead" in git("status", "-sb").stdout.split("\n")[0]:
        _push()


def save(b: Board, msg: str, a):
    if a.dry_run:
        print("DRY RUN: nothing written.")
        return
    for p, text in b.notes.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    (repo() / CFG["board"]).write_text(b.render(), encoding="utf-8")
    if a.no_push:
        return
    git("add", "-A", "--", *paths())
    if git("diff", "--cached", "--quiet", "--", *paths(), check=False).returncode == 0:
        print("No change to commit.")
        return
    git("commit", "-m", msg, "--", *paths())
    _push()


# ---------- reading ----------
def rows(b: Board) -> list[dict]:
    out = []
    for lane, s in b.lanes():
        for c in s[2]:
            f = read_fields(b.note(c))
            date = re.search(r"@\{([^}]*)\}", c.split("\n")[0])
            if date:
                f.setdefault("due", date.group(1))
            out.append({"lane": lane, "card": label(c), "tags": re.findall(r"(?<!\S)#([\w/-]+)", card_text(c)),
                        "ticked": CARD.match(c).group(1) != " ", "note": str(note_path(c) or ""), **f, "_text": b.note(c)})
    return out


def entered(names: set[str], lane: str, limit=80) -> dict:
    """The date each card was first seen in this lane without a break, from the board's git history."""
    out, open_ = {}, set(names)
    for line in git("log", f"-{limit}", "--format=%H %cs", "--", CFG["board"], check=False).stdout.split("\n"):
        if not line or not open_:
            break
        sha, day = line.split()
        old = Board.parse(git("show", f"{sha}:{CFG['board']}", check=False).stdout)
        there = {label(c) for t, s in old.lanes() if t == lane for c in s[2]}
        open_ &= there
        out.update({n: day for n in open_})
    return out


def check(b: Board, days=7) -> dict:
    out = {"overdue": [], "due_soon": [], "stuck": [], "unticked_in_done": [], "no_size": []}
    rs, now = rows(b), today()
    doing = entered({r["card"] for r in rs if r["lane"] == LANES["doing"]}, LANES["doing"])
    for r in rs:
        if r["lane"] == LANES["done"]:
            if not r["ticked"]:
                out["unticked_in_done"].append(r["card"])
            continue
        if not r.get("size"):
            out["no_size"].append(r["card"])
        try:
            left = (_dt.date.fromisoformat(r.get("due", "")) - now).days
            if left <= 3:
                out["overdue" if left < 0 else "due_soon"].append({"card": r["card"], "due": r["due"]})
        except ValueError:
            pass
        if r["lane"] == LANES["doing"]:
            seen = [doing[r["card"]]] if r["card"] in doing else []
            seen += re.findall(r"^- (\d{4}-\d{2}-\d{2}):", r["_text"], re.M)
            idle = (now - _dt.date.fromisoformat(max(seen))).days if seen else 0
            if idle >= days:
                out["stuck"].append({"card": r["card"], "days": idle, "status": r.get("status", "")})
    return out


def show(b: Board, as_json=False):
    rs = [{k: v for k, v in r.items() if k != "_text"} for r in rows(b)]
    if as_json:
        print(json.dumps(rs, ensure_ascii=False, indent=1))
        return
    for lane, s in b.lanes():
        print(f"## {lane} ({len(s[2])})")
        for r in (r for r in rs if r["lane"] == lane):
            print("  - " + r["card"] + "".join(f" #{t}" for t in r["tags"]))
            f = " | ".join(f"{k}: {r[k]}" for k in FIELDS if r.get(k))
            if f:
                print("      " + f)


# ---------- commands ----------
def clean(f: dict) -> dict:
    """Validates before anything is touched."""
    f = {k: v for k, v in f.items() if v not in (None, "", [])}
    if "size" in f and f["size"].lower() != "none":
        f["size"] = f["size"].upper().replace(" ", "")
        if not re.fullmatch(r"[SML]\??", f["size"]):
            raise SystemExit("size is S, M or L, with ? for a guess")
    if "due" in f and f["due"].lower() != "none":
        try:
            f["due"] = _dt.date.fromisoformat(f["due"]).isoformat()
        except ValueError:
            raise SystemExit("due is a date: YYYY-MM-DD") from None
    for k in ("status", "next"):
        if k in f:
            f[k] = " ".join(f[k].split())
    return f


def lane_key(name: str) -> str:
    k = ALIASES.get(name.lower().strip())
    if not k:
        raise SystemExit(f"unknown lane {name!r}; use todo, doing or done")
    return k


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["show", "check", "list", "sync", "pull", "add", "set", "describe", "move", "start", "done", "remove", "fill"])
    p.add_argument("args", nargs="*")
    p.add_argument("--lane", default="todo")
    for o in ("--tag", "--todo", "--link"):
        p.add_argument(o, action="append", default=[])
    for o in ("--size", "--status", "--due", "--next", "--why", "--desc", "--file"):
        p.add_argument(o)
    p.add_argument("--days", type=int, default=7)
    for o in ("--json", "--dry-run", "--no-push"):
        p.add_argument(o, action="store_true")
    a = p.parse_args(argv)
    if a.cmd in ("show", "check"):
        b = Board.load()
        if a.cmd == "show":
            return show(b, a.json)
        c = check(b, a.days)
        if a.json:
            print(json.dumps(c, ensure_ascii=False, indent=1))
        else:
            for k, v in c.items():
                print(f"{k.replace('_', ' ')} ({len(v)})")
                for x in v:
                    print("  - " + (x if isinstance(x, str) else ", ".join(str(y) for y in x.values() if y != "")))
        return None
    f = clean({k: getattr(a, k) for k in (*FIELDS, "why", "todo", "link", "desc")})
    q = " ".join(a.args).strip()
    if a.cmd == "move":
        if len(a.args) < 2:
            raise SystemExit('move needs "query" and a lane')
        q, to = " ".join(a.args[:-1]), lane_key(a.args[-1])
    else:
        to = {"start": "doing", "done": "done"}.get(a.cmd)
    if a.cmd in ("add", "set", "describe", "start", "done", "remove") and not q:
        raise SystemExit(f"{a.cmd} needs the card")
    if a.cmd in ("set", "describe") and not f:
        raise SystemExit("nothing to set" if a.cmd == "set" else "describe needs --desc")
    batch = []
    if a.cmd == "fill":
        batch = [(str(x.get("card") or ""), clean({k: x.get(k) for k in (*FIELDS, "why", "todo", "link")}))
                 for x in json.loads(Path(a.file or "").expanduser().read_text(encoding="utf-8"))]
    lane = LANES[lane_key(a.lane)]
    if not a.dry_run and not a.no_push:
        sync_local()
    if a.cmd in ("sync", "pull"):
        return None
    b = Board.load()
    if a.cmd == "list":
        return show(b, a.json)
    if a.cmd == "fill":
        targets = [(b.find(c)[1:], g) for c, g in batch]
        if len({(id(s), i) for (s, i), _ in targets}) != len(targets):
            raise SystemExit("the same card is in the file twice")
        for (s, i), g in targets:
            print(label(s[2][i]))
            for line in b.apply(s, i, g, only_missing=True) or ["nothing to add"]:
                print("    " + line)
        return save(b, f"Kanban: details for {len(targets)} cards", a)
    if a.cmd == "add":
        done = lane == LANES["done"]
        details = {k: v for k, v in f.items() if k != "due"}
        card = f"- [{'x' if done else ' '}] {q}" + "".join(f" #{t.lstrip('#')}" for t in a.tag)
        if f.get("due") and not details:
            card += f" @{{{f['due']}}}"
        sec = b.lane(lane)
        b.push(sec, card + (f" (done {today()})" if done else ""))
        if details:
            b.apply(sec, len(sec[2]) - 1, f)
            b.moved(sec, len(sec[2]) - 1, lane)
        print(f"Added to {lane}: {q}")
        return save(b, f"Kanban: add to {lane}: {q[:60]}", a)
    src, sec, i = b.find(q)
    name = label(sec[2][i])
    if a.cmd in ("set", "describe"):
        for line in b.apply(sec, i, f):
            print("  " + line)
        print(f"Updated [{src}]: {name}")
        return save(b, f"Kanban: {'describe' if a.cmd == 'describe' else 'update'}: {name[:60]}", a)
    if a.cmd == "remove":
        b.archive("- [ ] " + card_text(sec[2][i]) + "".join("\n" + x for x in sec[2][i].split("\n")[1:]))
        del sec[2][i]
        print(f"Archived: {name}")
        return save(b, f"Kanban: archive: {name[:60]}", a)
    lane = LANES[to]
    b.moved(sec, i, lane)
    first, *rest = sec[2].pop(i).split("\n")
    first = f"- [x] {card_text(first)} (done {today()})" if to == "done" else f"- [ ] {card_text(first)}"
    b.push(b.lane(lane), "\n".join([first, *rest]))
    print(f"Moved [{src}] -> [{lane}]: {name}")
    return save(b, f"Kanban: {src} -> {lane}: {name[:60]}", a)


if __name__ == "__main__":
    main()
