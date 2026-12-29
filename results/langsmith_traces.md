# LangSmith traces

Status: **done.** Two traces were created in LangSmith project `voice-ai-agent` during `python app.py all`, with `LANGSMITH_TRACING=true` and the account API key in `.env`. Both traces have public share links.

| Trace | Call / turn | What it shows | Share link |
|---|---|---|---|
| `langsmith_trace_case5.json` | `call-case5-visit5`, turn 4 | Case 5: customer asks for the full 11 AM slot in free text. `detail_agent` uses the LLM (`ChatOpenAI` + `PydanticOutputParser`) to read the time; `decision_agent` checks the schedule and offers other slots. | https://smith.langchain.com/public/5d6aef5b-4ffb-4c54-8a98-1e9dabe8eb2f/r |
| `langsmith_trace_case7.json` | `call-case7-visit7`, turn 3 | Case 7: customer asks the repair cost. `detail_agent` marks a question; `rag_agent` answers from the FAQ / price list (inspection fee only); `human_handoff` records `price_question`, keeps the visit confirmed and asks a human to call with a quote. | https://smith.langchain.com/public/f37c8e61-672f-4773-949c-9014f2f9472e/r |

## Details

- **Case 5 trace:** root run id `01a2c353-6c4a-718e-b8d2-19c03b9e0fd6`, 11 runs, nodes `detail_agent`, `decision_agent`.
  Hosted link (needs login as the LangSmith account owner): https://smith.langchain.com/o/c31fe4db-239a-4e6e-9691-1a03b1b18f95/projects/p/2b65c3c6-9016-4780-9d40-403eb0564749/r/01a2c353-6c4a-718e-b8d2-19c03b9e0fd6
- **Case 7 trace:** root run id `01a2c353-8a56-74f1-a5cf-b48b3c4d27d2`, 18 runs, nodes `detail_agent`, `rag_agent`, `human_handoff`.
  Hosted link (needs login as the LangSmith account owner): https://smith.langchain.com/o/c31fe4db-239a-4e6e-9691-1a03b1b18f95/projects/p/2b65c3c6-9016-4780-9d40-403eb0564749/r/01a2c353-8a56-74f1-a5cf-b48b3c4d27d2
- Exported run trees are in `results/langsmith_trace_case5.json` and `results/langsmith_trace_case7.json`. Each run has id, name, type, status, start/end time, inputs, outputs and URL.
- The traced `python app.py all` run produced the same results: 10/10 calls PASS, 12 schedule rows, 3 waiting-list fills, 6 human handoffs, both double-booking inserts blocked.
- The full project holds all 10 calls: 33 graph-turn traces (`thread_id` = `call_id`, for example `call-case5-visit5`). LangSmith makes one trace per `graph.invoke()` turn, so a call with 5 customer turns has 5 traces.
- The Case 5 waiting-list and handoff reply is the next turn of the same call (`call-case5-visit5`, nodes `decision_agent`, `human_handoff`), not part of turn 4.

## Repeat the export

```bash
# .env (gitignored):
# LANGSMITH_TRACING=true
# LANGSMITH_API_KEY=<your key>
# LANGSMITH_PROJECT=voice-ai-agent
python app.py all
python scripts/export_langsmith_traces.py
```

The script picks the best turn for each call, creates a public share link when the run is not shared yet, and writes the JSON files and this page. The API key stays in `.env`; it is never printed or committed.
