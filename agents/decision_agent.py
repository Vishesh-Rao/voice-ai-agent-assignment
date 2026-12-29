"""Decision agent: slot availability, full-slot offers, waiting list and the final schedule.

It owns every change to visits.status and final_schedule, so the schedule rules
live in one place. PostgreSQL's partial unique index is the last line of defence
against double booking; the code here checks first for a friendly reply.
"""
from __future__ import annotations

import re
from typing import Any, Optional

import psycopg2

import config
from agents.llm import understand_turn, visit_context
from agents.messages import msg, slot_label
from agents.state import AgentState, hear, log, save_response, say
from data import mock_data
from db import mongo
from db import postgres as pg

STATUS_MAP = {
    "confirmed": "confirmed",
    "rescheduled": "rescheduled",
    "no_answer": "no_answer_retry",
    "escalated": "urgent_human",
    "pending_human": "pending_human",
    "dnc_hold": "do_not_call_hold",
    "pending_confirmation": "pending_human",
}


# ----------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------
def _skill(visit: dict[str, Any]) -> Optional[str]:
    return mock_data.required_skill(visit["appliance"])


def _split(slot: str) -> tuple[str, str]:
    start = slot[:5]
    return start, mock_data.slot_end_for(start)


def _free_techs(visit: dict[str, Any], start: str) -> list[dict[str, Any]]:
    return pg.free_technicians(visit["visit_date"], start, _skill(visit),
                               exclude_visit_id=visit["visit_id"])


def _alternatives(visit: dict[str, Any], requested_slot: str) -> list[str]:
    alts = []
    for start, _ in config.SLOTS:
        slot = f"{start}-{mock_data.slot_end_for(start)}"
        if slot == requested_slot:
            continue
        if _free_techs(visit, start):
            alts.append(slot)
    return alts


def _add_to_waiting_list(s: dict[str, Any], slot: str) -> int:
    visit = s["visit"]
    details = s.get("details") or {}
    start, end = _split(slot)
    existing = pg.get_waiting_list()
    priority = max((w["priority"] for w in existing), default=0) + 1
    problem = details.get("appliance_and_problem") or visit.get("problem")
    wid = pg.add_waiting_list_entry(
        visit["customer_id"], visit["appliance"], problem, start, end,
        priority=priority, flexible=False,
    )
    log(s, "decision_agent", "waiting_list_added",
        f"Customer {visit['customer_id']} added to waiting list entry #{wid} for {slot} (priority {priority}).",
        waiting_id=wid, slot=slot, priority=priority)
    return wid


# ----------------------------------------------------------------------------
# Outcomes
# ----------------------------------------------------------------------------
def _apply_outcome(s: dict[str, Any]) -> dict[str, Any]:
    """Write the call outcome to PostgreSQL (visit status + decision log)."""
    visit = s["visit"]
    outcome = s.get("call_outcome") or s.get("outcome")
    vid = visit["visit_id"]
    if outcome == "confirmed":
        reason = "Customer confirmed tomorrow's visit on the call."
        pg.set_visit_status(vid, "confirmed", reason)
        log(s, "decision_agent", "visit_confirmed", reason, visit_status="confirmed")
    elif outcome == "cancelled":
        reason = "Customer cancelled tomorrow's visit on the call. The slot is free for the waiting list."
        pg.set_visit_status(vid, "cancelled", reason)
        log(s, "decision_agent", "visit_cancelled", reason, visit_status="cancelled")
    elif outcome == "no_answer":
        reason = (f"No answer after {config.MAX_RINGS} rings. "
                  f"Retry call planned at {config.RETRY_CALL_TIME}; the slot stays held for now.")
        pg.set_visit_status(vid, "no_answer", reason)
        log(s, "decision_agent", "no_answer_retry", reason,
            visit_status="no_answer", retry_time=config.RETRY_CALL_TIME)
    else:
        reason = f"Call ended with outcome '{outcome}'."
    s["outcome"] = outcome
    s["stage"] = "closed"
    s["next_step"] = "end"
    return s


