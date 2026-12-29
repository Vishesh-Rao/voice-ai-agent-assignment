"""Typed demo: play the customer yourself on a visit of tomorrow.

Start with:  python app.py interactive --visit 5
Type keypad digits (1, 2, 3, 7 ...) or free text in English / Hindi.
Type /status to see the visit, /schedule to see tomorrow's schedule, /quit to end.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agents.decision_agent import build_tomorrow_schedule  # noqa: E402
from agents.graph import build_graph  # noqa: E402
from agents.state import new_state  # noqa: E402
from db import postgres as pg  # noqa: E402
from runner.simulate import save_call_documents  # noqa: E402


def _print_agent(outbox) -> None:
    for m in outbox or []:
        print(f"  Priya [{m.get('lang', 'en')}]: {m['text']}")


def main(visit_id: int = 1) -> int:
    try:
        visit = pg.get_visit(visit_id)
    except ValueError:
        print(f"Visit {visit_id} not found. Run 'python app.py reset' first.")
        return 1
    if visit["status"] != "pending_confirmation":
        print(f"Note: visit {visit_id} already has status '{visit['status']}'. Run 'python app.py reset' for a clean demo.")

    graph = build_graph()
    call_id = f"interactive-visit{visit_id}"
    cfg = {"configurable": {"thread_id": call_id}}
    result = graph.invoke(new_state(call_id, visit), cfg)
    print(f"\n=== Call to {visit['customer_name']} ({visit['phone']}) about {visit['appliance']} "
          f"on {visit['visit_date']} {visit['slot_start']}-{visit['slot_end']} ===")
    _print_agent(result.get("outbox"))
    print("Type your reply as the customer (digit or text). Commands: /status /schedule /quit")

    while True:
        try:
            text = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            continue
        if text == "/quit":
            break
        if text == "/status":
            v = pg.get_visit(visit_id)
            print(f"  visit {visit_id}: status={v['status']} reason={v.get('decision_reason')}")
            for h in pg.handoffs_for(visit_id):
                print(f"  handoff: {h['category']} - {h['reason']}")
            continue
        if text == "/schedule":
            for r in pg.schedule_by_technician(visit["visit_date"]):
                print(f"  {r['technician']:<16} {r['slot_start']}-{r['slot_end']} {r['customer']:<16} "
                      f"{r['appliance']:<16} {r['status']:<24} {r['source']}")
            continue
        if text == "/build":
            summary = build_tomorrow_schedule(visit["visit_date"])
            print(f"  schedule built: {len(summary['booking_rows'])} booking rows, "
                  f"{len(summary['filled'])} waiting-list rows, {len(summary['kept'])} kept waiting")
            continue

        result = graph.invoke({"outbox": [], "customer_input": text, "no_answer": False}, cfg)
        _print_agent(result.get("outbox"))
        reply = "\n".join(m["text"] for m in result.get("outbox") or [])
        if reply:
            pg.update_call_response_reply(call_id, result["turn_no"], reply)
        if result.get("stage") == "closed":
            break

    save_call_documents(visit, result)
    v = pg.get_visit(visit_id)
    print(f"\nCall ended. Visit {visit_id} status: {v['status']}")
    print(f"Reason: {v.get('decision_reason')}")
    print("Transcript and extracted JSON saved in MongoDB. Run 'python app.py queries' to review.")
    return 0


if __name__ == "__main__":
    vid = 1
    if "--visit" in sys.argv:
        vid = int(sys.argv[sys.argv.index("--visit") + 1])
    raise SystemExit(main(vid))
