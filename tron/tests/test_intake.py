import intake
import pytest
import store


def item(**k):
    return {"source": "mail", "source_id": "m1", "kind": "bug", "title": "Wrong price on PDP", "evidence": "قیمت غلط است",
            "proposed_action": "create KEY bug", **k}


def test_same_source_item_is_listed_once_and_refreshed():
    c = store.connect()
    assert intake.add(c, [item()])["new"] == 1
    r = intake.add(c, [item(summary="seen again")])
    assert r["new"] == 0 and r["seen_before"] == 1
    assert len(store.rows(c, "intake")) == 1 and store.rows(c, "intake")[0]["summary"] == "seen again"


def test_dismissed_item_stays_dismissed_when_seen_again():
    c = store.connect()
    i = intake.add(c, [item()])["ids"][0]
    intake.decide(c, i, "dismissed", "not ours")
    intake.add(c, [item()])
    assert store.get(c, i)["status"] == "dismissed"


def test_decisions_need_the_users_words_and_done_needs_approval_and_a_reference():
    c = store.connect()
    i = intake.add(c, [item()])["ids"][0]
    with pytest.raises(ValueError, match="words"):
        intake.decide(c, i, "approved", "")
    with pytest.raises(ValueError, match="approved"):
        intake.done(c, i, "KEY-1")
    intake.decide(c, i, "approved", "yes create it")
    with pytest.raises(ValueError, match="reference"):
        intake.done(c, i, "")
    assert intake.done(c, i, "KEY-1")["status"] == "done"


def test_every_item_needs_evidence_or_is_refused():
    c = store.connect()
    r = intake.add(c, [item(evidence="")])
    assert r["new"] == 0 and "evidence" in r["refused"][0]


def test_snoozed_item_returns_on_its_date():
    c = store.connect()
    i = intake.add(c, [item()])["ids"][0]
    intake.decide(c, i, "snoozed", "next week", until="2026-12-23")
    assert intake.waiting(c, today="2026-12-20") == []
    assert [r["id"] for r in intake.waiting(c, today="2026-12-23")] == [i]


def test_similar_items_from_another_source_are_pointed_out():
    c = store.connect()
    intake.add(c, [item()])
    r = intake.add(c, [item(source="ticket", source_id="991", title="Wrong price on the product page")])
    assert r["possible_duplicates"]
