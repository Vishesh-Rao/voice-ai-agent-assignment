"""Detail agent: collects the problem, landmark and preferred time from free text.

It understands Hindi, English or Hinglish replies through the LangChain model
(`agents.llm.understand_turn`) and keeps a typed dict of what the customer said.
The same `advance` step is also called by the calling agent after a menu key or
a free-text reply, so the logic lives in one place.
"""
from __future__ import annotations

from typing import Any, Optional

from agents.llm import TurnUnderstanding, understand_turn, visit_context
from agents.messages import msg, slot_label
from agents.state import AgentState, hear, log, save_response, say


def _ask(s: dict[str, Any], question: str, lang: str) -> None:
    s["last_question"] = question
    s["stage"] = "details"
    say(s, msg(question, lang), lang)


def advance(s: dict[str, Any], u: Optional[TurnUnderstanding] = None, mode: str = "rules") -> str:
    """Merge the understood turn into the state and pick the next step.

    Returns the response outcome that the caller stores in call_responses.
    """
    if u is not None:
        d = s.setdefault("details", {})
        ud = u.details
        skip_details = u.intent in ("cancel", "do_not_call", "question") or u.safety_risk
        if not skip_details:
            last_q = s.get("last_question")
            # True when the customer is answering the problem or landmark question:
            # time words from that turn must not mark the visit as "unclear time".
            detail_answer = ((last_q == "ask_problem" and bool(ud.appliance_and_problem))
                             or (last_q == "ask_landmark" and bool(ud.address_landmark)))
            # Keep the first clear answer for each field; a later turn must not overwrite it.
            if ud.appliance_and_problem and not d.get("appliance_and_problem"):
                d["appliance_and_problem"] = ud.appliance_and_problem
            if ud.address_landmark and (not d.get("address_landmark")
                                        or last_q == "ask_landmark"):
                d["address_landmark"] = ud.address_landmark
            if ud.preferred_slot:
                d["preferred_slot"] = ud.preferred_slot
                d["preferred_time_unclear"] = False
            if not detail_answer:
                if ud.preferred_time_text:
                    d["preferred_time_text"] = ud.preferred_time_text
                if ud.preferred_time_unclear and not d.get("preferred_slot"):
                    d["preferred_time_unclear"] = True
        if mode == "llm":
            s["llm_used"] = True
        if u.language == "hi":
            s["language"] = "hi"
        elif u.language == "hinglish" and s.get("visit", {}).get("preferred_language") == "hi":
            s["language"] = "hi"
        if u.intent == "confirm" and s.get("intent") is None:
            s["intent"] = "confirm"
        elif u.intent == "reschedule" and s.get("intent") != "reschedule":
            s["intent"] = "reschedule"

    d = s.get("details") or {}
    visit = s["visit"]
    lang = s.get("language", "en")
    current_slot = slot_label(f"{visit['slot_start']}-{visit['slot_end']}")
    text = (s.get("customer_input") or "").strip()
    s["next_step"] = "end"

    # --- High-priority intents that matter at any stage ---------------------
    if u is not None and u.safety_risk:
        say(s, msg("safety_reply", lang), lang)
        s["handoff"] = {
            "category": "urgent_safety",
            "agent": "detail_agent",
            "reason": (f"URGENT SAFETY: customer reported a safety risk on visit {s['visit_id']}: "
                       f"'{text}'. Visit escalated; human team to call back within 15 minutes."),
            "visit_status": "escalated",
            "already_said": True,
            "customer_message": "",
        }
        log(s, "detail_agent", "safety_escalation", f"Safety risk reported: '{text}'.")
        s["next_step"] = "human_handoff"
        return "safety_escalation"

    if u is not None and u.intent == "do_not_call":
        s["handoff"] = {
            "category": "do_not_call",
            "agent": "detail_agent",
            "reason": (f"Customer said '{text}'. Number added to the do-not-call list; "
                       "no more calls from the phone agent. Human to contact by SMS about tomorrow's visit."),
            "visit_status": "dnc_hold",
            "customer_message": msg("dnc_reply", lang),
        }
        s["next_step"] = "human_handoff"
        return "do_not_call"

    if u is not None and u.intent == "cancel":
        after_confirm = s.get("intent") == "confirm"
        s["intent"] = "cancel"
        s["call_outcome"] = "cancelled"
        s["outcome"] = "cancelled"
        say(s, msg("cancelled_after_confirm" if after_confirm else "cancelled", lang), lang)
        log(s, "detail_agent", "customer_cancelled",
            f"Customer cancelled the visit: '{text}'." + (" (change of mind after pressing 1)" if after_confirm else ""))
        s["decision_action"] = "apply"
        s["next_step"] = "decision_agent"
        return "cancel"

    if u is not None and u.intent == "question":
        s["question_text"] = text
        s["next_step"] = "rag_agent"
        return "question"

    # --- Reschedule flow: problem -> landmark -> preferred time -------------
    if s.get("intent") == "reschedule":
        if not d.get("appliance_and_problem"):
            _ask(s, "ask_problem", lang)
            return "details_requested"
        if not d.get("address_landmark"):
            _ask(s, "ask_landmark", lang)
            return "details_requested"
        if d.get("preferred_slot"):
            s["last_question"] = None
            s["stage"] = "details"
            s["decision_action"] = "check_slot"
            s["next_step"] = "decision_agent"
            return "reschedule_requested"
        if d.get("preferred_time_unclear"):
            say(s, msg("unclear_time", lang,
                       time=d.get("preferred_time_text") or "not clear",
                       slot=current_slot), lang)
            s["handoff"] = {
                "category": "unclear_details",
                "agent": "detail_agent",
                "reason": (f"Customer asked to change the time of visit {s['visit_id']} but the time is unclear: "
                           f"'{d.get('preferred_time_text') or text}'. Problem and landmark were noted. "
                           "Human to call and agree an exact slot."),
                "visit_status": "pending_human",
                "already_said": True,
                "customer_message": "",
            }
            s["next_step"] = "human_handoff"
            return "unclear_time"
        _ask(s, "ask_time", lang)
        return "time_requested"

    # --- Confirm flow: problem -> landmark -> confirm -----------------------
    if s.get("intent") == "confirm":
        if not d.get("appliance_and_problem"):
            _ask(s, "ask_problem", lang)
            return "details_requested"
        if not d.get("address_landmark"):
            _ask(s, "ask_landmark", lang)
            return "details_requested"
        s["last_question"] = None
        s["call_outcome"] = "confirmed"
        s["outcome"] = "confirmed"
        say(s, msg("confirmed", lang, slot=current_slot,
                   technician=visit.get("technician_name", "")), lang)
        log(s, "detail_agent", "details_complete",
            f"Problem and landmark collected for visit {s['visit_id']}; customer confirmed.")
        s["decision_action"] = "apply"
        s["next_step"] = "decision_agent"
        return "confirmed"

    # No intent yet (not expected from the calling agent): ask for the problem.
    _ask(s, "ask_problem", lang)
    return "details_requested"


def detail_agent_node(state: AgentState) -> dict[str, Any]:
    """LangGraph node: understand one customer reply during the detail stage."""
    s = dict(state)
    s["next_step"] = "end"
    text = (s.get("customer_input") or "").strip()
    s["turn_no"] = s.get("turn_no", 0) + 1
    hear(s, text)
    u, mode = understand_turn(
        text, visit_context(s["visit"], s), s.get("details") or {}, s.get("last_question")
    )
    outcome = advance(s, u, mode)
    save_response(s, "free_text", None, text, u.intent, outcome)
    return s
