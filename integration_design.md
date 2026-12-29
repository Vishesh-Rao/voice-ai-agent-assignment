# Integration design (one page)

![Integration design one page](integration_design.png)

The PNG above is the one-page version. This file gives the same design in text.

## 1. Telephony / IVR layer

- Places outbound calls to tomorrow's customers.
- Sends keypad digits (DTMF) as text (`"1"`, `"2"`, `"3"`) and converts customer speech to text (Hindi / English / Hinglish).
- Reads the agent reply texts back with text-to-speech.
- Reports call events to the agent service: `customer_text` or keypad digit, `no_answer` after 3 rings, and hangup.
- Example providers: Exotel, Twilio, Plivo. **They are not connected in this demo.** The demo uses text simulation only, as the assignment allows.

## 2. LangGraph voice agent service (Python)

One LangGraph app with five nodes: `calling_agent`, `detail_agent`, `rag_agent`, `decision_agent`, `human_handoff`.

Proposed API for the telephony layer:

| Endpoint | Purpose |
|----------|---------|
| `POST /calls` with `{visit_id}` | Start a call: returns `call_id` and the greeting text |
| `POST /calls/{call_id}/turn` with `{customer_text}` or `{keypad}` or `{no_answer: true}` | Run one turn: returns the agent reply text and the new state |
| `GET /calls/{call_id}` | Call status, detected intent, handoff category |
| `GET /schedule?date=tomorrow` | Published schedule by technician (`final_schedule`) |

- One call = one visit = one LangGraph `thread_id` (`call_id`).
- A retry call for the same visit uses `attempt_no = 2` and checks the latest visit status before acting.
- If the LLM key is missing or a model call fails, the agent falls back to the rule-based understanding in `agents/llm.py`. The demo keeps working offline with `USE_LLM=0`.

## 3. Models and knowledge

- LangChain `ChatOpenAI` pointed at an OpenAI-compatible endpoint (NVIDIA NIM, model `nvidia/nemotron-3.5-lightning-30b-a3b`).
- Model calls use JSON mode plus `PydanticOutputParser` (`TurnUnderstanding` in `agents/llm.py`).
- Prompts are files in `prompts/`: `turn_understanding.txt` (detail extraction) and `rag_answer.txt` (grounded FAQ answers).
- RAG: `knowledge_base/faq.md` and `knowledge_base/price_list.md`, split into sections and retrieved by a small BM25-style `BaseRetriever`. The "Final repair cost" section is marked `handoff: true`: the agent may share the inspection fee and typical range but never confirms a final price; a human calls back with a written quote.
- Keys live only in `.env` (gitignored). Keys are never printed or committed.

## 4. PostgreSQL (rules / truth)

Tables: `customers`, `technicians`, `visits`, `waiting_list`, `call_responses`, `human_handoffs`, `final_schedule`.

- The partial unique index `visits_one_active_visit_per_tech_slot` on `(technician_id, visit_date, slot_start) WHERE status <> 'cancelled'` blocks double booking at database level.
- `final_schedule` repeats the rule with `UNIQUE (technician_id, visit_date, slot_start)`.
- Used for the schedule, constraints, joins and reporting.

## 5. MongoDB (documents / logs)

Collections: `call_transcripts`, `extracted_details`, `agent_decision_logs`.

- Full transcript per call, typed extracted JSON per call, and one log document per agent decision (with `human_handoff: true` for cases sent to a human).
- Flexible fields and high volume: each call can carry different details; logs grow fast and are read as documents.

## 6. Human team console

- Open handoffs list from `human_handoffs` (PostgreSQL) and `agent_decision_logs` (MongoDB):
  - urgent safety: call back within 15 minutes
  - wrong key / unclear details: call back to finish confirmation
  - full slot: confirm waiting-list status and offer a free time
  - price question: call with a written quote (the visit stays confirmed)
  - do not call: no more calls; contact by SMS only
- Waiting-list view in priority order; callback queue for no-answer visits (retry planned at 18:00).
- After a human resolves a case, the team updates `visits.status` / `human_handoffs.status`; the next schedule build reflects it.

## 7. Monitoring and tracing

- LangSmith traces every graph node and LLM call when `LANGSMITH_API_KEY` and `LANGSMITH_TRACING=true` are set (see `results/langsmith_traces.md`).
- MongoDB decision logs give an audit trail per call.
- `results/` holds the test results, schedule, transcripts, queries and double-booking guard output for each run.

## 8. Security and privacy

- API keys and database addresses only in `.env` (gitignored); `.env.example` shows the names.
- No real customer data: mock names, phone numbers and addresses only.
- In production: mask phone numbers in logs where not needed, keep PII inside the company network, and keep human approval for price promises or refunds.

## Production notes

1. Same code path as the demo: the telephony layer sends text/keypad events and reads back the agent reply. No agent logic lives in the IVR.
2. The schedule is published by `decision_agent.build_tomorrow_schedule()`: active visits first, then the waiting list by priority into free slots with a matching technician skill.
3. Double booking is always blocked by the database, even if two workers try the same slot at the same time.
4. Missing key or model error falls back to rule-based understanding; the call continues.
