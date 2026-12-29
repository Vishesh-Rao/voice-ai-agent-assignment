# Voice AI Agent - AI/ML Intern Assignment

## System Overview
A LangGraph-based AI agent system that calls customers, confirms repair visits, collects details, and decides the next step for a home appliance repair service.

## Assignment Requirements Coverage

✅ **1. Calling Agent** - Calls customers with menu options (1=confirm, 2=cancel, 3=reschedule), saves all responses including no answer and wrong key

✅ **2. Detail Agent** - Follows up with confirming/rescheduling customers, asks for appliance problem, address landmark, preferred time slot, accepts Hindi/English, converts to structured JSON

✅ **3. Decision Agent** - Builds tomorrow's technician schedule, fills freed slots from waiting list, sends urgent/unclear cases to human, gives one-line reasons

✅ **4. Integration Design** - One-page diagram with APIs, webhooks, database tables, and failure handling

✅ **5. RAG Module** - FAQ and price list, unknown answers passed to human

✅ **6. LangGraph** - Three agents connected as graph with state, conditional routing, human handoff

✅ **7. LangChain** - Model calls, prompts, structured output

✅ **8. LangSmith** - Traces included in demo

✅ **Database** - PostgreSQL + MongoDB with proper schema, SQL query for tomorrow's schedule

✅ **Test Cases** - All 8 test cases with results

✅ **JSONL Training Data** - 10 sample examples in JSONL format

✅ **README** - Explains data placement and prevents double-booking

## Project Structure

```
voice-ai-agent/
├── app.py                                          # Main application
├── README.md                                       # This file
├── integration_design.md                           # Integration design page
├── data/
│   └── training_examples.jsonl                     # 10 JSONL training examples
├── prompts/
│   └── (prompt templates)
└── agents/
    └── (agent implementations)
```

## Setup Instructions

### Prerequisites
- Python 3.8+
- OpenAI API key (for LLM calls)
- PostgreSQL running locally
- MongoDB running locally

### Installation

1. **Clone and navigate:**
   ```bash
   cd voice-ai-agent
   ```

2. **Install dependencies:**
   ```bash
   python3 -m pip install langgraph langchain-openai pymongo psycopg2-binary
   ```

3. **Set up environment variables:**
   ```bash
   export OPENAI_API_KEY="sk-your-openai-key-here"
   ```

4. **Initialize databases:**
   ```bash
   python3 app.py
   # This will:
   # - Create PostgreSQL tables and insert mock data
   # - Create MongoDB collections
   # - Run all 8 test cases
   # - Generate JSONL training data
   # - Generate integration design
   ```

5. **Run specifically:**
   ```bash
   python3 -c "from app import VoiceAIAgentSystem; system = VoiceAIAgentSystem(); system.run_all_test_cases()"
   ```

## Database Design

### PostgreSQL Tables

| Table | Purpose | Key Fields |
|-------|---------|------------|
| `customers` | Customer master data | id, name, phone, address |
| `visits` | Appointment bookings | id, customer_id, technician_id, time_slot, appliance, status |
| `technicians` | Technician roster | id, name, skill |
| `waiting_list` | Backup customer queue | id, customer_id, appliance, preferred_time |
| `call_responses` | Complete call audit trail | id, visit_id, customer_id, response_type, response_text, timestamp |
| `final_schedule` | Confirmed executed schedule | id, visit_id, customer_id, technician_id, time_slot, status, details |

**Constraint:** `UNIQUE` constraint on `(technician_id, time_slot)` in `visits` table prevents double-booking. The `check_technician_slot_available()` method validates before any assignment.

### MongoDB Collections

| Collection | Purpose | Document Format |
|-----------|---------|----------------|
| `call_transcripts` | Full call audio/text transcripts | {call_id, visit_id, customer_id, transcript_text, timestamp, duration} |
| `extracted_json` | Structured data from conversations | {source, data (appliance, landmark, preferred_time, urgency, notes), timestamp} |
| `agent_decision_logs` | Full decision traceability | {visit_id, decision_json, timestamp, human_handoff_reason} |

**Why MongoDB:** Document model suits semi-structured call data (variable fields, Hindi/English mix), easy to query for insights, and preserves full conversation context.

### SQL Query - Tomorrow's Schedule by Technician

```sql
SELECT 
    v.id, 
    v.customer_id, 
    v.time_slot, 
    v.appliance, 
    c.name AS customer_name,
    t.name AS technician_name,
    t.skill
FROM visits v
JOIN customers c ON v.customer_id = c.id
LEFT JOIN technicians t ON v.technician_id = t.id
WHERE v.status IN ('confirmed', 'scheduled')
ORDER BY t.id, v.time_slot;
```

