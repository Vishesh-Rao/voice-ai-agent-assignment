"""RAG agent: answers customer questions from the FAQ and price list.

Retrieval is a small BM25-style lexical retriever wrapped as a LangChain
`BaseRetriever`, so it needs no embedding key and gives repeatable scores.
The answer itself comes from the LLM (LangChain prompt | model | parser),
grounded only in the retrieved passages. When the answer is not in the
knowledge base, or the price list says the phone agent cannot confirm the
final cost, the case goes to a human team member.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache
from typing import Any, Optional

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.retrievers import BaseRetriever
from langchain_text_splitters import RecursiveCharacterTextSplitter

import config
from agents.llm import get_llm
from agents.messages import msg
from agents.state import AgentState, say
from db import mongo

STOPWORDS = {
    "a", "an", "the", "is", "are", "am", "was", "were", "be", "been", "to", "of", "in", "on", "at",
    "for", "and", "or", "do", "does", "did", "you", "your", "i", "my", "me", "we", "our", "it", "its",
    "this", "that", "will", "would", "can", "could", "should", "much", "many", "how", "what", "when",
    "where", "which", "who", "why", "there", "here", "have", "has", "had", "with", "by", "from",
    "about", "if", "so", "please", "any", "some", "get", "need", "want",
    "hai", "hain", "ka", "ki", "ke", "ko", "se", "mein", "me", "\u0915\u0940", "\u0915\u0947", "\u0915\u093e",
    "\u0915\u094b", "\u0938\u0947", "\u092e\u0947\u0902", "\u0939\u0948", "\u0939\u0948\u0902", "\u0914\u0930",
    "\u092a\u0930", "\u0928\u0939\u0940\u0902", "\u0915\u093f",
}
PRICE_WORDS = ("cost", "price", "charge", "fee", "how much", "quote", "kitna", "\u0915\u0940\u092e\u0924",
               "\u0915\u093f\u0924\u0928\u093e", "\u0926\u093e\u092e", "\u0916\u0930\u094d\u091a")
NO_INFO_MARKER = "I do not have that information"


def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9\u0900-\u097f]+", text.lower())
    result = []
    for tok in tokens:
        if tok in STOPWORDS or len(tok) <= 1:
            continue
        if tok.isascii() and len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
            tok = tok[:-1]          # light plural handling: repairs -> repair
        result.append(tok)
    return result


def _load_kb() -> list[dict[str, Any]]:
    """Read the markdown knowledge base and split it into passages."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=600, chunk_overlap=40)
    passages: list[dict[str, Any]] = []
    for path in sorted((config.ROOT / "knowledge_base").glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        sections = re.split(r"\n(?=## )", raw)
        for section in sections:
            section = section.strip()
            if not section.startswith("## "):
                continue
            lines = section.splitlines()
            title = lines[0][3:].strip()
            body_lines = lines[1:]
            handoff = False
            clean_lines = []
            for line in body_lines:
                if line.strip().lower() == "handoff: true":
                    handoff = True
                else:
                    clean_lines.append(line)
            body = "\n".join(clean_lines).strip()
            answer = " ".join(body.replace("- ", "").split())
            for piece in splitter.split_text(body) or [body]:
                passages.append({
                    "source": path.name,
                    "title": title,
                    "text": f"{title}\n{piece}",
                    "answer": answer,
                    "handoff": handoff,
                })
    return passages


class LexicalRetriever(BaseRetriever):
    """BM25-style retriever over the FAQ and price list passages."""

    passages: list[dict[str, Any]]
    idf: dict[str, float] = {}
    k: int = 3

    def _score(self, query: str, passage: dict[str, Any]) -> float:
        q_tokens = tokenize(query)
        if not q_tokens:
            return 0.0
        p_tokens = tokenize(passage["text"])
        p_set = set(p_tokens)
        matched = [t for t in set(q_tokens) if t in p_set]
        total = sum(self.idf.get(t, 0.5) for t in set(q_tokens))
        if total == 0:
            return 0.0
        score = sum(self.idf.get(t, 0.5) for t in matched) / total
        title_tokens = set(tokenize(passage["title"]))
        if any(t in title_tokens for t in q_tokens):
            score += 0.1
        return round(min(score, 1.0), 3)

    def _get_relevant_documents(self, query: str, *, run_manager=None) -> list[Document]:
        scored = [(self._score(query, p), p) for p in self.passages]
        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            Document(
                page_content=p["text"],
                metadata={
                    "score": score,
                    "handoff": bool(p["handoff"]),
                    "title": p["title"],
                    "source": p["source"],
                    "answer": p["answer"],
                },
            )
            for score, p in scored[: self.k]
        ]


@lru_cache(maxsize=1)
def get_retriever() -> LexicalRetriever:
    passages = _load_kb()
    df: dict[str, int] = {}
    for p in passages:
        for tok in set(tokenize(p["text"])):
            df[tok] = df.get(tok, 0) + 1
    n = max(len(passages), 1)
    idf = {tok: round(math.log((n + 1) / (count + 1)) + 0.5, 4) for tok, count in df.items()}
    return LexicalRetriever(passages=passages, idf=idf, k=config.RAG_TOP_K)