# ----------------------------------------------------------------------------
# Reschedule: a named slot from the customer
# ----------------------------------------------------------------------------
def _check_slot(s: dict[str, Any]) -> dict[str, Any]:
    visit = s["visit"]
    lang = s.get("language", "en")
    details = s.get("details") or {}
    slot = details.get("preferred_slot")
    s["next_step"] = "end"
    if not slot:
        s["handoff"] = {
            "category": "unclear_details", "agent": "decision_agent",
            "reason": "Customer asked to reschedule but no exact slot was understood. Human to call back.",
            "visit_status": "pending_human", "already_said": True, "customer_message": "",
        }
        s["next_step"] = "human_handoff"
        return s

    start, end = _split(slot)
    skill = _skill(visit)
    techs = _free_techs(visit, start)
    if techs:
        tech = techs[0]
        try:
            pg.reschedule_visit(visit["visit_id"], tech["technician_id"], start, end)
        except psycopg2.errors.UniqueViolation:
            tech = None
        if tech is not None:
            reason = (f"Customer asked for {slot_label(slot)}. A free {skill} technician "
                      f"({tech['name']}) was available, so the visit was moved.")
            pg.update_call_response_reply(s["call_id"], s["turn_no"], None, "rescheduled")
            say(s, msg("rescheduled_ok", lang, slot=slot_label(slot), technician=tech["name"]), lang)
            s["call_outcome"] = "rescheduled"
            s["outcome"] = "rescheduled"
            s["stage"] = "closed"
            log(s, "decision_agent", "reschedule_accepted", reason,
                visit_status="rescheduled", slot=slot, technician=tech["name"])
            return s

    # Slot is full: offer other free slots for the same skill.
    alts = _alternatives(visit, slot)
    if alts:
        alt_text = " or ".join(slot_label(a) for a in alts)
        say(s, msg("slot_full_offer", lang, slot=slot_label(slot), alternatives=alt_text), lang)
        s["pending_offer"] = {"requested_slot": slot, "alternatives": alts}
        s["stage"] = "offer_response"
        s["last_question"] = None
        reason = (f"Requested slot {slot} has no free {skill} technician. "
                  f"Offered alternatives: {', '.join(alts)}.")
        pg.update_call_response_reply(s["call_id"], s["turn_no"], None, "full_slot_offer")
        log(s, "decision_agent", "slot_full_offer", reason,
            requested_slot=slot, alternatives=alts)
        return s

    # No alternative at all.
    wid = _add_to_waiting_list(s, slot)
    say(s, msg("slot_full_no_alt", lang, slot=slot_label(slot)), lang)
    reason = (f"Requested slot {slot} has no free {skill} technician and no other slot is free. "
              f"Customer added to waiting list entry #{wid}. Current visit stays held; human to call.")
    pg.update_call_response_reply(s["call_id"], s["turn_no"], None, "full_slot")
    s["handoff"] = {
        "category": "full_slot", "agent": "decision_agent", "reason": reason,
        "visit_status": "pending_human", "already_said": True, "customer_message": "",
    }
    s["next_step"] = "human_handoff"
    return s


