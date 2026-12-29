#!/usr/bin/env python3
"""Command line entry point for the Voice AI Agent demo.

Usage:
  python app.py all                     Seed DB, run all 10 calls, build schedule, write results
  python app.py demo                    Live run with a clean, readable report (best for the video)
  python app.py demo --pause --replay   Readable report of saved results, stop for Enter between sections
  python app.py interactive --visit 5   Play the customer yourself on one visit
  python app.py status                  Show visit statuses, waiting list and schedule
  python app.py reset                   Recreate the tables and mock data, clear MongoDB
  python app.py queries                 Show the schedule by technician and human handoff cases
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402
from db import mongo  # noqa: E402
from db import postgres as pg  # noqa: E402


def cmd_reset() -> int:
    visit_date = pg.init_db() or None
    visit_date = pg.seed_db()
    mongo.reset()
    print(f"PostgreSQL tables recreated and seeded. MongoDB collections cleared. Visit date: {visit_date}")
    return 0


def cmd_status() -> int:
    with pg.connect() as conn, pg.cursor(conn) as cur:
        cur.execute(
            """SELECT v.visit_id, c.name AS customer, t.name AS technician,
                      v.slot_start, v.slot_end, v.appliance, v.status,
                      (SELECT COUNT(*) FROM human_handoffs h WHERE h.visit_id = v.visit_id) AS handoffs
               FROM visits v
               JOIN customers c ON c.customer_id = v.customer_id
               JOIN technicians t ON t.technician_id = v.technician_id
               ORDER BY v.visit_id"""
        )
        rows = cur.fetchall()
    print("VISITS")
    for r in rows:
        print(f"  visit {r['visit_id']:>2} | {r['customer']:<15} | {r['technician']:<15} | "
              f"{pg.hhmm(r['slot_start'])}-{pg.hhmm(r['slot_end'])} | {r['appliance']:<15} | "
              f"{r['status']:<21} | handoffs={r['handoffs']}")
    waiting = pg.get_waiting_list()
    print("\nWAITING LIST")
    for w in waiting:
        print(f"  #{w['waiting_id']} | {w['customer_name']:<15} | {w['appliance']:<15} | "
              f"preferred={w['preferred_start']}-{w['preferred_end']} | priority={w['priority']} | "
              f"flexible={w['flexible']} | status={w['status']}")
    return 0


def cmd_queries() -> int:
    dates = []
    with pg.connect() as conn, pg.cursor(conn) as cur:
        cur.execute("SELECT DISTINCT visit_date FROM visits ORDER BY visit_date")
        dates = [r["visit_date"].isoformat() for r in cur.fetchall()]
    if not dates:
        print("No data. Run 'python app.py all' first.")
        return 1
    visit_date = dates[-1]
    rows = pg.schedule_by_technician(visit_date)
    print(f"TOMORROW'S SCHEDULE BY TECHNICIAN ({visit_date})")
    if not rows:
        print("  final_schedule is empty. Run 'python app.py all' first.")
    for r in rows:
        print(f"  {r['technician']:<15} | {r['slot_start']}-{r['slot_end']} | {r['customer']:<15} | "
              f"{r['appliance']:<15} | {r['status']:<24} | source={r['source']}")
    cases = mongo.human_handoff_cases()
    print(f"\nMONGO: agent_decision_logs with human_handoff=true ({len(cases)})")
    for c in cases:
        print(f"  visit {c.get('visit_id')} | {c.get('agent')} | {c.get('handoff_category')} | {c.get('reason')}")
    return 0


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "all"
    if cmd == "all":
        from runner.run_all import main as run_all_main
        return run_all_main()
    if cmd == "demo":
        from runner.demo import main as demo_main
        return demo_main(argv[2:])
    if cmd == "interactive":
        from runner.interactive import main as interactive_main
        vid = int(argv[argv.index("--visit") + 1]) if "--visit" in argv else 1
        return interactive_main(vid)
    if cmd == "status":
        return cmd_status()
    if cmd == "reset":
        return cmd_reset()
    if cmd == "queries":
        return cmd_queries()
    print(__doc__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