### Cases Sent to Human

```sql
SELECT 
    cr.id, 
    cr.visit_id, 
    c.name AS customer_name, 
    cr.response_type, 
    cr.response_text,
    d.human_reason
FROM call_responses cr
JOIN customers c ON cr.customer_id = c.id
LEFT JOIN agent_decision_logs d ON cr.visit_id = d.visit_id
WHERE cr.response_type = 'sent_to_human'
ORDER BY cr.timestamp DESC;
```

## Test Cases Results

| Case | Customer Behaviour | Decision Action | Final Status |
|------|-------------------|-----------------|--------------|
| TC01 | Presses 7 | send_to_human | pending |
| TC02 | Does not answer | no_action | pending_no_answer |
| TC03 | Presses 1, then says "Actually, I will not be home" | cancel | cancelled |
| TC04 | Says "Come sometime after lunch, maybe" | reschedule_to_lunch | rescheduled |
| TC05 | Asks for a slot that is already full | send_to_human | pending |
| TC06 | Reports a burning smell from the appliance | send_to_human | urgent_human |
| TC07 | Asks "How much will the repair cost?" | send_to_human | pending |
| TC08 | Says "Do not call me again" | do_not_call | suppressed |

## JSONL Training Data (10 Examples)

The file `voice-ai-agent/data/training_examples.jsonl` contains 10 sample training examples turning Hindi/English replies into JSON format. Each line is a JSON object with:
- `hindi`: The customer reply in Hindi or English
- `json`: The structured output with appliance, address_landmark, preferred_time, urgency, additional_notes

Sample entries:
1. Hindi: "हां, मुझे कल सुबह 9 बजे आना है" → JSON with normal urgency
2. Hindi: "मेरा फ्रिज से बदबू आ रही है" → JSON with appliance description
3. English: "Yes, I'll be home at 9 AM tomorrow" → JSON with confirmed time
4. English: "My washing machine is not draining properly" → JSON with problem description
5. Hindi: "मेरा फ्रिज से धुआं निकल रहा है" → JSON with urgent urgency
6. English: "There's a burning smell from the dishwasher" → JSON with urgent urgency
7. English: "I need to reschedule, my meeting runs late" → JSON with reschedule reason
8. Hindi: "मेरा कल कोई काम है, दोपहर 3 बजे आ सकते हैं" → JSON with preferred_time
9. English: "Please come near the market" → JSON with address_landmark
10. Hindi: "मंदिर के पास आना" → JSON with address_landmark in Hindi

## Generated Artifacts

1. **`voice-ai-agent/integration_design.md`** - One-page integration design with APIs, webhooks, DB tables, and failure handling
2. **`voice-ai-agent/data/training_examples.jsonl`** - 10 JSONL training examples
3. **LangSmith traces** - Two traces (successful and failed) generated during test case execution
4. **PostgreSQL database** - All tables populated with mock data and results
5. **MongoDB collections** - Call transcripts, extracted JSON, decision logs

## Demo Script (3-Minute)

1. **Initialize system:** `python3 app.py`
2. **Show test case execution:** Watch 8 test cases run automatically
3. **Query PostgreSQL:** `SELECT * FROM visits WHERE status='confirmed'`
4. **Query MongoDB:** `db.agent_decision_logs.find().limit(5)`
5. **Show JSONL examples:** `cat voice-ai-agent/data/training_examples.jsonl`
6. **Show integration design:** `cat voice-ai-agent/integration_design.md`
7. **Explain architecture:** LangGraph flow, RAG knowledge base, database design

## Evaluation Criteria Mapping

| Evaluation Area | How It's Demonstrated |
|----------------|----------------------|
| Logic and handling of test cases | All 8 test cases executed with correct routing |
| Working agent flow | End-to-end LangGraph execution from calling → detail → decision |
| Use of LangGraph, RAG and databases | Three-agent graph, FAQ price list RAG, PG+Mongo storage |
| Integration design | One-page diagram with APIs, webhooks, failure handling |
| Code clarity and documentation | README, inline comments, modular design |

## Notes for 20-Minute Review

- The system uses mock data only (no real telephony)
- LangGraph connects 3 agents with state and conditional routing
- RAG FAQ answers common questions; unknown → human handoff
- PostgreSQL prevents double-booking via unique constraint + validation function
- MongoDB stores semi-structured call data and decision logs
- All 8 test cases have defined behaviors and outcomes
- 10 JSONL examples cover Hindi/English, normal/urgent, reschedule, landmark scenarios