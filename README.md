# Voice AI Agent - Home Appliance Repair Visit Confirmation

An AI phone agent for a home appliance repair service (QuickFix Home Appliances). It calls tomorrow's customers to confirm repair visits, understands Hindi / English / Hinglish replies, cancels or reschedules visits, offers other slots, manages a waiting list, answers FAQ questions from a small knowledge base, and hands safe cases to a human team.

The demo is a **text simulation** of the phone call, as the assignment allows: a scripted customer types keypad digits or free text, and the real LangGraph app decides, replies, calls the LLM and writes PostgreSQL and MongoDB.

## What is in the box

| Assignment item | Where |
|-----------------|-------|
| Calling agent | `agents/calling_agent.py` |
| Detail agent (Hindi / English -> JSON) | `agents/detail_agent.py`, `agents/llm.py`, `prompts/turn_understanding.txt` |
| Decision agent (schedule, waiting list, human handoff) | `agents/decision_agent.py`, `agents/human_handoff.py` |
| LangGraph graph | `agents/graph.py` (5 nodes, conditional routing, one thread per call) |
| LangChain model, prompts, structured output | `agents/llm.py` (`ChatOpenAI`, `ChatPromptTemplate`, `PydanticOutputParser`, Pydantic schema `TurnUnderstanding`) |
| RAG over self-written FAQ + price list | `knowledge_base/faq.md`, `knowledge_base/price_list.md`, `agents/rag_agent.py`, `prompts/rag_answer.txt` |
| LangSmith traces | **Done:** two shared traces from the recorded run (Case 5: LLM time extraction + slot decision; Case 7: RAG price answer + price handoff). Share links, hosted links and run ids: `results/langsmith_traces.md`; exported run trees: `results/langsmith_trace_case5.json`, `results/langsmith_trace_case7.json` |
| PostgreSQL schema and SQL | `db/schema.sql`, `db/postgres.py`, `db/queries.sql` |
| MongoDB collections and queries | `db/mongo.py`, `db/mongo_queries.js`, `results/mongo_queries.json` |
| 8 test cases + results | `data/scenarios.py`, `results/test_results.md`, `results/test_results.json` |
| 10 training examples (JSONL) | `data/training_examples.jsonl` |
| Flow diagram | `docs/flow_diagram.md`, `docs/flow_diagram.png` |
| One-page integration design | `docs/integration_design.md`, `docs/integration_design.png`, `integration_design.md` |
| Demo video (2 min 53 s, 1080p, voiceover) | `docs/demo_video.mp4`. Slides: `docs/demo_slides/`; narration text: `docs/demo_narration.txt`; timeline: `docs/demo_timeline.json`; live screen-recording script: `docs/DEMO_SCRIPT.md` |

## Quick start

```bash
cd voice-ai-agent
pip install -r requirements.txt
cp .env.example .env          # then fill in the values (see below)
python app.py all             # seed DB, run all 10 calls, build schedule, write results/
```

`python app.py all` prints a PASS / FAIL line per call and writes everything to `results/`.

### Environment variables (.env)

| Name | Meaning |
|------|---------|
| `PG_DSN` | PostgreSQL address, for example `postgresql://postgres@127.0.0.1:55432/repair_service` |
| `MONGO_URI`, `MONGO_DB` | MongoDB address and database, for example `mongodb://127.0.0.1:27055/` and `repair_service` |
| `NVIDIA_API_KEY` | LLM key (any OpenAI-compatible endpoint can be used with `LLM_BASE_URL` / `LLM_MODEL`) |
| `LLM_BASE_URL`, `LLM_MODEL` | Default: NVIDIA NIM `https://integrate.api.nvidia.com/v1`, `nvidia/nemotron-3.5-lightning-30b-a3b` |
| `USE_LLM` | `1` uses the model; `0` runs fully offline with the built-in rule fallback |
| `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` | Optional tracing; see `results/langsmith_traces.md` |

`.env` is gitignored. Keys are only read from the environment and are never printed or stored in code.

### Services used for the recorded run

The databases were installed locally (no Docker on the machine) and started on non-default ports:

- PostgreSQL 17.2 on `127.0.0.1:55432` (user `postgres`, trust auth, database `repair_service`, data folder `V:/Project/.local/pgdata`)
- MongoDB 8.0.4 on `127.0.0.1:27055` (data folder `V:/Project/.local/mongodata`)

