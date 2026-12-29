-- Demo SQL queries for the repair-visit confirmation service (PostgreSQL).
-- Run with:
--   psql -h 127.0.0.1 -p 55432 -U postgres -d repair_service -f db/queries.sql

-- 1) Table schema
\d technicians
\d customers
\d visits
\d waiting_list
\d call_responses
\d human_handoffs
\d final_schedule

-- 2) REQUIRED: tomorrow's schedule by technician (from final_schedule)
SELECT t.name AS technician, fs.slot_start, fs.slot_end, c.name AS customer,
       c.phone, fs.appliance, fs.status, fs.source, fs.reason
FROM final_schedule fs
JOIN technicians t ON t.technician_id = fs.technician_id
JOIN customers c ON c.customer_id = fs.customer_id
WHERE fs.visit_date = CURRENT_DATE + 1
ORDER BY t.name, fs.slot_start;

-- 3) Tomorrow's schedule straight from visits (before the schedule is published)
SELECT t.name AS technician, v.slot_start, v.slot_end, c.name AS customer,
       v.appliance, v.status, v.decision_reason
FROM visits v
JOIN technicians t ON t.technician_id = v.technician_id
JOIN customers c ON c.customer_id = v.customer_id
WHERE v.visit_date = CURRENT_DATE + 1
ORDER BY t.name, v.slot_start;

-- 4) Every customer response on every call (audit of the phone calls)
SELECT call_id, visit_id, turn_no, channel, menu_key, customer_text,
       detected_intent, outcome, agent_reply
FROM call_responses
ORDER BY visit_id, turn_no;

-- 5) Cases that need a human team member
SELECT h.handoff_id, h.visit_id, c.name AS customer, h.category, h.reason,
       h.status, h.created_at
FROM human_handoffs h
JOIN customers c ON c.customer_id = h.customer_id
ORDER BY h.handoff_id;

-- 6) Waiting list with the current status and the assigned technician (if booked)
SELECT w.waiting_id, c.name AS customer, w.appliance, w.preferred_start, w.preferred_end,
       w.flexible, w.priority, w.status
FROM waiting_list w
JOIN customers c ON c.customer_id = w.customer_id
ORDER BY w.priority;

-- 7) Customers who asked not to be called again
SELECT customer_id, name, phone, do_not_call FROM customers WHERE do_not_call = TRUE;

-- 8) Free technicians per slot tomorrow (skill = 'cooking' shown as an example)
SELECT s.slot_start, t.name AS free_technician
FROM (VALUES (TIME '09:00'), (TIME '11:00'), (TIME '14:00'), (TIME '16:00')) AS s(slot_start)
JOIN technicians t ON t.active AND 'cooking' = ANY(t.skills)
WHERE NOT EXISTS (
    SELECT 1 FROM visits v
    WHERE v.technician_id = t.technician_id
      AND v.visit_date = CURRENT_DATE + 1
      AND v.slot_start = s.slot_start
      AND v.status <> 'cancelled'
)
ORDER BY s.slot_start, t.name;

-- 9) Double-booking guard demo. The second row (technician 1, tomorrow, 11:00) is
--    blocked by the partial unique index visits_one_active_visit_per_tech_slot:
--    ERROR: duplicate key value violates unique constraint "visits_one_active_visit_per_tech_slot"
-- INSERT INTO visits (visit_id, customer_id, technician_id, visit_date, slot_start, slot_end, appliance, problem)
-- VALUES (999, 11, 1, CURRENT_DATE + 1, '11:00', '13:00', 'Test', 'Double-booking test');
