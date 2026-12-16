"""Durable, local-only sink and transactional outbox."""

import json
import time

from .store import Conflict, now, one, uid


def receive(db, key, payload):
    data = json.dumps(payload, sort_keys=True)
    db.execute("INSERT OR IGNORE INTO inbox VALUES(?,?,?,?)", (key, uid(), data, now()))
    row = one(db, "SELECT * FROM inbox WHERE idempotency_key=?", key)
    if row["payload"] != data:
        raise Conflict("Key reused with different content.")
    return row["receipt"]


def deliver(store, key, *, failures=0, manual=False):
    with store.db(True) as db:
        item = one(db, "SELECT * FROM outbox WHERE idempotency_key=?", key)
        if item["status"] == "delivered":
            return item["status"]
        attempt = item["attempts"] + 1
        payload = json.loads(item["payload"])
        delay = 0
        if attempt > failures:
            receive(db, key, payload)
            status = "delivered"
        elif attempt <= 3 and not manual:
            delay = (1, 4, 16)[attempt - 1]
            status = "pending"
        else:
            status = "failed"
        db.execute(
            "UPDATE outbox SET attempts=?,status=?,due=? WHERE idempotency_key=?",
            (attempt, status, time.time() + delay, key),
        )
        store.event(db, payload["run_id"], f"Purchasing simulator · {status} · attempt {attempt}")
        return status