Any normal PostgreSQL and MongoDB work; only the addresses in `.env` change. `python app.py all` creates the database/tables and seeds the mock data itself.

## Commands

| Command | What it does |
|---------|--------------|
| `python app.py all` | Recreate tables, seed mock data, run the 8 test cases + 2 normal calls through the real graph, publish tomorrow's schedule, fill from the waiting list, test the double-booking guard, write `results/` |
| `python app.py demo` | Clean readable report for the demo video: runs all 10 calls and prints each one with transcript, checks and PASS/FAIL, then the test case summary, waiting list, schedule, MongoDB handoffs, double-booking guard and final result. Flags: `--pause` (wait for Enter between sections), `--pause-each` (also after each call), `--replay` (show saved `results/` instantly, no new calls), `--plain` (no colours) |
| `python app.py interactive --visit 5` | Type as the customer on one visit (keypad digits or free text). Commands inside: `/status`, `/schedule`, `/build`, `/quit` |
| `python app.py status` | Show every visit status, its handoff count and the waiting list |
| `python app.py queries` | Show the schedule by technician and the MongoDB human-handoff query |
| `python app.py reset` | Recreate tables, seed mock data, clear MongoDB collections |
| `python scripts/make_diagrams.py` | Redraw `docs/flow_diagram.png` and `docs/integration_design.png` |
| `python scripts/make_video_slides.py` | Render the 13 demo video slides in `docs/demo_slides/` from the real run data |
| `python scripts/make_narration.py` | Make the narration audio (`docs/demo_narration.mp3`) and the scene timeline (`docs/demo_timeline.json`) with edge-tts |
| `python scripts/export_langsmith_traces.py` | Export the two LangSmith traces (Case 5 and Case 7) to `results/` as JSON, create public share links and write `results/langsmith_traces.md` |
| `psql ... -f db/queries.sql` | All demo SQL queries (schema, schedule, handoffs, waiting list, guard) |
| `mongosh ... db/mongo_queries.js` | All demo MongoDB queries (transcript doc, extracted doc, handoff cases) |

## Demo video

**Recorded video: `docs/demo_video.mp4`** - 2 min 53 s, 1920x1080, 30 fps, with voiceover (MP4, H.264 + AAC). It shows 13 slides with the real run results: architecture, four key test cases (wrong key, full slot, price question, Hindi confirmation), the 10/10 summary, waiting list decisions, tomorrow's schedule, the MongoDB handoff list, the PostgreSQL double-booking guard, and the final result. The video is rendered from the saved results, not a live screen capture: the slides are made by `scripts/make_video_slides.py`, timed and narrated in the Freebuff video editor, and the narration (`docs/demo_narration.txt`) is generated with edge-tts and mixed onto the exported video with ffmpeg.

For a live terminal recording, the demo command prints a readable report; the shot list and talk track are in `docs/DEMO_SCRIPT.md`.

```bash
python app.py demo --pause                # live run; wait for Enter between sections
python app.py demo --replay --pause       # saved results; instant; best for a 3-minute video
python app.py demo --replay --plain       # no colours, prints everything at once
```

