"""Read-only historical comparison model for Replay Studio.

A comparison is a comparison of observed endpoint states, NOT a reconstruction
of every real-world event between the observations.
"""
from collections import Counter
import hashlib
import json

from changes import state_at
from civicreplay import canonicalize

KINDS = ("first_observed", "status_changed", "other_changed", "unchanged")


def flow_id(first, before_status, after_status):
    """Stable opaque identifier; missing status and first observation differ."""
    payload = json.dumps([first, before_status, after_status], ensure_ascii=False,
                         separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()[:24]


def snapshots(db, start, end):
    """Project the two snapshots to the same privacy-preserving schema."""
    if start > end:
        raise ValueError("Starting capture must not follow the ending capture.")
    before = {key: canonicalize(row) for key, row in state_at(db, start).items()}
    after = {key: canonicalize(row) for key, row in state_at(db, end).items()}
    return before, after


def classify(before, after):
    if before is None:
        return "first_observed"
    if before["status"] != after["status"]:
        return "status_changed"
    if before != after:
        return "other_changed"
    return "unchanged"


def records(before, after):
    for key in sorted(after):
        old, new = before.get(key), after[key]
        kind = classify(old, new)
        start = old["status"] if old is not None else None
        yield key, old, new, kind, flow_id(old is None, start, new["status"])


def summarize(db, start, end):
    before, after = snapshots(db, start, end)
    counts = Counter({kind: 0 for kind in KINDS})
    groups = {}
    for _, old, new, kind, key in records(before, after):
        counts[kind] += 1
        if key not in groups:
            groups[key] = {
                "id": key, "first_observed": old is None,
                "from_status": old["status"] if old is not None else None,
                "to_status": new["status"], "count": 0,
                "counts": {name: 0 for name in KINDS},
            }
        groups[key]["count"] += 1
        groups[key]["counts"][kind] += 1

    times = dict(db.execute(
        "SELECT run_id,captured_at FROM runs WHERE run_id IN (?,?)", (start, end)
    ))
    events = db.execute("""
        SELECT count(*) FROM versions
        WHERE run_id > ? AND run_id <= ? AND change_type='updated'
    """, (start, end)).fetchone()[0]
    return {
        "from_run": start, "to_run": end,
        "from_observed_at": times[start], "to_observed_at": times[end],
        "before_observed": len(before), "after_observed": len(after),
        "counts": dict(counts), "observed_update_events": events,
        "flows": sorted(groups.values(), key=lambda g: (-g["count"], g["id"])),
    }


def request_page(db, start, end, *, kind="all", flow=None, after_id=None, limit=12):
    before, after = snapshots(db, start, end)
    matched = 0
    page = []
    has_more = False
    for request_id, old, new, category, key in records(before, after):
        if (kind != "all" and kind != category) or (flow is not None and flow != key):
            continue
        matched += 1
        if after_id is not None and request_id <= after_id:
            continue
        if len(page) >= limit:
            has_more = True
            continue
        fields = {} if old is None else {
            field: {"before": old[field], "after": new[field]}
            for field in new if field != "service_request_number" and old[field] != new[field]
        }
        page.append({"request_id": request_id, "kind": category, "flow_id": key,
                     "before": old, "after": new, "fields_changed": fields})
    return {"matched": matched, "items": page,
            "next_cursor": page[-1]["request_id"] if has_more else None}
