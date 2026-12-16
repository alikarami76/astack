import ingest
import kb
import pytest
import store


def test_upsert_is_idempotent_and_searchable():
    c = store.connect()
    row = {"project": "Price service", "needs": "Unified endpoint", "kind": "project", "status": "open"}
    a = store.upsert(c, "dependency", row)
    assert store.upsert(c, "dependency", {**row, "status": "agreed"}) == a
    assert [r["status"] for r in store.rows(c, "dependency")] == ["agreed"]
    assert kb.search(c, "unified endpoint", mode="lexical")[0]["id"] == a


def test_bad_values_are_refused():
    c = store.connect()
    for etype, row in (("dependency", {"project": "a", "needs": "b", "kind": "magic"}),
                       ("estimate", {"project": "a", "task": "b", "size": "XXL"}),
                       ("lesson", {"rule": "no quote"}), ("decision", {"statement": ""})):
        with pytest.raises(ValueError):
            store.upsert(c, etype, row)


def test_intake_is_exported_only_under_tron_home(isolated):
    c = store.connect()
    store.upsert(c, "intake", {"source": "mail", "source_id": "1", "kind": "bug", "title": "t", "status": "new"})
    store.upsert(c, "decision", {"statement": "ship it"})
    store.export(c)
    assert (isolated / "home/export/intake.jsonl").exists()
    assert not (isolated / "export/intake.jsonl").exists()
    assert (isolated / "export/decision.jsonl").exists()


def test_rebuild_restores_curated_and_local_rows(isolated, monkeypatch):
    monkeypatch.setenv("TRON_SEED_DIR", str(isolated / "seed"))
    monkeypatch.setenv("TRON_LOCAL_SOURCES", str(isolated / "none.json"))
    c = store.connect()
    store.upsert(c, "intake", {"source": "mail", "source_id": "1", "kind": "bug", "title": "t", "status": "new"})
    store.upsert(c, "decision", {"statement": "ship it"})
    store.export(c)
    c.close()
    assert kb.main(["rebuild", "--no-embed"]) == 0
    s = store.stats(store.connect())
    assert s["intake"] == 1 and s["decision"] == 1


def test_prd_corpus_is_private_and_disappears_with_its_file(isolated):
    d = isolated / "home/prd-corpus"
    d.mkdir(parents=True)
    (d / "1.md").write_text("# PRD - Checkout\n\n## Problem\nSellers drop out.\n")
    c = store.connect()
    ingest.ingest_prd(c)
    assert all(r["private"] for r in store.rows(c, "doc")) and store.rows(c, "doc")
    (d / "1.md").unlink()
    ingest.ingest_prd(c)
    assert store.rows(c, "doc") == []


def test_hybrid_search_with_fake_encoder(fake_embed, monkeypatch):
    monkeypatch.setenv("TRON_KB_EMBED", "1")
    c = store.connect()
    store.upsert(c, "decision", {"statement": "Refunds always use the original price"})
    store.upsert(c, "decision", {"statement": "Nowruz falls in spike one"})
    assert "embedded" in kb.embed(c, embed_fn=fake_embed)
    assert "original price" in kb.search(c, "refund original price", mode="hybrid", embed_fn=fake_embed)[0]["title"].lower()
