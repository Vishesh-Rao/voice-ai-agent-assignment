# 3-minute demo video script

Status: **a recorded video is in `docs/demo_video.mp4`** (2 min 53 s, 1920x1080, with voiceover). It is built from slides of the saved real results, not a live screen capture; see the README "Demo video" section. This script is for a live screen recording if you want one, for example with Windows Game Bar (`Win + G`) or OBS Studio.

The new terminal command `python app.py demo` does the showing for you. It runs or replays all 10 calls and prints each call in a readable block: customer turns, Priya's replies, the checks and PASS / FAIL. Then it prints the test case summary, waiting list decisions, tomorrow's schedule, the MongoDB handoff list and the double-booking guard.

## Before recording (5 minutes)

1. Start PostgreSQL and MongoDB (see README "Services").
2. Make the terminal window wide (about 120 columns) and set the font size big (16-18 pt).
3. Run `python app.py demo` once. Check that it ends with `10/10` passed and refresh `results/`.
4. Run `python app.py demo --replay --plain` once and scroll to the bottom to see the whole flow. `--replay` shows the saved results instantly, so you can record without waiting for the live calls.
5. Open these in tabs to show if you want: `README.md`, `docs/flow_diagram.png`, `docs/integration_design.png`.

## Commands for the recording

| What you want | Command |
|---------------|---------|
| Live run, readable report, stop for Enter between sections | `python app.py demo --pause` |
| Saved results only, stop for Enter between sections (fast, best for a 3-minute video) | `python app.py demo --replay --pause` |
| Also stop after each call | add `--pause-each` |
| No colours | add `--plain` |

## The script

### 0:00 - 0:25 | What the system does

Say: "This is a voice AI agent for QuickFix Home Appliances. It calls tomorrow's customers to confirm repair visits, understands Hindi and English replies, reschedules visits with a waiting list, and sends unclear or urgent cases to a human team. The demo is a text simulation of the phone call."

Show: the terminal, then `README.md` top section and `docs/flow_diagram.png` if you like.

### 0:25 - 0:50 | Architecture

Say: "The graph is LangGraph with five nodes: calling agent, detail agent, RAG agent, decision agent and human handoff. The model is called with LangChain using JSON mode and a Pydantic schema. PostgreSQL keeps the schedule, visits and waiting list. MongoDB keeps transcripts, extracted JSON and decision logs."

Show: `docs/flow_diagram.png`, then the top of `agents/graph.py`.

### 0:50 - 1:45 | All test cases in one command

Run: `python app.py demo --replay --pause` (or `python app.py demo --pause` for the live run; say that a live run takes about one minute).

Say: "This command shows all eight assignment test cases plus two normal calls. Each block shows the customer turns, Priya's reply, the checks and the result."

Press Enter after each section. Point at two or three blocks:

- **Case 1 (presses 7):** "Wrong key twice, then the visit goes to a human."
- **Case 5 (full slot):** "She offers other slots, the customer says only 11 AM works, so he is added to the waiting list."
- **Case 7 (price question):** "She gives the 299 rupee inspection fee, says she cannot confirm the final price, and the visit stays confirmed with a human handoff."

Then press Enter for the **TEST CASE SUMMARY** table: "Ten of ten calls passed."

### 1:45 - 2:15 | Schedule and waiting list

Say: "After the calls, the decision agent publishes tomorrow's schedule. Visits are grouped by technician, and free slots are filled from the waiting list by priority. Deepak Joshi gets the 9 to 11 slot with Imran because visit 3 was cancelled. Neha and Farida stay waiting because 11 AM is full."

Press Enter through the **WAITING LIST DECISIONS** and **TOMORROW'S SCHEDULE BY TECHNICIAN** sections. Mention the required query in `db/queries.sql`.

### 2:15 - 2:40 | MongoDB and double booking

Press Enter for the **MONGODB** section.

Say: "MongoDB stores one transcript document and one extracted JSON document per call, plus every decision. This query finds all six cases sent to a human: wrong key, unclear time, full slot, safety, price and do-not-call."

Press Enter for the **DOUBLE-BOOKING GUARD** section.

Say: "PostgreSQL blocks double booking with a unique index. This insert tries to book technician 1 again at 11 AM and the database refuses it."

### 2:40 - 3:00 | Close

Press Enter for the **RESULT** section.

Say: "The training examples are in `data/training_examples.jsonl`; the integration design is `docs/integration_design.md`. The real phone line and LangSmith traces are the next step: the telephony layer calls the same graph, and tracing turns on with an API key. Thank you."

## Optional extra shot (only if you have time before 3:00)

Run `python app.py interactive --visit 9` and type `1`, then a problem, then a landmark, to show a live typed call.
