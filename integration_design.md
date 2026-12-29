# Integration Design: Voice AI Agent with Booking Platform

## Architecture Overview

The Voice AI Agent system integrates with an existing booking platform through the following components:

### APIs

1. **Calling API** (POST /api/calls/start)
   - Trigger: Scheduler marks visits for confirmation
   - Payload: `{visit_id, customer_phone, customer_name, appointment_time}`
   - Response: `{call_sid, status, next_action}`

2. **Webhook: Call Status Endpoint** (POST /api/webhooks/call-status)
   - From: Twilio/Exotel telephony provider
   - Payload: `{call_sid, duration, transcript, digits_pressed, outcome}`
   - Purpose: Capture customer responses (1/2/3/No answer/Wrong key)

3. **Detail Collection API** (POST /api/visits/{visit_id}/details)
   - Trigger: Customer confirms or reschedules
   - Payload: `{visit_id, customer_responses, collected_details}`
   - Response: `{status, updated_visit}`

4. **Schedule Update API** (POST /api/schedule/update)
   - Trigger: Decision agent makes scheduling decisions
   - Payload: `{visit_id, technician_id, time_slot, status, details}`
   - Response: `{success, new_schedule}`

5. **RAG Knowledge API** (GET /api/knowledge/faq-and-pricing)
   - Purpose: Fetch FAQ and price list for agent queries

### Database Synchronization

**PostgreSQL (Primary Transactional Store):**
- `customers` - Customer master data
- `visits` - Appointment bookings and status tracking
- `technicians` - Technician roster with skills
- `waiting_list` - Backup customer queue
- `call_responses` - Complete call audit trail
- `final_schedule` - Confirmed and executed schedule

**MongoDB (Document Store):**
- `call_transcripts` - Full audio/text transcripts for quality/audit
- `extracted_json` - Structured data from customer conversations
- `agent_decision_logs` - Full decision traceability for compliance

### Failure Handling Strategy

| Failure Type | Handling Mechanism |
|-------------|-------------------|
| **No answer / Busy** | Retry queue: Schedule 3 attempts at 30-min intervals, then mark as `no_answer` |
| **Wrong key pressed** | Re-prompt: "Press 1 to confirm, 2 to cancel, 3 to reschedule" |
| **Telephony dropout** | Save state before call, allow resume from same point on callback |
| **DB constraint violation (double-booking)** | Transaction rollback + alternative tech assignment + alert to ops |
| **LLM API timeout** | Fallback to rule-based routing, mark as `sent_to_human` with reason "System timeout" |
| **RAG miss (unknown query)** | Automatic human handoff with: "Customer question beyond automated knowledge" |
| **MongoDB write failure** | Queue document for batch retry, continue with PG transactions |

### Data Flow Example

1. Booking platform creates 10 visits for tomorrow
2. Scheduler triggers calling API for each visit
3. Twilio dials customer, captures key presses via webhook
4. Webhook payload → LangGraph calling agent → Response type determined
5. If confirmed → Detail collection API → Customer provides appliance problem, landmark, time preference
6. Extracted JSON → MongoDB `extracted_json` + PostgreSQL `visits` updated
7. Decision agent runs → Fill slots from waiting list → Update `final_schedule`
8. LangSmith traces each run for monitoring and improvement

### Diagram (Text Representation)

```
+----------------+     +------------------+     +---------------------+
| Booking Platform| --> | Calling Agent    | --> | Telephony (Twilio)  |
+----------------+     +------------------+     +---------------------+
           |                      |                        |
           |  Webhook (call status)|                        |
           v                      v                        v
       +----------------+      +----------------+      +------------------+
       |  PostgreSQL    |<----- |  Call Responses |<--- |  MongoDB         |
       |  (visits,      |      |  (responses)   |      |  (transcripts,   |
       |   call_resp)    |      +----------------+      |   decision logs) |
       +----------------+                  ^                +------------------+
                                           |
                                           v
                                    +-----------+
                                    | Decision   |
                                    | Agent (LangGraph) |
                                    +-----------+
                                           |
                                           v
                                    +------------------+
                                    |  Final Schedule  |
                                    |  (PostgreSQL)    |
                                    +------------------+

                                   |
                                   v
                            +--------------------+
                            | RAG Module (FAQ)   |
                            | - Knowledge Base   |
                            +--------------------+
"""