# ----------------------------------------------------------------------------
# Reschedule: customer replies to a full-slot offer
# ----------------------------------------------------------------------------
def _handle_offer_reply(s: dict[str, Any]) -> dict[str, Any]:
    visit = s["visit"]
    offer = s.get("pending_offer") or {}
    requested = offer.get("requested_slot")
    alts = offer.get("alternatives") or []
    text = (s.get("customer_input") or "").strip()
    s["next_step"] = "end"
    s["turn_no"] = s.get("turn_no", 0) + 1
    hear(s, text)

    u, mode = understand_turn(text, visit_context(visit, s), s.get("details") or {}, None)
    if mode == "llm":
        s["llm_used"] = True
    if u.language == "hi":
        s["language"] = "hi"
    lang = s.get("language", "en")

    if u.safety_risk:
        say(s, msg("safety_reply", lang), lang)
        save_response(s, "free_text", None, text, "other", "safety_escalation")
        s["handoff"] = {
            "category": "urgent_safety", "agent": "decision_agent",
            "reason": f"URGENT SAFETY: customer reported a safety risk while discussing a new slot: '{text}'.",
            "visit_status": "escalated", "already_said": True, "customer_message": "",
        }
        s["next_step"] = "human_handoff"
        return s
    if u.intent == "do_not_call":
        save_response(s, "free_text", None, text, u.intent, "do_not_call")
        s["handoff"] = {
            "category": "do_not_call", "agent": "decision_agent",
            "reason": f"Customer said '{text}'. Number added to the do-not-call list; human to contact by SMS.",
            "visit_status": "dnc_hold", "customer_message": msg("dnc_reply", lang),
        }
        s["pending_offer"] = None
        s["next_step"] = "human_handoff"
        return s
    if u.intent == "cancel":
        save_response(s, "free_text", None, text, u.intent, "cancel")
        s["intent"] = "cancel"
        s["call_outcome"] = "cancelled"
        say(s, msg("cancelled", lang), lang)
        s["pending_offer"] = None
        log(s, "decision_agent", "customer_cancelled", f"Customer cancelled while replying to the slot offer: '{text}'.")
        return _apply_outcome(s)
    if u.intent == "question":
        s["question_text"] = text
        save_response(s, "free_text", None, text, u.intent, "question")
        s["next_step"] = "rag_agent"
        return s

    t = text.lower().strip()
    negated = bool(re.match(r"^(no\b|nahi|nahin|not\b|don't|do not|only\b)", t)) \
        or " only " in f" {t} " or "nahi" in t or "नहीं" in t or "मत" in t
    positive = u.intent == "confirm" or any(
        w in t for w in ("yes", "ok", "okay", "fine", "works", "work for me", "theek", "thik",
                         "haan", "हाँ", "हां", "sure", "book", "chalega")
    )
    slot = u.details.preferred_slot
    chosen = None
    if not negated:
        if slot and slot in alts:
            chosen = slot
        elif positive and alts:
            chosen = alts[0]

    if chosen:
        start, end = _split(chosen)
        skill = _skill(visit)
        techs = _free_techs(visit, start)
        tech = techs[0] if techs else None
        booked = False
        if tech is not None:
            try:
                pg.reschedule_visit(visit["visit_id"], tech["technician_id"], start, end)
                booked = True
            except psycopg2.errors.UniqueViolation:
                booked = False
        if booked:
            save_response(s, "free_text", None, text, u.intent, "rescheduled")
            say(s, msg("rescheduled_ok", lang, slot=slot_label(chosen), technician=tech["name"]), lang)
            s["call_outcome"] = "rescheduled"
            s["outcome"] = "rescheduled"
            s["pending_offer"] = None
            s["stage"] = "closed"
            reason = (f"Customer accepted the offered slot {chosen}; visit moved to {tech['name']} "
                      f"({skill}).")
            log(s, "decision_agent", "reschedule_accepted", reason,
                visit_status="rescheduled", slot=chosen, technician=tech["name"])
            return s

    # Declined the alternatives: waiting list + human handoff.
    wid = _add_to_waiting_list(s, requested)
    save_response(s, "free_text", None, text, u.intent or "reschedule", "offer_declined")
    current = slot_label(f"{visit['slot_start']}-{visit['slot_end']}")
    say(s, msg("offer_declined", lang,
               slot=slot_label(requested), current_slot=current,
               technician=visit.get("technician_name", "")), lang)
    reason = (f"Requested slot {slot_label(requested)} is full for {_skill(visit)}. "
              f"Alternatives ({', '.join(slot_label(a) for a in alts)}) were offered and declined. "
              f"Customer added to waiting list entry #{wid}. Current visit at {current} stays held; "
              "human to call about the waiting list.")
    s["handoff"] = {
        "category": "full_slot", "agent": "decision_agent", "reason": reason,
        "visit_status": "pending_human", "already_said": True, "customer_message": "",
    }
    s["pending_offer"] = None
    s["next_step"] = "human_handoff"
    return s


def decision_node(state: AgentState) -> dict[str, Any]:
    """LangGraph node: apply an outcome, check a requested slot or handle an offer reply."""
    s = dict(state)
    action = s.get("decision_action")
    s["decision_action"] = None
    if action == "check_slot":
        return _check_slot(s)
    if action == "apply":
        return _apply_outcome(s)
    if s.get("stage") == "offer_response":
        return _handle_offer_reply(s)
    return _apply_outcome(s)