The report shows, in order: every call (customer turns, Priya's reply, checks, PASS/FAIL), the test case summary, waiting list decisions, tomorrow's schedule by technician, the MongoDB human-handoff cases, the double-booking guard, and the final result. A live run takes about one minute because each call uses real LLM calls; `--replay` reads the files in `results/` and is instant. Use a terminal about 120 columns wide with a large font for the recording.

## Architecture (short)

```
Customer reply (keypad / free text / no answer)
        |
  calling_agent ──► detail_agent ──► rag_agent
        |                |               |
        └──────────► decision_agent ──► human_handoff
                         |
             PostgreSQL + MongoDB + final schedule
```

- **`calling_agent`**: greeting ("Namaste, this is Priya from QuickFix Home Appliances... Press 1 to confirm, 2 to cancel, 3 to reschedule"), keypad handling, wrong keys, missed calls, and free text at the menu.
- **`detail_agent`**: sends the customer text to the LLM with a Pydantic schema and gets typed JSON back (`intent`, `safety_risk`, `language`, `details`). Asks for the problem, then a landmark, then a preferred time when needed. Handles safety escalation, do-not-call, change of mind (cancel after pressing 1) and questions.
- **`rag_agent`**: retrieves passages from the FAQ and price list with a BM25-style LangChain `BaseRetriever`, then answers with the LLM grounded only in those passages. If the top score is below `RAG_THRESHOLD=0.45` or the model says it does not know, the case goes to a human. Price questions always go to a human (see below).
- **`decision_agent`**: checks technician skill and free slot, moves a visit when a slot is free, offers alternatives for a full slot, adds a waiting-list entry when alternatives are declined, writes the visit status, and builds `final_schedule` after all calls.
- **`human_handoff`**: one place that writes `human_handoffs`, updates the visit status, sets `customers.do_not_call`, logs a MongoDB decision with `human_handoff: true` and speaks the closing reply.

`agents/graph.py` connects the nodes with conditional entry and conditional edges on `next_step`. One call = one `call_id` = one LangGraph thread (state kept in `MemorySaver`). Each customer turn is one `graph.invoke(...)`; the runner stores the agent reply on the `call_responses` row of that turn.

More detail and the diagram: `docs/flow_diagram.md`.

## LLM and structured output

- LangChain `ChatOpenAI` talks to an OpenAI-compatible endpoint (NVIDIA NIM in the recorded run).
- `with_structured_output` hangs on these reasoning models, so the project uses **JSON mode + `PydanticOutputParser`** with the schema instructions in the prompt. Hidden reasoning is switched off (`enable_thinking: False`) so each turn takes about 1-3 seconds.
- Schemas in `agents/llm.py`: `TurnUnderstanding` (intent, safety_risk, urgency, language) and `ExtractedDetails` (appliance_and_problem, address_landmark, preferred_time_text, preferred_slot, preferred_time_unclear).
- Gap-filling rules in `agents/llm.py` protect the output: for example a bare number such as "Sector 12" is never read as a time, and a model may not invent a slot when the text has no time.
- If the key is missing or a model call fails, a rule-based fallback in `agents/llm.py` keeps the demo running (`USE_LLM=0` forces it).

## RAG and the price question

The knowledge base is written by hand: `knowledge_base/faq.md` (service hours, visit fee, warranty, payment, safety, service area, languages) and `knowledge_base/price_list.md` (inspection fee, typical ranges per appliance, spare parts, discounts, final repair cost).

The "Final repair cost" section carries `handoff: true`. For a price question the agent may share the inspection fee and the typical range from the price list, then says it cannot confirm the final cost and passes the case to a human team member for a written quote. In test case 7 the visit stays **confirmed** and a handoff with category `price_question` is created.

## Why PostgreSQL and why MongoDB

| Data | Store | Why |
|------|-------|-----|
| customers, technicians | PostgreSQL | Small, strict records with unique phone and key lookups |
| visits | PostgreSQL | Needs foreign keys, status rules and a **unique index** that prevents one technician from having two active visits in the same slot |
| waiting_list | PostgreSQL | Needs ordering by priority and the same availability check as visits |
| call_responses | PostgreSQL | One row per customer turn; fixed columns; joined to visits for audit and reports |
| human_handoffs | PostgreSQL | Fixed category list; joined to customers and visits for the ops queue |
| final_schedule | PostgreSQL | Published one-row-per-technician-slot schedule with a UNIQUE constraint; read with joins |
| call_transcripts | MongoDB | One document per call; a conversation is nested and variable in length; read as a whole |
| extracted_details | MongoDB | Typed JSON per call whose fields can grow (new questions, new languages) without a migration |
| agent_decision_logs | MongoDB | Many small log documents per call with different shapes; fast query by `human_handoff` |

In one line: **PostgreSQL holds the schedule and everything that must stay consistent; MongoDB holds the conversation documents and the decision log.**

### PostgreSQL schema

Full DDL in `db/schema.sql`. Tables: `technicians`, `customers`, `visits`, `waiting_list`, `call_responses`, `human_handoffs`, `final_schedule`.

The double-booking rule is enforced by the database, not only by code:

```sql
CREATE UNIQUE INDEX visits_one_active_visit_per_tech_slot
    ON visits (technician_id, visit_date, slot_start)
    WHERE status <> 'cancelled';
```

A cancelled visit keeps its row (so the slot is free again), and `final_schedule` repeats the rule with `UNIQUE (technician_id, visit_date, slot_start)`.

### Required SQL query: tomorrow's schedule by technician

```sql
SELECT t.name AS technician, fs.slot_start, fs.slot_end, c.name AS customer,
       c.phone, fs.appliance, fs.status, fs.source, fs.reason
FROM final_schedule fs
JOIN technicians t ON t.technician_id = fs.technician_id
JOIN customers c ON c.customer_id = fs.customer_id
WHERE fs.visit_date = CURRENT_DATE + 1
ORDER BY t.name, fs.slot_start;
```

Output of the recorded run is in `results/schedule_by_technician.txt`. It lists all 12 technician-slots of tomorrow: 9 from the booked visits and 3 filled from the waiting list, each with a one-line reason.

### Double-booking guard demo

`results/double_booking_guard.txt` shows a raw `INSERT` for technician 1 (Ravi Kumar) at 11:00-13:00 tomorrow, where visit 4 is already active. PostgreSQL raises `UniqueViolation: duplicate key value violates unique constraint "visits_one_active_visit_per_tech_slot"`, and the transaction is rolled back. The same check on `final_schedule` is blocked by its UNIQUE constraint.

### MongoDB: one saved document and the human-handoff query

`results/mongo_queries.json` contains:

- `one_saved_transcript_document`: a full `call_transcripts` document (visit 7, with every agent and customer line);
- `one_saved_extracted_json_document`: the `extracted_details` document (typed JSON) for the same call;
- the query `db.agent_decision_logs.find({human_handoff: true})` and its results: 6 handoff cases in the recorded run (wrong key, unclear details, full slot, urgent safety, price question, do not call).

`db/mongo_queries.js` has all queries ready for `mongosh`.

## Test cases and results

Run: `python app.py all`. All 8 assignment cases pass, plus 2 extra normal confirmations so that all 10 visits of tomorrow are handled (10/10 PASS). Full table: `results/test_results.md`.

| # | Scenario | Visit | Result | What the system did |
|---|----------|-------|--------|---------------------|
| 1 | Presses 7 | 1 | PASS | Called it a wrong key twice (`wrong_key`, `wrong_key`), then `human_handoff` -> visit `pending_human`, handoff `wrong_key` |
| 2 | No answer | 2 | PASS | `no_answer` after 3 rings, retry planned at 18:00, visit `no_answer`, no handoff |
| 3 | Presses 1, then "Actually, I will not be home" | 3 | PASS | `confirm_selected` then `cancel`; visit `cancelled` with a change-of-mind reason; the 09:00 slot became free |
| 4 | "Come sometime after lunch, maybe" | 4 | PASS | Kept preferred time text `after lunch, maybe` as unclear; collected problem and landmark; visit `pending_human`, handoff `unclear_details` |
| 5 | Asks for a slot that is already full (11 AM) | 5 | PASS | Offered 9-11 AM, 2-4 PM, 4-6 PM; customer declined ("only 11 AM"); added to waiting list (entry #5); visit `pending_human`, handoff `full_slot` |
| 6 | Reports a burning smell | 6 | PASS | Safety escalation reply, visit `escalated`, handoff `urgent_safety` (human call back within 15 minutes) |
| 7 | "How much will the repair cost?" | 7 | PASS | RAG answer: 299 rupee inspection fee, final price depends on inspection; visit stays `confirmed`, handoff `price_question` for a written quote |
| 8 | "Do not call me again" | 8 | PASS | `customers.do_not_call = TRUE`, visit `dnc_hold`, handoff `do_not_call`, reply says no more calls and SMS from the team |
| extra | Normal confirmation in English | 9 | PASS | Problem + landmark collected, visit `confirmed`, no handoff |
| extra | Normal confirmation in Hindi (Devanagari) | 10 | PASS | Whole call in Hindi; visit `confirmed`, no handoff |

`call_responses` keeps every turn with the menu key, customer text, detected intent, outcome and the agent reply.

## Waiting list and final schedule

After the calls, `decision_agent.build_tomorrow_schedule(visit_date)` publishes the schedule:

1. Every active visit of tomorrow becomes one `final_schedule` row with a mapped status: `confirmed`, `rescheduled`, `no_answer_retry`, `urgent_human`, `pending_human`, `do_not_call_hold`.
2. Waiting-list customers are checked in priority order. Each tries the preferred slot; flexible customers may also take any other slot. A slot is used only if a technician with the right skill is free. A booking creates a new visit (`source = waiting_list`), marks the waiting entry `booked` and adds a `filled_from_waiting_list` row; otherwise the entry stays `waiting` and the reason is logged.

Recorded run (`results/waiting_list_decisions.json`):

- Deepak Joshi (water heater, 09:00) -> Imran Qureshi, because visit 3 was cancelled.
- Ramesh Pillai (washing machine, flexible) -> Anita Sharma at 14:00.
- Aarti Singh (microwave, flexible) -> Imran Qureshi at 16:00.
- Neha Kapoor (washing machine, 11:00 only) -> stays waiting: all three technicians are busy at 11:00.
- Farida Khan (customer 5, microwave, 11:00 only) -> stays waiting for the same reason.

End state: 12 `final_schedule` rows = 9 bookings + 3 waiting-list fills (full grid of 3 technicians x 4 slots).

## Training examples

`data/training_examples.jsonl` has 10 JSONL examples for fine-tuning the Detail Agent. Each line has `instruction`, `input` (visit context, agent question, customer text) and `output` (the `TurnUnderstanding` JSON: intent, safety_risk, urgency, language and the `details` object). They cover English, Hindi (Devanagari), a full stop/landmark reply, a clear slot, a vague time, a safety risk, a price question, a do-not-call request and a change of mind.

## Integration design

`docs/integration_design.png` is the one-page design; `docs/integration_design.md` (and `integration_design.md` at the root) give the same content in text: telephony/IVR layer, the agent API, models and knowledge, PostgreSQL, MongoDB, human team console, monitoring, security, and production notes.

## What was checked and what was not

Checked on this machine with the real services:

- `python app.py all` ran end to end with live PostgreSQL 17.2 and MongoDB 8.0.4, live LLM calls and RAG retrieval: 10/10 calls PASS, 12 schedule rows, waiting list filled as above, both double-booking inserts blocked.
- MongoDB contents were read back with the real queries in `results/mongo_queries.json`.
- The diagrams were generated and viewed.
- LangSmith tracing ran with the real account key: `python app.py all` recorded all 10 calls as 33 graph-turn traces in project `voice-ai-agent`, still 10/10 PASS. Two traces are exported and shared: Case 5 (LLM time extraction + decision agent offering other slots) and Case 7 (RAG price answer + price handoff). Links and run ids are in `results/langsmith_traces.md`.

Not done or not verified:

- **Demo video:** recorded as `docs/demo_video.mp4` (2:53, 1080p, voiceover), built from slides of the saved real results, not a live screen capture. The narration is synthetic speech (edge-tts voice `en-US-AriaNeural`). `docs/DEMO_SCRIPT.md` is still the script for a live screen recording.
- **Real phone line:** not connected (text simulation only, as allowed). Telephony providers are named in the integration design only.
- **`db/mongo_queries.js` with `mongosh`:** the file was written but `mongosh` is not installed on this machine; the same queries were run from Python (`db/mongo.py`) and saved in `results/mongo_queries.json`.

## Review guide (20 minutes)

1. **Problem and scope (1 min):** read the top of this README.
2. **Flow diagram (3 min):** `docs/flow_diagram.png` and `agents/graph.py`; show the node list and the conditional entry/edges.
3. **Live run (4 min):** `python app.py demo --replay` to show all calls and results in a readable report, then `python app.py interactive --visit 9` and type a confirmation.
4. **Agents and LLM (4 min):** `agents/calling_agent.py`, `agents/detail_agent.py`, `agents/llm.py` (schema, JSON mode, parser, fallback), `agents/rag_agent.py` (retriever, handoff flag).
5. **Decision and data (5 min):** `agents/decision_agent.py`, `db/schema.sql`, `results/schedule_by_technician.txt`, `results/waiting_list_decisions.json`, `results/double_booking_guard.txt`, `results/mongo_queries.json`.
6. **Tests and limits (3 min):** `results/test_results.md`, `docs/integration_design.md`, and the honest "not done" list above.
