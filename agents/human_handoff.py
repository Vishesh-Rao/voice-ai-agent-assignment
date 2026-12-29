"""Human handoff node: records the handoff, updates the visit and speaks the reply."""
from __future__ import annotations

from typing import Any

from agents.messages import msg
from agents.state import AgentState, log, say
from db import postgres as pg

OUTCOME_BY_CATEGORY = {
    "urgent_safety": "escalated",
    "wrong_key": "pending_human",
    "unclear_details": "pending_human",
    "full_slot": "pending_human",
    "price_question": "confirmed",
    "faq_unanswered": "pending_human",
    "do_not_call": "dnc_hold",
}


def human_handoff_node(state: AgentState) -> dict[str, Any]:
    """LangGraph node: one place that saves handoffs and closes the call."""
    s = dict(state)
    s["next_step"] = "end"
    h = s.get("handoff") or {}
    category = h.get("category") or "other"
    lang = s.get("language", "en")
    visit = s["visit"]

    if not h.get("already_said"):
        if h.get("prepend_answer"):
            say(s, h["prepend_answer"], lang)
        text = h.get("customer_message") or ("" if h.get("prepend_answer") else msg("handoff_generic", lang))
        if text:
            say(s, text, lang)

    reason = h.get("reason") or f"Handoff: {category}."
    status = h.get("visit_status") or "pending_human"

    pg.add_human_handoff(visit["visit_id"], visit["customer_id"], category, reason)
    pg.set_visit_status(visit["visit_id"], status, reason)
    if category == "do_not_call":
        pg.set_do_not_call(visit["customer_id"])

    s["outcome"] = OUTCOME_BY_CATEGORY.get(category, status)
    s["stage"] = "closed"
    log(s, h.get("agent", "human_handoff"), f"handoff_{category}", reason,
        human_handoff=True, handoff_category=category, visit_status=status)
    return s
