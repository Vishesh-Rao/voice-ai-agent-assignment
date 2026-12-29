"""Run the full demo: seed databases, run all 10 calls, build tomorrow's schedule,
check the double-booking guard and write the result files."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import psycopg2  # noqa: E402

import config  # noqa: E402
from agents.decision_agent import build_tomorrow_schedule  # noqa: E402
from agents.graph import build_graph  # noqa: E402
from data.scenarios import ALL_CALLS  # noqa: E402
from db import mongo  # noqa: E402
from db import postgres as pg  # noqa: E402
from runner.simulate import call_id_for, run_call  # noqa: E402

RESULTS = config.RESULTS_DIR


def evaluate_call(call: dict[str, Any]) -> dict[str, Any]:
    """Compare the real database state with the expected result of the scenario."""
    visit = pg.get_visit(call["visit_id"])
    exp = call.get("expected") or {}
    checks: dict[str, dict[str, Any]] = {}

    checks["visit_status"] = {"expected": exp.get("visit_status"), "actual": visit["status"]}

    handoffs = pg.handoffs_for(call["visit_id"])
    actual_category = handoffs[-1]["category"] if handoffs else None
    if "handoff_category" in exp:
        checks["handoff_category"] = {"expected": exp["handoff_category"], "actual": actual_category}

    if "outcomes" in exp:
        rows = pg.call_responses_for(call["visit_id"])
        checks["outcomes"] = {"expected": exp["outcomes"], "actual": [r["outcome"] for r in rows]}

    if "do_not_call" in exp:
        checks["do_not_call"] = {"expected": exp["do_not_call"], "actual": bool(visit.get("do_not_call"))}

    if "waiting_list_customer" in exp:
        customer_id = exp["waiting_list_customer"]
        entries = [w for w in pg.get_waiting_list() if w["customer_id"] == customer_id and w["status"] == "waiting"]
        checks["waiting_list_customer"] = {
            "expected": customer_id, "actual": entries[0]["customer_id"] if entries else None,
        }

    passed = all(c["expected"] == c["actual"] for c in checks.values())
    return {
        "case": call.get("case"),
        "name": call.get("name") or call.get("behaviour"),
        "visit_id": call["visit_id"],
        "call_id": call_id_for(call),
        "passed": passed,
        "checks": checks,
    }


def double_booking_demo(visit_date: str) -> str:
    """Try to book a technician twice in the same slot. The database must refuse."""
    lines = [
        "DOUBLE-BOOKING GUARD DEMO",
        "=========================",
        "",
        "Rule: one technician can hold only ONE active visit per date and time slot.",
        "PostgreSQL enforces this with the partial unique index",
        "  visits_one_active_visit_per_tech_slot ON visits (technician_id, visit_date, slot_start)",
        "  WHERE status <> 'cancelled'",
        "",
    ]
    visit = pg.get_visit(4)  # Ravi Kumar, tomorrow, 11:00-13:00
    sql = (
        "INSERT INTO visits (visit_id, customer_id, technician_id, visit_date, slot_start, slot_end, "
        "appliance, problem) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
    )
    params = (999, 11, visit["technician_id"], visit_date, visit["slot_start"], visit["slot_end"],
              "Test appliance", "Double-booking test")
    lines.append(
        f"Existing active visit: visit_id={visit['visit_id']} ({visit['customer_name']}) with "
        f"technician {visit['technician_name']} (id {visit['technician_id']}) at "
        f"{visit['slot_start']}-{visit['slot_end']}."
    )
    lines.append(
        f"Attempt: INSERT visit_id=999, customer_id=11, technician_id={visit['technician_id']}, "
        f"visit_date={visit_date}, slot={visit['slot_start']}-{visit['slot_end']}."
    )
    try:
        with pg.connect() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
        lines.append("RESULT: UNEXPECTED - the insert succeeded!")
    except psycopg2.errors.UniqueViolation as exc:
        lines.append(f"RESULT: BLOCKED as expected -> {type(exc).__name__}: {str(exc).strip().splitlines()[0]}")
        lines.append(f"  detail: {getattr(exc, 'diag', None).message_detail if getattr(exc, 'diag', None) else ''}")
    try:
        pg.get_visit(999)
        lines.append("CHECK: visit 999 exists (unexpected).")
    except ValueError:
        lines.append("CHECK: visit 999 is not in the table (transaction rolled back).")

    lines.append("")
    lines.append("Same rule on the published schedule: final_schedule has")
    lines.append("  CONSTRAINT final_schedule_one_visit_per_tech_slot UNIQUE (technician_id, visit_date, slot_start)")
    try:
        with pg.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """INSERT INTO final_schedule (visit_date, technician_id, slot_start, slot_end,
                                               visit_id, customer_id, appliance, status, reason)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (visit_date, visit["technician_id"], visit["slot_start"], visit["slot_end"],
                 999, 11, "Test appliance", "confirmed", "Double-booking test"),
            )
        lines.append("RESULT: UNEXPECTED - duplicate final_schedule row was accepted!")
    except psycopg2.errors.UniqueViolation as exc:
        lines.append(f"RESULT: BLOCKED as expected -> {type(exc).__name__}: {str(exc).strip().splitlines()[0]}")
    return "\n".join(lines) + "\n"


