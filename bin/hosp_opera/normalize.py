"""Normalization and checkpoint logic for OHIP polling business events.

Payload fields per https://docs.oracle.com/en/industries/hospitality/integration-platform/ohipu/c_interpreting_the_event.htm
(see docs/API_FACTS.md section 1.4).
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

MAX_SEEN_IDS = 5000
# UNVERIFIED: createdDateTime carries no timezone in the documented example
# ("2021-06-03 16:45:48.0"). It is interpreted as UTC.
_TIME_FORMATS = ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S")


def parse_created(value: str | None) -> float | None:
    if not value:
        return None
    text = value.strip().replace("Z", "")
    for fmt in _TIME_FORMATS:
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            continue
    return None


def event_key(raw: dict[str, Any]) -> str:
    """Stable unique key: businessEventId.id, else header.actionId, else a content hash."""
    beid = (raw.get("businessEventId") or {}).get("id")
    if beid:
        return f"be:{beid}"
    header = (raw.get("businessEvent") or {}).get("header") or {}
    if header.get("actionId"):
        return f"ac:{header['actionId']}"
    digest = hashlib.sha256(json.dumps(raw, sort_keys=True, default=str).encode()).hexdigest()
    return f"h:{digest[:32]}"


def normalize_polling_event(raw: dict[str, Any]) -> dict[str, Any]:
    """Map a polling business event to Hospitality field names (search-time props do the same)."""
    event = raw.get("businessEvent") or {}
    header = event.get("header") or {}
    return {
        "pms_vendor": "oracle_opera_cloud",
        "pms_module": header.get("moduleName"),
        "pms_event_name": header.get("actionType"),
        "object_id": header.get("primaryKey"),
        "user_ref": header.get("publisherId"),
        "property_code": header.get("hotelId"),
        "event_time": parse_created(header.get("createdDateTime")),
        "changes": [
            {
                "field": d.get("dataElement"),
                "old": d.get("oldValue"),
                "new": d.get("newValue"),
                "scope_from": d.get("scopeFrom"),
                "scope_to": d.get("scopeTo"),
            }
            for d in event.get("detail") or []
            if isinstance(d, dict)
        ],
        "event_key": event_key(raw),
    }


def new_state() -> dict[str, Any]:
    return {"seen": [], "last_time": None, "total": 0}


def filter_new(
    events: list[dict[str, Any]], state: dict[str, Any] | None
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Drop events already ingested (by event_key); return new events and the updated state.

    OHIP acknowledgement semantics are not documented on the pages read (API_FACTS U-ack),
    so duplicates are removed client-side with a bounded memory of recent keys.
    """
    state = dict(state or new_state())
    seen_list = list(state.get("seen") or [])
    seen = set(seen_list)
    fresh = []
    last_time = state.get("last_time")
    for raw in events:
        key = event_key(raw)
        if key in seen:
            continue
        seen.add(key)
        seen_list.append(key)
        fresh.append(raw)
        created = parse_created(((raw.get("businessEvent") or {}).get("header") or {}).get("createdDateTime"))
        if created is not None and (last_time is None or created > last_time):
            last_time = created
    state["seen"] = seen_list[-MAX_SEEN_IDS:]
    state["last_time"] = last_time
    state["total"] = int(state.get("total") or 0) + len(fresh)
    return fresh, state


def parse_hotel_ids(value: str | None) -> list[str]:
    return [h.strip() for h in (value or "").split(",") if h.strip()]
