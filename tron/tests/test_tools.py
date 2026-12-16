import json

import collect
import prd_check
import pytest
import run_record
import store


def test_failed_source_is_reported_not_silent(isolated):
    def bad():
        raise TimeoutError("timed out")
    r = collect.run({"jira": lambda: {"items": [1]}, "tickets": bad}, isolated / "sweep")
    assert r["tickets"]["ok"] is False and "timed out" in r["tickets"]["error"] and r["jira"]["ok"]
    assert json.loads((isolated / "sweep/summary.json").read_text())["tickets"]["ok"] is False


PRD = """# PRD
## Metadata
## Strategy
## Metrics
## Problem
Sellers lose 12% of orders.
## Data
Orders fell 8% (source: clu run 2026-12-13).
## Solution
## Requirements
- FR-1: The seller sees one price. Acceptance: shown on the form.
- FR-1: duplicate id
- FR-2: no check here
## Dependencies
## Rollout
"""


def test_prd_check_finds_ids_acceptance_unsourced_numbers_and_missing_sections():
    got = prd_check.check(PRD)
    text = "\n".join(got)
    assert "FR-1 is used 2 times" in text and "FR-2 has no acceptance" in text
    assert "12%" in text and "8%" not in text
    assert "open questions" in text and "edge cases" in text.lower()


def test_prd_check_reads_persian_headings_and_persian_digits():
    fa = "# سند\n## صورت مسئله\nسهم فروش ۱۲٪ است.\n## متریک‌ها\n"
    text = "\n".join(prd_check.check(fa))
    assert "problem" not in text.lower().split("missing section: ")[-1] and "۱۲" in text


def test_run_needs_a_contract_and_a_challenge_before_close():
    d = run_record.new("x prd", "prd", "write it")
    with pytest.raises(ValueError, match="contract"):
        run_record.close(d, "done")
    run_record.log(d, {"set": {"contract_confirmed_at": "now"}})
    with pytest.raises(ValueError, match="verification"):
        run_record.close(d, "done")
    run_record.log(d, {"set": {"verification": {"result": "sustained"}}})
    assert run_record.close(d, "done")["status"] == "closed"
    assert store.rows(store.connect(), "run")[0]["type"] == "prd"
    assert run_record.close(run_record.new("q", "lookup", "q"), "ok")["status"] == "closed"
