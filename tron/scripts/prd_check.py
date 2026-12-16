#!/usr/bin/env python3
"""Mechanical checks on a PRD draft (markdown, English or Persian): prd_check.py <draft.md>
Missing sections, duplicate requirement ids, requirements with no acceptance criterion, numbers with no source nearby,
open TBDs. It does not judge quality; tron-challenger does."""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

SECTIONS = {
    "metadata": r"metadata|update history|مشخصات|شناسنامه|تاریخچه",
    "strategy": r"strateg|business frame|استراتژی|هدف سازمانی",
    "metrics": r"metric|kpi|متریک|شاخص",
    "problem": r"problem|صورت مس|مسئله|مساله|مشکل",
    "data": r"\bdata\b|evidence|analysis|داده|دیتا|تحلیل",
    "solution": r"solution|راهکار|راه‌حل|راه حل",
    "requirements": r"requirement|نیازمندی|الزامات",
    "edge cases": r"edge case|corner case|حالت‌های خاص|حالت‌های مرزی|موارد خاص",
    "dependencies": r"dependenc|وابستگی",
    "open questions": r"open question|سوال|سؤال|پرسش|موضوعات باز",
    "rollout": r"rollout|release plan|phase|فازبندی|انتشار|عرضه|لانچ",
}
NUMBER = re.compile(r"[\d۰-۹][\d۰-۹.,٬٫]*\s*(?:%|٪|درصد|میلیون|میلیارد|هزار|billion|million|bn|B\b)")
SOURCE = re.compile(r"source|\bsrc\b|https?://|F-\d{4}|\bassum|\bproposed|TBD|منبع|فرض|پیشنهادی|طبق|KEY-\d+", re.I)
RID = re.compile(r"\b((?:FR|NFR|BR|REQ|R)-?\d+(?:\.\d+)*)\b")
ACCEPT = re.compile(r"accept|given .* when|معیار پذیرش|شرط پذیرش", re.I)


def check(text: str) -> list[str]:
    out = []
    heads = " \n ".join(re.findall(r"^#{1,4}\s+(.*)$", text, re.M))
    out += [f"missing section: {n}" for n, rx in SECTIONS.items() if not re.search(rx, heads, re.I)]
    paras = [p for p in re.split(r"\n\s*\n|\n(?=#|[-*|]\s*)", text) if p.strip()]
    defined, accepted = Counter(), set()
    for p in paras:
        m = re.match(r"\s*[-*|]?\s*\**" + RID.pattern, p)
        if m:
            defined[m.group(1)] += 1
            if ACCEPT.search(p):
                accepted.add(m.group(1))
    head_row = next((p for p in paras if p.lstrip().startswith("|") and ACCEPT.search(p)), None)
    out += [f"{r} is used {n} times" for r, n in defined.items() if n > 1]
    if not head_row:
        out += [f"{r} has no acceptance criterion" for r in defined if r not in accepted]
    if not defined:
        out.append("no numbered requirements (FR-1, FR-2, ...)")
    for p in paras:
        n = NUMBER.search(p)
        if n and not SOURCE.search(p):
            out.append(f"number with no source or label: '{' '.join(p.split())[:110]}'")
    tbd = len(re.findall(r"\bTBD\b", text))
    if tbd:
        out.append(f"note: {tbd} TBD(s); each needs a line under open questions")
    return out


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    res = check(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print("\n".join(res) or "clean")
    return 1 if any(not r.startswith("note") for r in res) else 0


if __name__ == "__main__":
    raise SystemExit(main())
