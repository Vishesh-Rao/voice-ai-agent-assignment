"""PostgreSQL access layer.

PostgreSQL keeps the records that need strong rules: customers, visits, technicians,
the waiting list, every call response and the final schedule.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Optional

import psycopg2
import psycopg2.extras

from config import PG_DSN
from data import mock_data

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def _dsn_with_db(dbname: str) -> str:
    base, _, _ = PG_DSN.rpartition("/")
    return f"{base}/{dbname}"


@contextmanager
def connect():
    """Open a connection, commit on success, roll back on error."""
    conn = psycopg2.connect(PG_DSN)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def cursor(conn):
    return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)


def hhmm(value) -> str:
    """Turn a TIME value into 'HH:MM'."""
    if isinstance(value, time):
        return value.strftime("%H:%M")
    return str(value)[:5]


# ----------------------------------------------------------------------------
# Setup
# ----------------------------------------------------------------------------
def init_db() -> None:
    """Create the database when missing, then create the tables."""
    dbname = PG_DSN.rpartition("/")[2]
    admin = psycopg2.connect(_dsn_with_db("postgres"))
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE DATABASE "{dbname}"')
    finally:
        admin.close()

    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with connect() as conn, conn.cursor() as cur:
        cur.execute(sql)


def seed_db(visit_date: Optional[str] = None) -> str:
    """Insert mock technicians, customers, visits and waiting list. Returns the visit date."""
    visit_date = visit_date or mock_data.tomorrow_iso()
    with connect() as conn, cursor(conn) as cur:
        for t in mock_data.TECHNICIANS:
            cur.execute(
                "INSERT INTO technicians (technician_id, name, skills) VALUES (%s, %s, %s)",
                (t["technician_id"], t["name"], t["skills"]),
            )
        for c in mock_data.CUSTOMERS:
            cur.execute(
                """INSERT INTO customers (customer_id, name, phone, address, preferred_language)
                   VALUES (%s, %s, %s, %s, %s)""",
                (c["customer_id"], c["name"], c["phone"], c["address"], c["preferred_language"]),
            )
        for v in mock_data.VISITS:
            slot_start = v["slot"]
            cur.execute(
                """INSERT INTO visits (visit_id, customer_id, technician_id, visit_date,
                                       slot_start, slot_end, appliance, problem)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (v["visit_id"], v["customer_id"], v["technician_id"], visit_date,
                 slot_start, mock_data.slot_end_for(slot_start), v["appliance"], v["problem"]),
            )
        for w in mock_data.WAITING_LIST:
            cur.execute(
                """INSERT INTO waiting_list (waiting_id, customer_id, appliance, problem,
                                             preferred_start, preferred_end, flexible, priority)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (w["waiting_id"], w["customer_id"], w["appliance"], w["problem"],
                 w["preferred_start"], w["preferred_end"], w["flexible"], w["priority"]),
            )
    return visit_date


def reset_and_seed() -> str:
    init_db()
    return seed_db()


# ----------------------------------------------------------------------------
# Read helpers
# ----------------------------------------------------------------------------
def get_visit(visit_id: int) -> dict[str, Any]:
    with connect() as conn, cursor(conn) as cur:
        cur.execute(
            """SELECT v.*, c.name AS customer_name, c.phone, c.address, c.do_not_call,
                      c.preferred_language, t.name AS technician_name, t.skills AS technician_skills
               FROM visits v
               JOIN customers c ON c.customer_id = v.customer_id
               JOIN technicians t ON t.technician_id = v.technician_id
               WHERE v.visit_id = %s""",
            (visit_id,),
        )
        row = cur.fetchone()
    if row is None:
        raise ValueError(f"visit {visit_id} not found")
    row["visit_date"] = row["visit_date"].isoformat()
    row["slot_start"] = hhmm(row["slot_start"])
    row["slot_end"] = hhmm(row["slot_end"])
    if row.get("original_slot_start"):
        row["original_slot_start"] = hhmm(row["original_slot_start"])
    return dict(row)


def free_technicians(visit_date: str, slot_start: str, skill: Optional[str],
                     exclude_visit_id: Optional[int] = None) -> list[dict[str, Any]]:
    """Technicians who have the skill and no active visit in that slot."""
    with connect() as conn, cursor(conn) as cur:
        cur.execute(
            """SELECT t.technician_id, t.name, t.skills
               FROM technicians t
               WHERE t.active = TRUE
                 AND (%s IS NULL OR %s = ANY(t.skills))
                 AND NOT EXISTS (
                     SELECT 1 FROM visits v
                     WHERE v.technician_id = t.technician_id
                       AND v.visit_date = %s
                       AND v.slot_start = %s
                       AND v.status <> 'cancelled'
                       AND (%s IS NULL OR v.visit_id <> %s)
                 )
               ORDER BY array_length(t.skills, 1), t.technician_id""",
            (skill, skill, visit_date, slot_start, exclude_visit_id, exclude_visit_id),
        )
        return [dict(r) for r in cur.fetchall()]


def visit_slots(visit_date: str) -> dict[str, set[int]]:
    """Map slot_start -> technician ids that already hold an active visit."""
    from config import SLOTS

    taken: dict[str, set[int]] = {s: set() for s, _ in SLOTS}
    with connect() as conn, cursor(conn) as cur:
        cur.execute(
            """SELECT slot_start, technician_id FROM visits
               WHERE visit_date = %s AND status <> 'cancelled'""",
            (visit_date,),
        )
        for r in cur.fetchall():
            taken.setdefault(hhmm(r["slot_start"]), set()).add(r["technician_id"])
    return taken


def visits_for_schedule(visit_date: str) -> list[dict[str, Any]]:
    """Active visits of a day, with customer and technician names."""
    with connect() as conn, cursor(conn) as cur:
        cur.execute(
            """SELECT v.*, c.name AS customer_name, c.phone, t.name AS technician_name
               FROM visits v
               JOIN customers c ON c.customer_id = v.customer_id
               JOIN technicians t ON t.technician_id = v.technician_id
               WHERE v.visit_date = %s AND v.status <> 'cancelled'
               ORDER BY v.slot_start, v.technician_id""",
            (visit_date,),
        )
        rows = []
        for r in cur.fetchall():
            d = dict(r)
            d["slot_start"] = hhmm(d["slot_start"])
            d["slot_end"] = hhmm(d["slot_end"])
            d["visit_date"] = d["visit_date"].isoformat()
            rows.append(d)
        return rows


def get_waiting_list(status: Optional[str] = None) -> list[dict[str, Any]]:
    with connect() as conn, cursor(conn) as cur:
        sql = """SELECT w.*, c.name AS customer_name, c.phone
                 FROM waiting_list w JOIN customers c ON c.customer_id = w.customer_id"""
        params: tuple = ()
        if status:
            sql += " WHERE w.status = %s"
            params = (status,)
        sql += " ORDER BY w.priority, w.created_at"
        cur.execute(sql, params)
        rows = []
        for r in cur.fetchall():
            d = dict(r)
            d["preferred_start"] = hhmm(d["preferred_start"]) if d["preferred_start"] else None
            d["preferred_end"] = hhmm(d["preferred_end"]) if d["preferred_end"] else None
            d["created_at"] = d["created_at"].isoformat()
            rows.append(d)
        return rows


# ----------------------------------------------------------------------------
# Write helpers (used by the agents)
# ----------------------------------------------------------------------------
def save_call_response(call_id: str, visit_id: int, customer_id: int, turn_no: int,
                       channel: str, menu_key: Optional[str], customer_text: Optional[str],
                       agent_reply: Optional[str], detected_intent: Optional[str],
                       outcome: str, attempt_no: int = 1) -> None:
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO call_responses (call_id, visit_id, customer_id, attempt_no, turn_no,
                                           channel, menu_key, customer_text, agent_reply,
                                           detected_intent, outcome)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (call_id, visit_id, customer_id, attempt_no, turn_no, channel, menu_key,
             customer_text, agent_reply, detected_intent, outcome),
        )


def update_call_response_reply(call_id: str, turn_no: int, agent_reply: Optional[str],
                               outcome: Optional[str] = None) -> None:
    """The reply is often written one graph node after the response is stored."""
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE call_responses
               SET agent_reply = COALESCE(%s, agent_reply),
                   outcome = COALESCE(%s, outcome)
               WHERE call_id = %s AND turn_no = %s""",
            (agent_reply, outcome, call_id, turn_no),
        )


