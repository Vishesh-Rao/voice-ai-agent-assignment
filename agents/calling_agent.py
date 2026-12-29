"""Calling agent: starts the call, plays the IVR menu and handles missed calls."""
from __future__ import annotations

from typing import Any

import config
from agents import detail_agent
from agents.llm import understand_turn, visit_context
from agents.messages import msg
from agents.state import AgentState, hear, log, save_response, say


def _greeting(s: dict[str, Any]) -> str:
    v = s["visit"]
    return msg(
        "greeting", "en",
        agent=config.AGENT_NAME,
        company=config.COMPANY_NAME,
        appliance=v["appliance"],
        slot=f"{v['slot_start']} to {v['slot_end']}",
    )


def calling_agent_node(state: AgentState) -> dict[str, Any]:
    """LangGraph node: greeting, keypad menu, free-text at the menu, no answer."""
    s = dict(state)
    s["next_step"] = "end"

    # First invoke of the call: play the greeting and offer the menu.
    if s.get("stage") == "init":
        say(s, _greeting(s), "en")
        s["stage"] = "menu_input"
        log(s, "calling_agent", "call_started",
            f"Call started for visit {s['visit_id']}; greeting and IVR menu played.")
        return s

    # Missed call: no input at all.
    if s.get("no_answer"):
        s["turn_no"] = s.get("turn_no", 0) + 1
        s["call_outcome"] = "no_answer"
        s["outcome"] = "no_answer"
        save_response(s, "no_answer", None, None, None, "no_answer")
        log(s, "calling_agent", "no_answer",
            f"No answer after {config.MAX_RINGS} rings. Retry call planned at {config.RETRY_CALL_TIME}.")
        s["decision_action"] = "apply"
        s["next_step"] = "decision_agent"
        s["stage"] = "closed"
        return s

    text = (s.get("customer_input") or "").strip()
    s["turn_no"] = s.get("turn_no", 0) + 1
    hear(s, text)
    lang = s.get("language", "en")

    # --- Keypad input -------------------------------------------------------
    if text in {"1", "2", "3"}:
        s["menu_key"] = text
        if text == "1":
            s["intent"] = "confirm"
            save_response(s, "ivr_keypad", "1", text, "confirm", "confirm_selected")
            log(s, "calling_agent", "menu_confirm", "Customer pressed 1 to confirm the visit.")
            detail_agent.advance(s)
            return s
        if text == "2":
            s["intent"] = "cancel"
            s["call_outcome"] = "cancelled"
            s["outcome"] = "cancelled"
            save_response(s, "ivr_keypad", "2", text, "cancel", "cancel_selected")
            say(s, msg("cancelled", lang), lang)
            log(s, "calling_agent", "menu_cancel", "Customer pressed 2 to cancel the visit.")
            s["decision_action"] = "apply"
            s["next_step"] = "decision_agent"
            s["stage"] = "closed"
            return s
        # text == "3"
        s["intent"] = "reschedule"
        save_response(s, "ivr_keypad", "3", text, "reschedule", "reschedule_selected")
        say(s, msg("thanks_reschedule", lang), lang)
        log(s, "calling_agent", "menu_reschedule", "Customer pressed 3 to change the time of the visit.")
        detail_agent.advance(s)
        return s

    # Any other single digit is a wrong menu key.
    if len(text) == 1 and text.isdigit():
        s["menu_key"] = text
        s["menu_attempts"] = s.get("menu_attempts", 0) + 1
        s["wrong_keys"] = list(s.get("wrong_keys") or []) + [text]
        save_response(s, "ivr_keypad", text, text, None, "wrong_key")
        log(s, "calling_agent", "wrong_key",
            f"Customer pressed '{text}', which is not a menu option "
            f"({s['menu_attempts']} of {config.MAX_INVALID_INPUTS}).")
        if s["menu_attempts"] >= config.MAX_INVALID_INPUTS:
            keys = ", ".join(s["wrong_keys"])
            s["handoff"] = {
                "category": "wrong_key",
                "agent": "calling_agent",
                "reason": (f"Customer pressed invalid menu key(s) {keys} {s['menu_attempts']} times "
                           f"and could not choose an option. Human to call the customer back."),
                "visit_status": "pending_human",
                "customer_message": msg("handoff_wrong_key", lang),
            }
            s["next_step"] = "human_handoff"
        else:
            say(s, msg("invalid_key", lang, key=text), lang)
        return s

    # --- Free-text reply at the menu (Hindi / English / Hinglish) -----------
    u, mode = understand_turn(text, visit_context(s["visit"], s), s.get("details") or {}, None)
    if (u.safety_risk or u.intent != "other" or u.details.preferred_slot
            or u.details.preferred_time_unclear):
        outcome = detail_agent.advance(s, u, mode)
        save_response(s, "free_text", None, text, u.intent, outcome)
        return s

    # Not understood at all.
    s["menu_attempts"] = s.get("menu_attempts", 0) + 1
    save_response(s, "free_text", None, text, u.intent or "other", "unclear")
    say(s, msg("invalid_freetext", lang), lang)
    log(s, "calling_agent", "unclear_menu_reply",
        f"Free-text reply was not understood: '{text}' ({s['menu_attempts']} of {config.MAX_INVALID_INPUTS}).")
    if s["menu_attempts"] >= config.MAX_INVALID_INPUTS:
        s["handoff"] = {
            "category": "unclear_details",
            "agent": "calling_agent",
            "reason": (f"Customer gave unclear replies at the menu ({s['menu_attempts']} times): "
                       f"'{text}'. Human to call the customer back."),
            "visit_status": "pending_human",
            "already_said": True,
            "customer_message": "",
        }
        s["next_step"] = "human_handoff"
    return s
