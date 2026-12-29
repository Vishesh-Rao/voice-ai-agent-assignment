"""Export two LangSmith traces (case 5 and case 7) to JSON files.

Run after `python app.py all` with LANGSMITH_TRACING=true and LANGSMITH_API_KEY set:
    python scripts/export_langsmith_traces.py

Outputs: results/langsmith_trace_case5.json and results/langsmith_trace_case7.json
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402

TARGETS = {
    "call-case5-visit5": "langsmith_trace_case5.json",
    "call-case7-visit7": "langsmith_trace_case7.json",
}


def main() -> int:
    if not os.getenv("LANGSMITH_API_KEY"):
        print("LANGSMITH_API_KEY is not set. Add it to .env (and LANGSMITH_TRACING=true), run 'python app.py all', then run this script again.")
        return 1
    if not config.LANGSMITH_TRACING:
        print("LANGSMITH_TRACING is false. Set LANGSMITH_TRACING=true in .env and re-run 'python app.py all' first.")
        return 1
    try:
        from langsmith import Client
    except Exception as exc:
        print("langsmith package not available:", exc)
        return 1

    client = Client()
    project = config.LANGSMITH_PROJECT
    runs = list(client.list_runs(project_name=project, limit=500))
    exported = 0
    for call_id, filename in TARGETS.items():
        matched = [r for r in runs if call_id in (getattr(r, "name", "") or "")
                   or call_id in str(getattr(r, "metadata", {}))
                   or call_id in str(getattr(r, "extra", {}))]
        if not matched:
            # Newer langsmith exposes thread/trace filters differently; fall back to trace search by name.
            try:
                matched = list(client.list_runs(project_name=project, filter=f'eq(name, "{call_id}")', limit=50))
            except Exception:
                matched = []
        docs = []
        for r in matched:
            docs.append({
                "id": str(getattr(r, "id", "")),
                "name": getattr(r, "name", None),
                "run_type": getattr(r, "run_type", None),
                "start_time": str(getattr(r, "start_time", "")),
                "end_time": str(getattr(r, "end_time", "")),
                "inputs": getattr(r, "inputs", None),
                "outputs": getattr(r, "outputs", None),
                "error": getattr(r, "error", None),
                "trace_id": str(getattr(r, "trace_id", "")),
                "hosted_url": getattr(r, "url", None),
            })
        out = config.RESULTS_DIR / filename
        out.write_text(json.dumps({"call_id": call_id, "project": project, "runs": docs},
                                  ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(f"{call_id}: {len(docs)} runs -> {out}")
        exported += 1
    return 0 if exported == len(TARGETS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
