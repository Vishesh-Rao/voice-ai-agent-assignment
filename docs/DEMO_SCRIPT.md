# 3-minute demo video script

Status: **the video is not recorded.** This script tells you exactly what to show and say while you record your screen (for example with the Windows Game Bar: `Win + G`, or OBS Studio).

## Before recording (5 minutes)

1. Start PostgreSQL and MongoDB (see README "Services").
2. Run `python app.py all` once to warm the model connection and check that all cases pass.
3. Open these files in tabs so you can switch fast:
   - `README.md`
   - `results/test_results.md`
   - `results/schedule_by_technician.txt`
   - `results/mongo_queries.json`
   - `results/double_booking_guard.txt`
   - `agents/graph.py`
4. Open a terminal in the project folder with the virtual environment active.

## The script

### 0:00 - 0:25 | What the system does

Say: "This is a voice AI agent for QuickFix Home Appliances. It calls tomorrow's customers to confirm repair visits, understands Hindi and English replies, reschedules visits with a waiting list, and sends unclear or urgent cases to a human team. The demo is a text simulation of the phone call."

Show: `README.md` top section and `docs/flow_diagram.png`.

### 0:25 - 0:50 | Architecture

Say: "The graph is LangGraph with five nodes: calling agent, detail agent, RAG agent, decision agent and human handoff. The model is called with LangChain using JSON mode and a Pydantic schema. PostgreSQL keeps the schedule, visits and waiting list. MongoDB keeps transcripts, extracted JSON and decision logs."

Show: `docs/flow_diagram.png`, then `agents/graph.py`.

### 0:50 - 1:45 | Run all 10 calls

Run: `python app.py all`

Say: "Ten calls run through the real graph. Eight are the assignment test cases; two more confirm the remaining visits, one in English and one in Hindi. Look at the summary: all ten pass."

Show: the console lines with case 1 to 8 and the two extra calls. Then open `results/test_results.md` and point at one or two rows, for example case 5 (full slot, waiting list) and case 7 (price question, visit stays confirmed, human calls with a quote).

### 1:45 - 2:15 | Schedule and SQL

Say: "After the calls, the decision agent publishes tomorrow's schedule. Visits are grouped by technician, and free slots are filled from the waiting list by priority. For example, Deepak Joshi gets the 9 to 11 slot with Imran because visit 3 was cancelled."

Run: `python app.py queries`

Show: `results/schedule_by_technician.txt`, and mention the required query in `db/queries.sql`.

### 2:15 - 2:40 | MongoDB and double booking

Say: "MongoDB stores one transcript document and one extracted JSON document per call, plus every decision. This query finds all cases sent to a human: wrong key, unclear time, full slot, safety, price and do-not-call."

Show: `results/mongo_queries.json` (the `human_handoff_cases` list and one transcript document).

Say: "PostgreSQL blocks double booking with a unique index. This insert tries to book technician 1 again at 11 AM and the database refuses it."

Show: `results/double_booking_guard.txt`.

### 2:40 - 3:00 | Close

Say: "The training examples are in `data/training_examples.jsonl`; the integration design is `docs/integration_design.md`. The real phone line and LangSmith traces are the next step: the telephony layer calls the same graph, and tracing turns on with an API key. Thank you."

## Optional extra shot (if you have time before 3:00)

Run `python app.py interactive --visit 9` and type `1`, then a problem, then a landmark, to show a live typed call.