# ----------------------------------------------------------------------------
# Final schedule for tomorrow (run after all calls)
# ----------------------------------------------------------------------------
def build_tomorrow_schedule(visit_date: str) -> dict[str, Any]:
    """Publish tomorrow's schedule in final_schedule and fill free slots from the waiting list."""
    pg.clear_final_schedule(visit_date)
    rows: list[dict[str, Any]] = []

    # 1) Every active visit of tomorrow becomes one final_schedule row.
    for v in pg.visits_for_schedule(visit_date):
        status = STATUS_MAP.get(v["status"], "pending_human")
        reason = v.get("decision_reason") or f"Visit status after the confirmation calls: {v['status']}."
        row = {
            "visit_date": visit_date,
            "technician_id": v["technician_id"],
            "slot_start": v["slot_start"],
            "slot_end": v["slot_end"],
            "visit_id": v["visit_id"],
            "customer_id": v["customer_id"],
            "appliance": v["appliance"],
            "status": status,
            "reason": reason,
            "source": "booking",
        }
        pg.insert_final_schedule(row)
        rows.append({**row, "technician": v["technician_name"], "customer": v["customer_name"]})

    # 2) Waiting list, highest priority first: try the preferred slot, then any slot if flexible.
    filled: list[dict[str, Any]] = []
    kept: list[dict[str, Any]] = []
    for w in pg.get_waiting_list(status="waiting"):
        pref_slot = (f"{w['preferred_start']}-{w['preferred_end']}"
                     if w.get("preferred_start") and w.get("preferred_end") else None)
        candidates: list[str] = []
        if w.get("preferred_start"):
            candidates.append(w["preferred_start"])
        if w.get("flexible"):
            for start, _ in config.SLOTS:
                if start not in candidates:
                    candidates.append(start)
        skill = mock_data.required_skill(w["appliance"])
        booked = None
        for start in candidates:
            techs = pg.free_technicians(visit_date, start, skill)
            if techs:
                booked = (start, techs[0])
                break
        if booked:
            start, tech = booked
            end = mock_data.slot_end_for(start)
            slot = f"{start}-{end}"
            reason = (f"Waiting-list customer (priority {w['priority']}) got the free {slot} slot "
                      f"with {tech['name']} ({skill}).")
            new_visit_id = pg.insert_waiting_list_visit({
                "customer_id": w["customer_id"],
                "technician_id": tech["technician_id"],
                "visit_date": visit_date,
                "slot_start": start,
                "slot_end": end,
                "appliance": w["appliance"],
                "problem": w["problem"],
                "reason": reason,
            })
            pg.mark_waiting_booked(w["waiting_id"])
            row = {
                "visit_date": visit_date,
                "technician_id": tech["technician_id"],
                "slot_start": start,
                "slot_end": end,
                "visit_id": new_visit_id,
                "customer_id": w["customer_id"],
                "appliance": w["appliance"],
                "status": "filled_from_waiting_list",
                "reason": reason,
                "source": "waiting_list",
            }
            pg.insert_final_schedule(row)
            mongo.log_decision({
                "call_id": "decision-agent", "visit_id": new_visit_id,
                "agent": "decision_agent", "action": "waiting_list_booked",
                "reason": reason, "human_handoff": False,
                "waiting_id": w["waiting_id"], "customer_id": w["customer_id"],
                "slot": slot, "technician": tech["name"],
            })
            filled.append({
                "waiting_id": w["waiting_id"], "customer_id": w["customer_id"],
                "customer_name": w["customer_name"], "appliance": w["appliance"],
                "slot": slot, "technician": tech["name"],
                "new_visit_id": new_visit_id, "reason": reason,
            })
        else:
            reason = (f"Preferred slot {pref_slot or 'any'} has no free {skill} technician for "
                      f"'{w['appliance']}'; customer stays on the waiting list.")
            mongo.log_decision({
                "call_id": "decision-agent", "visit_id": None,
                "agent": "decision_agent", "action": "waiting_list_kept",
                "reason": reason, "human_handoff": False,
                "waiting_id": w["waiting_id"], "customer_id": w["customer_id"],
                "slot": pref_slot,
            })
            kept.append({
                "waiting_id": w["waiting_id"], "customer_id": w["customer_id"],
                "customer_name": w["customer_name"], "appliance": w["appliance"],
                "reason": reason,
            })

    return {"visit_date": visit_date, "booking_rows": rows, "filled": filled, "kept": kept}
