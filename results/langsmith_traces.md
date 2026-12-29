# LangSmith traces

Status: **no LangSmith traces were created in this run.** No LangSmith API key was available on the machine used to build the demo, so tracing stayed off (`LANGSMITH_TRACING=false` in `.env`). The project is wired for LangSmith; the two shared traces can be produced in about one minute once you add your key.

## What is already wired

- `langsmith` is in `requirements.txt` and installed.
- `config.py` reads `LANGSMITH_TRACING`, `LANGSMITH_API_KEY` and `LANGSMITH_PROJECT` from `.env`.
- The LangChain model calls (`agents/llm.py`, `agents/rag_agent.py`) and the LangGraph graph (`agents/graph.py`) are traced automatically when tracing is on. No code change is needed.

## Steps to get two traces

1. Create an account at https://smith.langchain.com and create an API key (Settings -> API Keys).
2. Put these lines in `.env` (never commit this file):

   ```
   LANGSMITH_TRACING=true
   LANGSMITH_API_KEY=<your key>
   LANGSMITH_PROJECT=voice-ai-agent
   ```

3. Run the demo again:

   ```
   python app.py all
   ```

4. Open the `voice-ai-agent` project in LangSmith. Each call has one graph run per customer turn, with `thread_id = call_id`.
   Good traces to share:
   - **Trace 1 (understanding + decision):** `call-case5-visit5` - keypad 3, details in one free-text reply, full 11 AM slot, offer declined, waiting list, human handoff.
   - **Trace 2 (Hindi + RAG):** `call-case7-visit7` - price question, RAG retrieval, grounded answer, price handoff; or `call-extra-visit10` - full call in Hindi.

5. Optional: export the two traces to JSON for the submission:

   ```
   python scripts/export_langsmith_traces.py
   ```

   It writes `results/langsmith_trace_case5.json` and `results/langsmith_trace_case7.json` when a key is set.

## Why this step needs you

The key belongs to your LangSmith account, so the traces must be created under your account to be shareable. The run output in `results/` (transcripts, decisions, test results) is from the same code path without tracing.
