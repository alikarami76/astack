import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
AGENTS = sorted((REPO / "agents").glob("*.md"))


def front(p):
    m = re.match(r"^---\n(.*?)\n---\n", p.read_text(), re.S)
    assert m, p
    return m.group(1)


@pytest.mark.parametrize("p", AGENTS, ids=lambda p: p.stem)
def test_agent_frontmatter_is_valid_yaml_and_guarded(p):
    yaml = pytest.importorskip("yaml")
    f = yaml.safe_load(front(p))
    assert f["name"] == p.stem and f["model"] in {"opus", "sonnet", "haiku"} and len(f["description"]) > 80
    hook = f["hooks"]["PreToolUse"][0]
    assert "tron/hooks/guard.py" in hook["hooks"][0]["command"] and "mcp__" in hook["matcher"]


def test_the_family_is_complete():
    assert {p.stem for p in AGENTS} == {"tron", "tron-researcher", "tron-writer", "tron-challenger", "tron-sweeper",
                                        "tron-curator"}


def test_skills_are_valid():
    yaml = pytest.importorskip("yaml")
    for d in (REPO / "skills").iterdir():
        f = yaml.safe_load(front(d / "SKILL.md"))
        assert f["name"] == d.name and len(f["description"]) > 60


def test_every_referenced_file_exists():
    for p in [*AGENTS, *(REPO / "skills").rglob("*.md")]:
        t = p.read_text()
        for rel in re.findall(r"\$TRON/((?:skills|scripts|kb|config|hooks)/[\w./-]+\.(?:md|py|json|sh))", t):
            assert (REPO / rel).exists(), f"{p.name}: {rel}"
        base = p.parent if p.parent.name != "references" else p.parent.parent
        for rel in re.findall(r"`(references/[\w-]+\.md)`", t):
            owner = REPO / "skills" / "tron-prd" if p.parent.name == "agents" else base
            assert (owner / rel).exists(), f"{p.name}: {rel}"
