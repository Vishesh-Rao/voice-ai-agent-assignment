"""Clean terminal demo for screen recording.

Usage:
  python app.py demo                 Run all 10 calls fresh and print a readable report
  python app.py demo --pause         Stop for Enter between sections (easy to narrate)
  python app.py demo --pause-each    Also stop after each call
  python app.py demo --replay        Print the saved results/ without running the calls
  python app.py demo --plain         No colours (colours are also off when output is not a terminal)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import textwrap
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402
from data import mock_data  # noqa: E402
from data.scenarios import ALL_CALLS  # noqa: E402
from db import mongo  # noqa: E402
from db import postgres as pg  # noqa: E402

WIDTH = 88
RULE = "=" * WIDTH
RESULTS = config.RESULTS_DIR

_BOLD = "\033[1m"
_DIM = "\033[2m"
_CYAN = "\033[96m"
_GREEN = "\033[92m"
_RED = "\033[91m"
_RESET = "\033[0m"

COLOR = False

CHECK_LABELS = {
    "visit_status": "visit status",
    "handoff_category": "handoff",
    "outcomes": "responses",
    "do_not_call": "do_not_call flag",
    "waiting_list_customer": "waiting list",
}


def paint(text: str, code: str) -> str:
    return f"{code}{text}{_RESET}" if COLOR else text


def heading(title: str) -> None:
    print()
    print(paint(RULE, _CYAN))
    print(paint("  " + title.upper(), _BOLD))
    print(paint(RULE, _CYAN))


def _wrapped(text: str, indent: int = 4, width: int = WIDTH) -> None:
    lines = textwrap.wrap(text, width=max(20, width - indent)) or [""]
    for line in lines:
        print(" " * indent + line)


def _speak(label: str, text: str, indent: int = 4, label_w: int = 8) -> None:
    prefix = " " * indent + f"{label:<{label_w}}: "
    lines = textwrap.wrap(text, width=max(20, WIDTH - len(prefix) - 2)) or [""]
    print(prefix + lines[0])
    for extra in lines[1:]:
        print(" " * len(prefix) + extra)


def _pause(enabled: bool, hint: str) -> None:
    if not enabled:
        return
    try:
        input(paint(f"\n  -- {hint} - press Enter to continue --", _DIM))
    except (EOFError, KeyboardInterrupt):
        print()


def _visit_info(visit_id: int, visit_date: str) -> dict[str, str]:
    """Visit facts for the header line. Uses the database, falls back to mock data."""
    try:
        v = pg.get_visit(visit_id)
        return {
            "customer": v["customer_name"],
            "appliance": v["appliance"],
            "slot": f"{v['slot_start']}-{v['slot_end']}",
            "technician": v["technician_name"],
            "date": v["visit_date"],
        }
    except Exception:
        visit = next((x for x in mock_data.VISITS if x["visit_id"] == visit_id), None)
        customers = {c["customer_id"]: c["name"] for c in mock_data.CUSTOMERS}
        technicians = {t["technician_id"]: t["name"] for t in mock_data.TECHNICIANS}
        if visit is None:
            return {"customer": "?", "appliance": "?", "slot": "?", "technician": "?", "date": visit_date}
        start = visit["slot"]
        return {
            "customer": customers.get(visit["customer_id"], "?"),
            "appliance": visit["appliance"],
            "slot": f"{start}-{mock_data.slot_end_for(start)}",
            "technician": technicians.get(visit["technician_id"], "?"),
            "date": visit_date,
        }


def _check_text(ev: dict[str, Any]) -> str:
    parts = []
    for key, c in ev.get("checks", {}).items():
        label = CHECK_LABELS.get(key, key)
        actual, expected = c["actual"], c["expected"]
        if key == "waiting_list_customer":
            value = f"customer {actual} added" if actual else "not added"
        elif key == "outcomes":
            value = ", ".join(str(x) for x in actual)
        elif key == "do_not_call":
            value = "true" if actual else "false"
        elif actual is None:
            value = "none"
        else:
            value = str(actual)
        mark = "OK" if actual == expected else f"expected {expected}"
        parts.append(f"{label} = {value} ({mark})")
    return " | ".join(parts)


def print_case(index: int, total: int, case_no: Optional[int], ev: dict[str, Any],
               transcript: list[dict[str, Any]], info: dict[str, str], visit_id: int) -> None:
    case_label = f"Case {case_no}" if case_no is not None else "Extra call"
    title = ev.get("name") or ""
    print()
    print(paint(f"[{index}/{total}] {case_label} - {title}", _BOLD))
    print(f"    Visit {visit_id} | {info['customer']} | {info['appliance']} | "
          f"tomorrow {info['date']} {info['slot']} | technician {info['technician']}")
    has_customer = False
    for m in transcript or []:
        if m.get("speaker") == "customer":
            has_customer = True
        label = "Customer" if m.get("speaker") == "customer" else "Priya"
        _speak(label, str(m.get("text", "")))
    if not has_customer and "no_answer" in str(ev.get("checks", {}).get("outcomes", {}).get("actual", "")):
        _speak("Customer", "(no answer after 3 rings)")
    prefix = "    Check    : "
    check_lines = textwrap.wrap(_check_text(ev), width=WIDTH - len(prefix)) or [""]
    print(prefix + check_lines[0])
    for extra in check_lines[1:]:
        print(" " * len(prefix) + extra)
    if ev.get("passed"):
        print(f"    Result   : {paint('PASS', _GREEN + _BOLD)} - expected outcome matched")
    else:
        print(f"    Result   : {paint('FAIL', _RED + _BOLD)} - see the expected values above")
    print(paint("-" * WIDTH, _DIM))


def print_summary(test_results: list[dict[str, Any]]) -> None:
    heading("test case summary")
    print(f"  {'#':<4} {'Scenario':<47} {'Visit':<6} Result")
    print(f"  {'-' * 4} {'-' * 47} {'-' * 6} {'-' * 6}")
    for r in test_results:
        num = str(r["case"]) if r.get("case") is not None else "+"
        scenario = textwrap.shorten(str(r.get("name") or ""), width=46, placeholder="...")
        res = paint("PASS", _GREEN + _BOLD) if r.get("passed") else paint("FAIL", _RED + _BOLD)
        print(f"  {num:<4} {scenario:<47} {r['visit_id']:<6} {res}")
    passed = sum(1 for r in test_results if r.get("passed"))
    print()
    print(paint(f"  {passed} of {len(test_results)} calls passed.", _BOLD))
    print("  (# = assignment test case, + = extra normal confirmation call)")


def print_waiting(filled: list[dict[str, Any]], kept: list[dict[str, Any]]) -> None:
    heading("waiting list decisions (priority order)")
    if filled:
        print("  Booked from the waiting list into free slots:")
        for f in filled:
            line = (f"#{f['waiting_id']} {f['customer_name']} ({f['appliance']}) -> "
                    f"{f['slot']} with {f['technician']}")
            _wrapped("- " + line, indent=4)
    if kept:
        print()
        print("  Still waiting (no free technician for the preferred slot):")
        for k in kept:
            _wrapped(f"- #{k['waiting_id']} {k['customer_name']} ({k['appliance']}): {k['reason']}", indent=4)


def print_schedule(schedule_text: str) -> None:
    heading("tomorrow's schedule by technician (published final_schedule)")
    lines = schedule_text.strip("\n").splitlines()
    if lines and lines[0].upper().startswith("TOMORROW"):
        lines = lines[1:]
    while lines and set(lines[0].strip()) <= {"=", " "}:
        lines = lines[1:]
    for line in lines:
        s = line.rstrip()
        if not s.strip():
            print()
        elif s.strip().startswith("reason:"):
            _wrapped(s.strip(), indent=6)
        elif s.strip().startswith("Technician:"):
            print()
            print(paint("  " + s.strip(), _BOLD))
        else:
            print("  " + s.strip())


def print_handoffs(handoffs: list[dict[str, Any]]) -> None:
    heading("mongodb: cases sent to a human")
    print("  Query: db.agent_decision_logs.find({ human_handoff: true })")
    print()
    for h in handoffs:
        print(f"  - Visit {h.get('visit_id')} | agent: {h.get('agent')} | category: {h.get('handoff_category')}")
        _wrapped(str(h.get("reason", "")), indent=6)
    print()
    print(f"  {len(handoffs)} handoff cases found in agent_decision_logs.")
    print("  MongoDB also keeps one transcript document and one extracted JSON document per call.")


def print_guard(guard_text: str) -> None:
    heading("postgresql: double-booking guard")
    print("  Rule: one technician can hold only ONE active visit per date and slot.")
    print("  PostgreSQL enforces it with the partial unique index "
          "visits_one_active_visit_per_tech_slot.")
    print()
    keep_prefixes = ("Existing active visit", "Attempt:", "RESULT:", "CHECK:", "detail:")
    for line in guard_text.splitlines():
        s = line.strip()
        if s.startswith(keep_prefixes):
            _wrapped(s, indent=2)


def _count_schedule_rows(schedule_text: str) -> int:
    return sum(1 for line in schedule_text.splitlines() if re.match(r"^\d{2}:\d{2}-\d{2}:\d{2}\s*\|", line.strip()))


def print_final(passed: int, total: int, rows_count: int, filled_count: int, handoff_count: int,
                replay: bool) -> None:
    heading("result")
    print(f"  Calls passed          : {paint(f'{passed}/{total}', _GREEN + _BOLD)}")
    print(f"  Schedule rows         : {rows_count}  (bookings + {filled_count} from the waiting list)")
    print(f"  Human handoff cases   : {handoff_count}")
    print("  Saved in              : results/ (test_results, schedule, transcripts, mongo_queries, double_booking_guard)")
    if not replay:
        print()
        print(paint("  Video tip: run 'python app.py demo --pause' to narrate section by section, "
                    "or 'python app.py demo --replay' to show saved results instantly.", _DIM))


def main(argv: Optional[list[str]] = None) -> int:
    global COLOR
    parser = argparse.ArgumentParser(
        prog="python app.py demo",
        description="Readable terminal demo of the Voice AI Agent for screen recording.",
    )
    parser.add_argument("--pause", action="store_true", help="wait for Enter between sections")
    parser.add_argument("--pause-each", action="store_true", help="also wait for Enter after each call")
    parser.add_argument("--replay", action="store_true", help="show the saved results/ without running the calls")
    parser.add_argument("--plain", action="store_true", help="no colours")
    args = parser.parse_args(argv)

    COLOR = (not args.plain) and (not os.environ.get("NO_COLOR")) and sys.stdout.isatty()
    if COLOR and os.name == "nt":
        os.system("")  # enable ANSI colours on Windows terminals

    heading("voice ai agent demo - QuickFix Home Appliances")

    if args.replay:
        try:
            results = json.loads((RESULTS / "test_results.json").read_text(encoding="utf-8"))
            transcripts_docs = json.loads((RESULTS / "call_transcripts.json").read_text(encoding="utf-8"))
            waiting = json.loads((RESULTS / "waiting_list_decisions.json").read_text(encoding="utf-8"))
            mongo_demo = json.loads((RESULTS / "mongo_queries.json").read_text(encoding="utf-8"))
            schedule_text = (RESULTS / "schedule_by_technician.txt").read_text(encoding="utf-8")
            guard_text = (RESULTS / "double_booking_guard.txt").read_text(encoding="utf-8")
        except FileNotFoundError:
            print("  No saved results found. Run 'python app.py demo' or 'python app.py all' first.")
            return 1

        visit_date = results["visit_date"]
        test_results = results["results"]
        by_visit = {d["visit_id"]: d for d in transcripts_docs}
        filled = waiting.get("filled", [])
        kept = waiting.get("kept_waiting", [])
        handoffs = mongo_demo["query_find_human_handoff_cases"]["results"]

        print(f"  Mode     : replay of saved results in results/ (no new calls, no new LLM calls)")
        print(f"  Tomorrow : {visit_date}  (mock data, no real customers)")
        print(f"  Calls    : {len(test_results)} saved calls - transcript and checks for each")
        _pause(args.pause, "first call")
        total = len(test_results)
        for idx, r in enumerate(test_results, 1):
            tdoc = by_visit.get(r["visit_id"], {})
            info = _visit_info(r["visit_id"], visit_date)
            print_case(idx, total, r.get("case"), r, tdoc.get("transcript", []), info, r["visit_id"])
            if args.pause_each:
                _pause(True, "next call")
    else:
        print(f"  Mode     : live run - LangGraph agents + PostgreSQL + MongoDB + LLM")
        print(f"  LLM      : {config.LLM_MODEL if config.USE_LLM else 'rule fallback (USE_LLM=0)'}")
        print("  Agents   : calling_agent -> detail_agent / rag_agent -> decision_agent -> human_handoff")
        print()
        print("  Running 8 assignment cases + 2 normal confirmation calls. Each block prints when its call ends.")
        print(paint("  A live run takes about one minute. For an instant report use: python app.py demo --replay",
                    _DIM))
        from runner.run_all import execute_all

        total = len(ALL_CALLS)
        counter = {"n": 0}

        def on_call(call: dict[str, Any], evaluated: dict[str, Any], result: dict[str, Any]) -> None:
            counter["n"] += 1
            info = _visit_info(call["visit_id"], "")
            print_case(counter["n"], total, call.get("case"), evaluated, result.get("transcript") or [],
                       info, call["visit_id"])
            if args.pause_each:
                _pause(True, "next call")

        data = execute_all(progress=on_call)
        visit_date = data["visit_date"]
        test_results = data["test_results"]
        filled = data["decision"]["filled"]
        kept = data["decision"]["kept"]
        handoffs = mongo.human_handoff_cases()
        schedule_text = data["schedule_text"]
        guard_text = data["guard_text"]
        print(f"\n  Tomorrow (visit date): {visit_date}")

    _pause(args.pause, "test case summary")
    print_summary(test_results)
    _pause(args.pause, "waiting list")
    print_waiting(filled, kept)
    _pause(args.pause, "schedule")
    print_schedule(schedule_text)
    _pause(args.pause, "MongoDB handoffs")
    print_handoffs(handoffs)
    _pause(args.pause, "double-booking guard")
    print_guard(guard_text)
    _pause(args.pause, "final result")

    passed = sum(1 for r in test_results if r.get("passed"))
    print_final(passed, len(test_results), _count_schedule_rows(schedule_text), len(filled),
                len(handoffs), args.replay)
    return 0 if passed == len(test_results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
