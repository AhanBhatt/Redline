from concurrent.futures import ThreadPoolExecutor

import pytest

from api.mock import deliver, receive
from api.store import Conflict, Store


def test_concurrency_and_recovery(tmp_path):
    store = Store(tmp_path)

    def submit(_):
        case = store.ingest("P", "B", "note", b"old", b"new")
        return store.schedule(case["id"], {"mode": "rules"})

    with ThreadPoolExecutor(max_workers=6) as pool:
        ids = list(pool.map(submit, range(12)))
    assert len(set(ids)) == len(store.history()) == 1
    rid = ids[0]
    assert store.transition(rid, "queued", "running")
    restarted = Store(tmp_path)
    restarted.recover()
    assert restarted.run(rid)["state"] == "interrupted"
    assert submit(0) != rid


def test_stale_review_and_receipts(tmp_path):
    store = Store(tmp_path)
    cid = store.ingest("P", "B", "note", b"old", b"new")["id"]
    rid = store.schedule(cid, {})
    store.transition(rid, "queued", "done", {"decision": "PASS"})

    def sign(previous=None):
        return store.review(rid, "B", "A", "approve", "verified", "ok", previous)

    key = sign()
    with pytest.raises(Conflict):
        sign()
    for _ in range(3):
        assert deliver(store, key, failures=4) == "pending"
    assert deliver(store, key, failures=4) == "failed"
    assert deliver(store, key, manual=True) == deliver(store, key) == "delivered"
    with store.db(True) as db:
        assert db.execute("SELECT count(*) FROM inbox").fetchone()[0] == 1
        assert receive(db, "second", {}) == receive(db, "second", {})
    row = store.run(rid)["reviews"][0]
    store.ingest("P", "C", "note", b"old", b"corrected")
    with pytest.raises(Conflict):
        sign(row["id"])
    assert store.run(rid)["case"]["state"] == "superseded"


def test_queue_limit(tmp_path):
    store = Store(tmp_path)
    for i in range(5):
        store.schedule(store.ingest(str(i), "R", "note", b"a", b"b")["id"], {})
    with pytest.raises(OverflowError):
        store.schedule(store.history()[0]["id"], {"other": True})


def test_identical_reissue_after_migrating_journal(tmp_path):
    legacy = Store(tmp_path)
    with legacy.db(True) as db:
        db.execute("CREATE UNIQUE INDEX legacy_source ON cases(project, source_hash)")
    first = legacy.ingest("P", "B", "keep", b"same", b"same")
    run = legacy.schedule(first["id"], {})
    legacy.transition(run, "queued", "done", {"decision": "PASS"})
    assert legacy.review(run, "B", "A", "approve", "verified", "", None)

    store = Store(tmp_path)
    assert store.history()[0]["id"] == first["id"]
    assert store.run(run)["reviews"][0]["action"] == "approve"
    reissued = store.ingest("P", "C", "keep", b"same", b"same")
    assert reissued["id"] != first["id"]
    assert reissued["source_hash"] == first["source_hash"]
    assert store.ingest("P", "C", "keep", b"same", b"same") == reissued
    assert store.ingest("P", "B", "keep", b"same", b"same")["state"] == "superseded"
    with pytest.raises(Conflict):
        store.ingest("P", "C", "keep", b"same", b"different")
    with pytest.raises(Conflict):
        store.review(run, "B", "A", "approve", "stale", "", None)
