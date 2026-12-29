"""MongoDB access layer.

MongoDB keeps the free-form, high-volume records: call transcripts, extracted JSON
and agent decision logs. Their shape changes often and each visit can have a
different set of fields, so a document store fits better than fixed tables.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from pymongo import MongoClient, DESCENDING

from config import MONGO_URI, MONGO_DB

_client: Optional[MongoClient] = None


def client() -> MongoClient:
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    return _client


def db():
    return client()[MONGO_DB]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def reset() -> None:
    """Drop the three collections so every demo run starts clean."""
    database = db()
    for name in ("call_transcripts", "extracted_details", "agent_decision_logs"):
        database[name].delete_many({})


# ----------------------------------------------------------------------------
# Writes
# ----------------------------------------------------------------------------
def save_transcript(doc: dict[str, Any]) -> str:
    doc.setdefault("created_at", now_iso())
    result = db().call_transcripts.insert_one(doc)
    return str(result.inserted_id)


def save_extracted_details(doc: dict[str, Any]) -> str:
    doc.setdefault("created_at", now_iso())
    result = db().extracted_details.insert_one(doc)
    return str(result.inserted_id)


def log_decision(doc: dict[str, Any]) -> str:
    doc.setdefault("created_at", now_iso())
    result = db().agent_decision_logs.insert_one(doc)
    return str(result.inserted_id)


# ----------------------------------------------------------------------------
# Queries used in the demo
# ----------------------------------------------------------------------------
def human_handoff_cases() -> list[dict[str, Any]]:
    """Decision logs that were sent to a human team member."""
    cursor = db().agent_decision_logs.find(
        {"human_handoff": True},
        {"_id": 0, "visit_id": 1, "agent": 1, "action": 1, "handoff_category": 1,
         "reason": 1, "created_at": 1},
    ).sort("created_at", DESCENDING)
    return list(cursor)


def latest_transcript(visit_id: int) -> Optional[dict[str, Any]]:
    return db().call_transcripts.find_one(
        {"visit_id": visit_id}, {"_id": 0}, sort=[("created_at", DESCENDING)]
    )


def all_transcripts() -> list[dict[str, Any]]:
    return list(db().call_transcripts.find({}, {"_id": 0}).sort("visit_id", 1))


def all_extracted_details() -> list[dict[str, Any]]:
    return list(db().extracted_details.find({}, {"_id": 0}).sort("visit_id", 1))


def all_decision_logs() -> list[dict[str, Any]]:
    return list(db().agent_decision_logs.find({}, {"_id": 0}).sort("created_at", 1))