@lru_cache(maxsize=1)
def _answer_chain():
    prompt = ChatPromptTemplate.from_template(
        (config.PROMPTS_DIR / "rag_answer.txt").read_text(encoding="utf-8")
    )
    return prompt | get_llm() | StrOutputParser()


def _is_price_question(question: str) -> bool:
    q = question.lower()
    return any(word in q for word in PRICE_WORDS)


def answer_question(question: str, lang: str = "en") -> dict[str, Any]:
    """Retrieve, then answer. Returns a dict with answer, found, handoff and reasons."""
    retriever = get_retriever()
    docs = retriever.invoke(question)
    top = docs[0]
    top_score = float(top.metadata["score"])
    sources = [{"title": d.metadata["title"], "source": d.metadata["source"], "score": d.metadata["score"]} for d in docs]

    # Price questions must always see the "Final repair cost" passage (marked handoff: true).
    if _is_price_question(question) and not any(d.metadata["handoff"] for d in docs):
        for p in sorted(retriever.passages, key=lambda x: not x["handoff"]):
            if p["handoff"]:
                docs = docs + [Document(page_content=p["text"], metadata={
                    "score": 0.0, "handoff": True, "title": p["title"],
                    "source": p["source"], "answer": p["answer"],
                })]
                break

    if not docs or top_score < config.RAG_THRESHOLD:
        return {
            "answer": msg("no_info", lang),
            "found": False,
            "handoff": True,
            "price_question": _is_price_question(question),
            "handoff_reason": "the answer is not in the FAQ or price list; human to call the customer back.",
            "handoff_message": msg("handoff_generic", lang),
            "top_score": top_score,
            "sources": sources,
        }

    context = "\n\n".join(
        f"[{d.metadata['source']}: {d.metadata['title']}]\n{d.page_content}"
        for d in docs if d.metadata["score"] > 0 or d.metadata["handoff"]
    )
    answer = None
    llm = get_llm()
    if llm is not None:
        try:
            answer = _answer_chain().invoke({"context": context, "question": question}).strip()
        except Exception as exc:
            print(f"[rag] model answer failed, using passage text: {type(exc).__name__}: {exc}")
    if not answer:
        answer = top.metadata["answer"]

    if NO_INFO_MARKER.lower() in answer.lower():
        return {
            "answer": msg("no_info", lang),
            "found": False,
            "handoff": True,
            "price_question": _is_price_question(question),
            "handoff_reason": "the model found no answer in the retrieved FAQ passages; human to call the customer back.",
            "handoff_message": msg("handoff_generic", lang),
            "top_score": top_score,
            "sources": sources,
        }

    price = _is_price_question(question)
    handoff = bool(top.metadata["handoff"]) or price or any(d.metadata["handoff"] for d in docs)
    if handoff:
        reason = ("pricing question: the agent can share the inspection fee and typical range but "
                  "cannot confirm the final repair cost; human to call with a written quote.")
        handoff_message = msg("price_handoff", lang)
    else:
        reason = "answered from the FAQ."
        handoff_message = ""
    return {
        "answer": answer,
        "found": True,
        "handoff": handoff,
        "price_question": price,
        "handoff_reason": reason,
        "handoff_message": handoff_message,
        "top_score": top_score,
        "sources": sources,
    }


def rag_node(state: AgentState) -> dict[str, Any]:
    """LangGraph node: answer the customer's question, hand off when needed."""
    s = dict(state)
    question = s.get("question_text") or ""
    lang = s.get("language", "en")
    result = answer_question(question, lang)

    mongo.log_decision({
        "call_id": s["call_id"],
        "visit_id": s["visit_id"],
        "agent": "rag_agent",
        "action": "rag_lookup",
        "question": question,
        "answer": result["answer"],
        "found": result["found"],
        "top_score": result["top_score"],
        "sources": result["sources"],
        "human_handoff": False,
        "reason": result["handoff_reason"],
    })
    s["rag_answer"] = result["answer"]

    if result["handoff"]:
        category = "price_question" if result["price_question"] else "faq_unanswered"
        visit_status = "confirmed" if s.get("intent") == "confirm" else "pending_human"
        reason = f"Customer asked: '{question}' \u2014 {result['handoff_reason']}"
        if s.get("intent") == "confirm":
            reason += " The visit stays confirmed."
        s["handoff"] = {
            "category": category,
            "agent": "rag_agent",
            "reason": reason,
            "visit_status": visit_status,
            "prepend_answer": result["answer"],
            "customer_message": result["handoff_message"] or msg("handoff_generic", lang),
        }
    else:
        say(s, result["answer"], lang)
    s["next_step"] = "human_handoff" if s.get("handoff") else "end"
    s["last_question"] = None
    return s
