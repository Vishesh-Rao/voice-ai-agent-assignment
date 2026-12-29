"""Export two LangSmith traces (case 5 and case 7) to JSON files and make share links.

Run after `python app.py all` with LANGSMITH_TRACING=true and LANGSMITH_API_KEY set:
    python scripts/export_langsmith_traces.py

Outputs:
    results/langsmith_trace_case5.json   (full slot -> offer declined -> waiting list -> handoff)
    results/langsmith_trace_case7.json   (price question -> RAG answer -> price handoff)
    results/langsmith_traces.md          (status, shared links, run ids)

The script also creates a public share link for each chosen trace when it is not shared yet.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402

# call_id -> (output file, nodes that should be in the traced turn, what the trace shows)
TARGETS = {
    "call-case5-visit5": ("langsmith_trace_case5.json", ("detail_agent", "decision_agent"),
                          "Case 5, turn 4: free-text request for the full 11 AM slot; the LLM extracts the time, the decision agent checks the schedule and offers other slots"),
    "call-case7-visit7": ("langsmith_trace_case7.json", ("detail_agent", "rag_agent", "human_handoff"),
                          "Case 7, turn 3: price question; the RAG agent answers from the price list and hands the final price to a human"),
}


def _run_doc(run) -> dict:
    return {
        "id": str(getattr(run, "id", "")),
        "trace_id": str(getattr(run, "trace_id", "")),
        "parent_run_id": str(getattr(run, "parent_run_id", "") or ""),
        "name": getattr(run, "name", None),
        "run_type": getattr(run, "run_type", None),
        "status": getattr(run, "status", None),
        "start_time": str(getattr(run, "start_time", "")),
        "end_time": str(getattr(run, "end_time", "")),
        "inputs": getattr(run, "inputs", None),
        "outputs": getattr(run, "outputs", None),
        "error": getattr(run, "error", None),
        "tags": getattr(run, "tags", None),
        "hosted_url": getattr(run, "url", None),
    }


def _share_url(client, run_id) -> str:
    try:
        if client.run_is_shared(run_id):
            return client.read_run_shared_link(run_id) or ""
        return client.share_run(run_id) or ""
    except Exception as exc:  # sharing can fail on some plans; keep the hosted URL
        print(f"  warning: could not share run {run_id}: {exc}")
        return ""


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

    warnings.filterwarnings("ignore")
    client = Client()
    project = config.LANGSMITH_PROJECT

    # One root run per customer turn; each has name "LangGraph" and metadata.thread_id = call_id.
    roots = list(client.list_runs(project_name=project, filter='eq(name, "LangGraph")', limit=100))
    if not roots:
        print(f"No LangGraph runs found in project {project!r}. Run 'python app.py all' with tracing on first.")
        return 1

    exported = 0
    report_lines = ["### Exported traces", ""]
    for call_id, (filename, required_nodes, what) in TARGETS.items():
        candidates = sorted(
            [r for r in roots if (r.metadata or {}).get("thread_id") == call_id],
            key=lambda r: str(getattr(r, "start_time", "")),
        )
        best = None
        for root in candidates:
            runs = list(client.list_runs(project_name=project, trace_id=root.id, limit=100))
            names = {r.name for r in runs}
            score = (sum(1 for node in required_nodes if node in names), len(runs))
            if best is None or score > best[0]:
                best = (score, root, runs)
        if best is None:
            print(f"{call_id}: no trace found (looked at {len(roots)} root runs)")
            report_lines.append(f"- **{call_id}:** not found")
            continue
        _, root, runs = best
        # If a previous export pointed at another root run, remove that old share link.
        out = config.RESULTS_DIR / filename
        if out.exists():
            try:
                old = json.loads(out.read_text(encoding="utf-8"))
                old_root = old.get("root_run_id")
                if old_root and old_root != str(root.id) and client.run_is_shared(old_root):
                    client.unshare_run(old_root)
            except Exception:
                pass
        runs_sorted = sorted(runs, key=lambda r: str(getattr(r, "start_time", "")))
        shared_url = _share_url(client, root.id)
        node_names = [r.name for r in runs_sorted if r.name in
                      ("calling_agent", "detail_agent", "rag_agent", "decision_agent", "human_handoff")]
        doc = {
            "call_id": call_id,
            "description": what,
            "project": project,
            "exported_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "root_run_id": str(root.id),
            "run_count": len(runs_sorted),
            "nodes_in_turn": node_names,
            "shared_url": shared_url,
            "hosted_url": getattr(root, "url", None),
            "runs": [_run_doc(r) for r in runs_sorted],
        }
        out.write_text(json.dumps(doc, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(f"{call_id}: {len(runs_sorted)} runs, nodes: {node_names}")
        print(f"  root run id: {root.id}")
        print(f"  shared url : {shared_url}")
        report_lines.append(f"- **{call_id}** - {what}")
        report_lines.append(f"  - Share link: {shared_url or '(sharing failed; open the hosted link while signed in)'}")
        report_lines.append(f"  - Hosted link (needs your LangSmith login): {getattr(root, 'url', '')}")
        report_lines.append(f"  - Root run id: `{root.id}` | runs in trace: {len(runs_sorted)} | nodes: {', '.join(node_names)}")
        report_lines.append(f"  - JSON: `results/{filename}`")
        exported += 1

    if exported:
        md = config.RESULTS_DIR / "langsmith_traces.md"
        existing = md.read_text(encoding="utf-8") if md.exists() else ""
        marker = "### Exported traces"
        head = existing.split(marker)[0].rstrip() if marker in existing else ""
        if not head:
            head = (
                "# LangSmith traces\n\n"
                "Status: **two LangSmith traces were created** with the account key in `.env` "
                "(project `voice-ai-agent`) during `python app.py all`.\n"
            )
        md.write_text(head + "\n\n" + marker.split("### ")[-1] + "\n" + "\n".join(report_lines[2:]) + "\n", encoding="utf-8")
    return 0 if exported == len(TARGETS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
