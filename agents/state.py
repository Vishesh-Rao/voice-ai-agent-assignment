"""Shared state for the LangGraph graph."""
from __future__ import annotations

from typing import Any, Optional, TypedDict


class AgentState(TypedDict, total=False):
    # Call identity
    call_id: str
    visit_id: int
    visit: dict[str, Any]
    visit_date: str

    # Graph control
    stage: str                  # init | menu_input | details | offer_response | closed
    customer_input: Optional[str]
    no_answer: bool
    outbox: list[dict[str, Any]]      # agent messages produced during one graph invoke
    transcript: list[dict[str, Any]]  # full call transcript

    # Call progress
    turn_no: int
    attempt_no: int
    menu_attempts: int
    wrong_keys: list[str]
    menu_key: Optional[str]
    next_step: Optional[str]        # graph routing: detail_agent | rag_agent | decision_agent | human_handoff | end
    decision_action: Optional[str]  # apply | check_slot
    intent: Optional[str]        # confirm | reschedule | cancel | ...
    call_outcome: Optional[str]
    call_outcome_from: Optional[str]

    # Detail agent
    details: dict[str, Any]
    last_question: Optional[str]     # ask_problem | ask_landmark | ask_time
    question_text: Optional[str]
    rag_answer: Optional[str]

    # Decision agent
    pending_offer: Optional[dict[str, Any]]

    # End states
    handoff: Optional[dict[str, Any]]
    decision: Optional[dict[str, Any]]
    outcome: Optional[str]
    language: str
    llm_used: bool


def new_state(call_id: str, visit: dict[str, Any], attempt_no: int = 1) -> dict[str, Any]:
    """Build the initial state for one call."""
    return {
        "call_id": call_id,
        "visit_id": visit["visit_id"],
        "visit": visit,
        "visit_date": visit["visit_date"],
        "stage": "init",
        "customer_input": None,
        "no_answer": False,
        "outbox": [],
        "transcript": [],
        "turn_no": 0,
        "attempt_no": attempt_no,
        "menu_attempts": 0,
        "wrong_keys": [],
        "menu_key": None,
        "next_step": None,
        "decision_action": None,
        "intent": None,
        "call_outcome": None,
        "call_outcome_from": None,
        "details": {},
        "last_question": None,
        "question_text": None,
        "rag_answer": None,
        "pending_offer": None,
        "handoff": None,
        "decision": None,
        "outcome": None,
        "language": "en",
        "llm_used": False,
    }


def say(state: dict[str, Any], text: str, lang: Optional[str] = None) -> None:
    """Add one agent message to the outbox and to the transcript."""
    language = lang or state.get("language", "en")
    entry = {"speaker": "agent", "text": text, "lang": language}
    state["outbox"] = list(state.get("outbox") or []) + [entry]
    state["transcript"] = list(state.get("transcript") or []) + [entry]


def hear(state: dict[str, Any], text: str) -> None:
    """Add one customer message to the transcript. The caller bumps turn_no."""
    state["transcript"] = list(state.get("transcript") or []) + [
        {"speaker": "customer", "text": text}
    ]


def save_response(state: dict[str, Any], channel: str, menu_key: Optional[str],
                  customer_text: Optional[str], detected_intent: Optional[str],
                  outcome: str) -> None:
    """Store one customer response in PostgreSQL (call_responses)."""
    from db import postgres as pg

    pg.save_call_response(
        state["call_id"], state["visit_id"], state["visit"]["customer_id"],
        state["turn_no"], channel, menu_key, customer_text, None,
        detected_intent, outcome, state.get("attempt_no", 1),
    )


def log(state: dict[str, Any], agent: str, action: str, reason: str,
        human_handoff: bool = False, **extra: Any) -> None:
    """Write one agent decision log entry to MongoDB."""
    from db import mongo

    doc: dict[str, Any] = {
        "call_id": state["call_id"],
        "visit_id": state["visit_id"],
        "agent": agent,
        "action": action,
        "reason": reason,
        "human_handoff": human_handoff,
    }
    doc.update(extra)
    mongo.log_decision(doc)
