"""Run one scripted phone call through the real LangGraph app.

The customer side is scripted; every agent reply, state change, database write
and model call is real.
"""
from __future__ import annotations

from typing import Any

from agents.state import new_state
from db import mongo
from db import postgres as pg


def call_id_for(call: dict[str, Any]) -> str:
    tag = f"case{call['case']}" if call.get("case") else "extra"
    return f"call-{tag}-visit{call['visit_id']}"


def save_call_documents(visit: dict[str, Any], result: dict[str, Any]) -> None:
    """Save the call transcript and the extracted JSON in MongoDB."""
    handoff = result.get("handoff") or {}
    mongo.save_transcript({
        "call_id": result.get("call_id"),
        "visit_id": visit["visit_id"],
        "visit_date": visit["visit_date"],
        "customer_id": visit["customer_id"],
        "customer_name": visit["customer_name"],
        "language": result.get("language", "en"),
        "call_outcome": result.get("outcome"),
        "handoff_category": handoff.get("category"),
        "llm_used": bool(result.get("llm_used")),
        "turns": result.get("turn_no", 0),
        "transcript": result.get("transcript") or [],
    })

    details = result.get("details") or {}
    mongo.save_extracted_details({
        "call_id": result.get("call_id"),
        "visit_id": visit["visit_id"],
        "customer_id": visit["customer_id"],
        "intent": result.get("intent"),
        "call_outcome": result.get("outcome"),
        "language": result.get("language", "en"),
        "llm_used": bool(result.get("llm_used")),
        "extracted": {
            "appliance_and_problem": details.get("appliance_and_problem"),
            "address_landmark": details.get("address_landmark"),
            "preferred_time_text": details.get("preferred_time_text"),
            "preferred_slot": details.get("preferred_slot"),
            "preferred_time_unclear": bool(details.get("preferred_time_unclear")),
        },
        "visit": {
            "visit_id": visit["visit_id"],
            "appliance": visit["appliance"],
            "problem": visit["problem"],
            "slot_start": visit["slot_start"],
            "slot_end": visit["slot_end"],
            "technician_name": visit.get("technician_name"),
        },
    })


def run_call(graph, call: dict[str, Any]) -> dict[str, Any]:
    """Drive one call: greeting, then one graph invoke per scripted customer turn."""
    visit = pg.get_visit(call["visit_id"])
    call_id = call_id_for(call)
    cfg = {"configurable": {"thread_id": call_id}}

    # Greeting + IVR menu.
    result = graph.invoke(new_state(call_id, visit), cfg)

    for turn in call["script"]:
        payload: dict[str, Any] = {"outbox": []}
        if turn.get("no_answer"):
            payload["no_answer"] = True
            payload["customer_input"] = None
        else:
            payload["no_answer"] = False
            payload["customer_input"] = turn["text"]
        result = graph.invoke(payload, cfg)
        # Store the agent reply on the call_responses row of this turn.
        reply = "\n".join(m["text"] for m in result.get("outbox") or [])
        if reply:
            pg.update_call_response_reply(call_id, result["turn_no"], reply)

    save_call_documents(visit, result)
    return result