def set_visit_status(visit_id: int, status: str, reason: str) -> None:
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE visits SET status = %s, decision_reason = %s, updated_at = now() WHERE visit_id = %s",
            (status, reason, visit_id),
        )


def set_do_not_call(customer_id: int) -> None:
    with connect() as conn, conn.cursor() as cur:
        cur.execute("UPDATE customers SET do_not_call = TRUE WHERE customer_id = %s", (customer_id,))


def reschedule_visit(visit_id: int, technician_id: int, slot_start: str, slot_end: str) -> None:
    """Move a visit to a new technician/slot. The unique index blocks double bookings."""
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE visits
               SET original_technician_id = COALESCE(original_technician_id, technician_id),
                   original_slot_start = COALESCE(original_slot_start, slot_start),
                   technician_id = %s, slot_start = %s, slot_end = %s,
                   status = 'rescheduled', updated_at = now()
               WHERE visit_id = %s""",
            (technician_id, slot_start, slot_end, visit_id),
        )


def add_waiting_list_entry(customer_id: int, appliance: str, problem: Optional[str],
                           preferred_start: Optional[str], preferred_end: Optional[str],
                           priority: int = 1, flexible: bool = False) -> int:
    with connect() as conn, cursor(conn) as cur:
        cur.execute("SELECT COALESCE(MAX(waiting_id), 0) + 1 AS next_id FROM waiting_list")
        next_id = cur.fetchone()["next_id"]
        cur.execute(
            """INSERT INTO waiting_list (waiting_id, customer_id, appliance, problem,
                                         preferred_start, preferred_end, flexible, priority)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (next_id, customer_id, appliance, problem, preferred_start, preferred_end, flexible, priority),
        )
    return next_id


