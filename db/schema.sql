-- PostgreSQL schema for the repair-visit confirmation service.
-- PostgreSQL holds the data that must stay consistent: who is booked with whom and when.

DROP TABLE IF EXISTS final_schedule CASCADE;
DROP TABLE IF EXISTS human_handoffs CASCADE;
DROP TABLE IF EXISTS call_responses CASCADE;
DROP TABLE IF EXISTS waiting_list CASCADE;
DROP TABLE IF EXISTS visits CASCADE;
DROP TABLE IF EXISTS customers CASCADE;
DROP TABLE IF EXISTS technicians CASCADE;

CREATE TABLE technicians (
    technician_id   INT PRIMARY KEY,
    name            TEXT NOT NULL,
    skills          TEXT[] NOT NULL,          -- cooling, laundry, cooking, heating
    active          BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE customers (
    customer_id         INT PRIMARY KEY,
    name                TEXT NOT NULL,
    phone               TEXT UNIQUE NOT NULL,
    address             TEXT NOT NULL,
    preferred_language  TEXT NOT NULL DEFAULT 'en',
    do_not_call         BOOLEAN NOT NULL DEFAULT FALSE
);

-- One row = one booked visit. A cancelled visit keeps its row for audit,
-- but it no longer blocks the slot (see the partial unique index below).
CREATE TABLE visits (
    visit_id                INT PRIMARY KEY,
    customer_id             INT NOT NULL REFERENCES customers(customer_id),
    technician_id           INT NOT NULL REFERENCES technicians(technician_id),
    visit_date              DATE NOT NULL,
    slot_start              TIME NOT NULL,
    slot_end                TIME NOT NULL,
    appliance               TEXT NOT NULL,
    problem                 TEXT,
    status                  TEXT NOT NULL DEFAULT 'pending_confirmation'
        CHECK (status IN ('pending_confirmation', 'confirmed', 'cancelled',
                          'no_answer', 'rescheduled', 'pending_human',
                          'escalated', 'dnc_hold')),
    original_technician_id  INT,
    original_slot_start     TIME,
    decision_reason         TEXT,             -- one-line reason from the decision agent
    source                  TEXT NOT NULL DEFAULT 'booking',  -- booking | waiting_list
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- The double-booking guard: a technician can hold only ONE active visit per slot.
-- Two concurrent transactions that try to book the same (technician, date, slot)
-- cannot both succeed; the second one gets a unique_violation error.
CREATE UNIQUE INDEX visits_one_active_visit_per_tech_slot
    ON visits (technician_id, visit_date, slot_start)
    WHERE status <> 'cancelled';

CREATE TABLE waiting_list (
    waiting_id       INT PRIMARY KEY,
    customer_id      INT NOT NULL REFERENCES customers(customer_id),
    appliance        TEXT NOT NULL,
    problem          TEXT,
    preferred_start  TIME,
    preferred_end    TIME,
    flexible         BOOLEAN NOT NULL DEFAULT FALSE,   -- TRUE = any slot today is fine
    priority         INT NOT NULL DEFAULT 5,           -- 1 = highest
    status           TEXT NOT NULL DEFAULT 'waiting'
        CHECK (status IN ('waiting', 'booked', 'cancelled')),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Every customer response on every call, including wrong key and no answer.
CREATE TABLE call_responses (
    response_id     BIGSERIAL PRIMARY KEY,
    call_id         TEXT NOT NULL,
    visit_id        INT NOT NULL REFERENCES visits(visit_id),
    customer_id     INT NOT NULL REFERENCES customers(customer_id),
    attempt_no      INT NOT NULL DEFAULT 1,     -- 1 = first call, 2 = retry call
    turn_no         INT,
    channel         TEXT NOT NULL,              -- ivr_keypad | free_text | no_answer
    menu_key        TEXT,                       -- "1", "2", "3", "7", ...
    customer_text   TEXT,
    agent_reply     TEXT,
    detected_intent TEXT,
    outcome         TEXT NOT NULL,              -- confirm_selected | cancel_selected | ...
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE human_handoffs (
    handoff_id   BIGSERIAL PRIMARY KEY,
    visit_id     INT NOT NULL REFERENCES visits(visit_id),
    customer_id  INT NOT NULL REFERENCES customers(customer_id),
    category     TEXT NOT NULL,     -- urgent_safety | wrong_key | unclear_details | full_slot | price_question | do_not_call
    reason       TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- The schedule that the decision agent publishes for tomorrow.
-- The UNIQUE constraint repeats the one-visit-per-technician-slot rule.
CREATE TABLE final_schedule (
    schedule_id    BIGSERIAL PRIMARY KEY,
    visit_date     DATE NOT NULL,
    technician_id  INT NOT NULL REFERENCES technicians(technician_id),
    slot_start     TIME NOT NULL,
    slot_end       TIME NOT NULL,
    visit_id       INT REFERENCES visits(visit_id),
    customer_id    INT NOT NULL REFERENCES customers(customer_id),
    appliance      TEXT NOT NULL,
    status         TEXT NOT NULL,   -- confirmed | rescheduled | filled_from_waiting_list |
                                    -- no_answer_retry | pending_human | urgent_human | do_not_call_hold
    reason         TEXT NOT NULL,   -- one-line reason for this choice
    source         TEXT NOT NULL DEFAULT 'booking',   -- booking | waiting_list
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT final_schedule_one_visit_per_tech_slot
        UNIQUE (technician_id, visit_date, slot_start)
);