def schedule_text(rows: list[dict[str, Any]], visit_date: str) -> str:
    """Readable 'tomorrow's schedule by technician' report."""
    lines = [f"TOMORROW'S SCHEDULE BY TECHNICIAN ({visit_date})", "=" * 64, ""]
    current = None
    for r in rows:
        if r["technician"] != current:
            current = r["technician"]
            lines.append(f"\nTechnician: {current}")
        lines.append(
            f"  {r['slot_start']}-{r['slot_end']} | {r['customer']} ({r['phone']}) | {r['appliance']} | "
            f"{r['status']} | source={r['source']}"
        )
        lines.append(f"      reason: {r['reason']}")
    if not rows:
        lines.append("(no rows)")
    lines.append("")
    return "\n".join(lines)


def results_markdown(test_results: list[dict[str, Any]], visit_date: str) -> str:
    lines = [
        "# Test case results",
        "",
        f"Visit date (tomorrow): **{visit_date}**",
        "",
        "| # | Scenario | Visit | Result | Expected vs actual |",
        "|---|----------|-------|--------|--------------------|",
    ]
    for r in test_results:
        case = r["case"] if r["case"] is not None else "extra"
        checks = "<br>".join(
            f"{k}: expected `{c['expected']}` / actual `{c['actual']}`" for k, c in r["checks"].items()
        )
        lines.append(f"| {case} | {r['name']} | {r['visit_id']} | {'PASS' if r['passed'] else 'FAIL'} | {checks} |")
    lines.append("")
    return "\n".join(lines)


def write_result_files(visit_date: str, test_results: list[dict[str, Any]],
                       decision: dict[str, Any], guard_text: str,
                       schedule_rows: list[dict[str, Any]]) -> str:
    """Write every result file in results/. Returns the schedule text."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    schedule_out = schedule_text(schedule_rows, visit_date)

    (RESULTS / "test_results.json").write_text(
        json.dumps({"visit_date": visit_date, "results": test_results}, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    (RESULTS / "test_results.md").write_text(results_markdown(test_results, visit_date), encoding="utf-8")
    (RESULTS / "schedule_by_technician.txt").write_text(schedule_out, encoding="utf-8")
    (RESULTS / "double_booking_guard.txt").write_text(guard_text, encoding="utf-8")

    transcripts = mongo.all_transcripts()
    (RESULTS / "call_transcripts.json").write_text(
        json.dumps(transcripts, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )

    extracted_docs = mongo.all_extracted_details()
    one_extracted = next((d for d in extracted_docs if d.get("visit_id") == 7), extracted_docs[0] if extracted_docs else None)
    one_transcript = mongo.latest_transcript(7)
    mongo_demo = {
        "database": config.MONGO_DB,
        "query_find_human_handoff_cases": {
            "collection": "agent_decision_logs",
            "filter": {"human_handoff": True},
            "count": len(mongo.human_handoff_cases()),
            "results": mongo.human_handoff_cases(),
        },
        "one_saved_transcript_document": one_transcript,
        "one_saved_extracted_json_document": one_extracted,
    }
    (RESULTS / "mongo_queries.json").write_text(
        json.dumps(mongo_demo, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )

    waiting = {
        "visit_date": visit_date,
        "schedule_rows_from_waiting_list": [r for r in schedule_rows if r["source"] == "waiting_list"],
        "waiting_list_after_calls_and_schedule": pg.get_waiting_list(),
        "filled": decision["filled"],
        "kept_waiting": decision["kept"],
    }
    (RESULTS / "waiting_list_decisions.json").write_text(
        json.dumps(waiting, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    return schedule_out


def execute_all(progress=None) -> dict[str, Any]:
    """Seed the databases, run all calls, build the schedule, test the guard and write results."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    pg.init_db()
    visit_date = pg.seed_db()
    mongo.reset()
    graph = build_graph()
    test_results: list[dict[str, Any]] = []
    for call in ALL_CALLS:
        result = run_call(graph, call)
        evaluated = evaluate_call(call)
        evaluated["llm_used"] = bool(result.get("llm_used"))
        test_results.append(evaluated)
        if progress is not None:
            progress(call, evaluated, result)
    decision = build_tomorrow_schedule(visit_date)
    guard_text = double_booking_demo(visit_date)
    schedule_rows = pg.schedule_by_technician(visit_date)
    schedule_out = write_result_files(visit_date, test_results, decision, guard_text, schedule_rows)
    return {
        "visit_date": visit_date,
        "test_results": test_results,
        "decision": decision,
        "guard_text": guard_text,
        "schedule_rows": schedule_rows,
        "schedule_text": schedule_out,
    }


def main() -> int:
    print("1) Creating tables and seeding mock data ...")
    print("2) Running the 8 test cases and 2 normal calls through the LangGraph app ...")

    def _progress(call, evaluated, result):
        label = evaluated["case"] if evaluated["case"] is not None else "extra"
        print(f"   case {label}: visit {call['visit_id']} -> {evaluated['checks']['visit_status']['actual']} "
              f"({'PASS' if evaluated['passed'] else 'FAIL'})")

    data = execute_all(progress=_progress)
    print(f"   visit date: {data['visit_date']}")
    print("3) Built tomorrow's schedule and filled free slots from the waiting list ...")
    print("4) Tested the double-booking guard ...")

    test_results = data["test_results"]
    decision = data["decision"]
    passed = sum(1 for r in test_results if r["passed"])
    print(f"\nTest cases passed: {passed}/{len(test_results)}")
    print(f"Final schedule rows: {len(data['schedule_rows'])} "
          f"({len(decision['booking_rows'])} from bookings, {len(decision['filled'])} from waiting list)")
    print(f"Result files written to: {RESULTS}")
    return 0 if passed == len(test_results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