def add_human_handoff(visit_id: int, customer_id: int, category: str, reason: str) -> None:
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO human_handoffs (visit_id, customer_id, category, reason) VALUES (%s, %s, %s, %s)",
            (visit_id, customer_id, category, reason),
        )


def insert_waiting_list_visit(visit: dict[str, Any]) -> int:
    """Create a confirmed visit for a waiting-list customer. Raises UniqueViolation on a clash."""
    with connect() as conn, cursor(conn) as cur:
        cur.execute("SELECT COALESCE(MAX(visit_id), 0) + 1 AS next_id FROM visits")
        new_id = cur.fetchone()["next_id"]
        cur.execute(
            """INSERT INTO visits (visit_id, customer_id, technician_id, visit_date,
                                   slot_start, slot_end, appliance, problem, status,
                                   decision_reason, source)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'confirmed', %s, 'waiting_list')""",
            (new_id, visit["customer_id"], visit["technician_id"], visit["visit_date"],
             visit["slot_start"], visit["slot_end"], visit["appliance"], visit["problem"],
             visit["reason"]),
        )
    return new_id


def mark_waiting_booked(waiting_id: int) -> None:
    with connect() as conn, conn.cursor() as cur:
        cur.execute("UPDATE waiting_list SET status = 'booked' WHERE waiting_id = %s", (waiting_id,))


def clear_final_schedule(visit_date: str) -> None:
    with connect() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM final_schedule WHERE visit_date = %s", (visit_date,))


def insert_final_schedule(row: dict[str, Any]) -> None:
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO final_schedule (visit_date, technician_id, slot_start, slot_end,
                                           visit_id, customer_id, appliance, status, reason, source)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (row["visit_date"], row["technician_id"], row["slot_start"], row["slot_end"],
             row["visit_id"], row["customer_id"], row["appliance"], row["status"],
             row["reason"], row.get("source", "booking")),
        )


# ----------------------------------------------------------------------------
# Reporting queries
# ----------------------------------------------------------------------------
SCHEDULE_SQL = """
SELECT t.name AS technician, fs.slot_start, fs.slot_end, c.name AS customer,
       c.phone, fs.appliance, fs.status, fs.source, fs.reason
FROM final_schedule fs
JOIN technicians t ON t.technician_id = fs.technician_id
JOIN customers c ON c.customer_id = fs.customer_id
WHERE fs.visit_date = %s
ORDER BY t.name, fs.slot_start
"""


def schedule_by_technician(visit_date: str) -> list[dict[str, Any]]:
    with connect() as conn, cursor(conn) as cur:
        cur.execute(SCHEDULE_SQL, (visit_date,))
        rows = []
        for r in cur.fetchall():
            d = dict(r)
            d["slot_start"] = hhmm(d["slot_start"])
            d["slot_end"] = hhmm(d["slot_end"])
            rows.append(d)
        return rows


def call_responses_for(visit_id: int) -> list[dict[str, Any]]:
    with connect() as conn, cursor(conn) as cur:
        cur.execute(
            """SELECT * FROM call_responses WHERE visit_id = %s ORDER BY response_id""",
            (visit_id,),
        )
        rows = []
        for r in cur.fetchall():
            d = dict(r)
            d["created_at"] = d["created_at"].isoformat()
            rows.append(d)
        return rows


def handoffs_for(visit_id: int) -> list[dict[str, Any]]:
    with connect() as conn, cursor(conn) as cur:
        cur.execute("SELECT * FROM human_handoffs WHERE visit_id = %s ORDER BY handoff_id", (visit_id,))
        rows = []
        for r in cur.fetchall():
            d = dict(r)
            d["created_at"] = d["created_at"].isoformat()
            rows.append(d)
        return rows


def customer(customer_id: int) -> dict[str, Any]:
    with connect() as conn, cursor(conn) as cur:
        cur.execute("SELECT * FROM customers WHERE customer_id = %s", (customer_id,))
        return dict(cur.fetchone())
