"""LangChain model calls, prompts and structured output.

The model turns a free-text customer reply (Hindi, English or Hinglish) into a
typed `TurnUnderstanding` object. If no model is configured, or a call fails,
a small rule-based fallback keeps the demo running.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any, Optional

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

import config
from agents.messages import QUESTION_TEXT

SLOT_STRINGS = {"09:00-11:00", "11:00-13:00", "14:00-16:00", "16:00-18:00"}


# ----------------------------------------------------------------------------
# Structured output schema
# ----------------------------------------------------------------------------
class ExtractedDetails(BaseModel):
    appliance_and_problem: Optional[str] = Field(
        default=None, description="Appliance name and the problem, for example 'Microwave oven not heating'. Null if not given."
    )
    address_landmark: Optional[str] = Field(
        default=None, description="Landmark, house number or address detail from the customer. Null if not given."
    )
    preferred_time_text: Optional[str] = Field(
        default=None, description="The customer's own words for the preferred time, for example 'after lunch, maybe'."
    )
    preferred_slot: Optional[str] = Field(
        default=None,
        description='One of "09:00-11:00", "11:00-13:00", "14:00-16:00", "16:00-18:00" when the customer clearly names a time. Else null.',
    )
    preferred_time_unclear: bool = Field(
        default=False, description="True when the requested time is vague or uncertain, for example 'after lunch, maybe'."
    )


class TurnUnderstanding(BaseModel):
    intent: str = Field(
        default="other",
        description='One of "confirm", "cancel", "reschedule", "do_not_call", "question", "other".',
    )
    safety_risk: bool = Field(
        default=False, description="True for burning smell, smoke, sparks, gas leak, electric shock or fire."
    )
    urgency: str = Field(default="normal", description='"urgent" when safety_risk is true, else "normal".')
    language: str = Field(default="en", description='"en", "hi" (Devanagari) or "hinglish".')
    details: ExtractedDetails = Field(default_factory=ExtractedDetails)


# ----------------------------------------------------------------------------
# Model access
# ----------------------------------------------------------------------------
@lru_cache(maxsize=1)
def get_llm() -> Optional[ChatOpenAI]:
    """Return the chat model, or None when no key is configured."""
    if not config.USE_LLM:
        return None
    try:
        return ChatOpenAI(
            model=config.LLM_MODEL,
            api_key=config.LLM_API_KEY,
            base_url=config.LLM_BASE_URL,
            temperature=config.LLM_TEMPERATURE,
            timeout=config.LLM_TIMEOUT,
            max_retries=1,
            max_tokens=800,
            # This model spends its output budget on hidden reasoning by default. The phone
            # agent only needs a short JSON reply, so thinking is switched off (much faster).
            extra_body={"chat_template_kwargs": {"enable_thinking": False}},
        )
    except Exception as exc:  # bad configuration should not stop the demo
        print(f"[llm] model not available, using rule fallback: {exc}")
        return None


@lru_cache(maxsize=1)
def _turn_chain():
    raw_prompt = (config.PROMPTS_DIR / "turn_understanding.txt").read_text(encoding="utf-8")
    parser = PydanticOutputParser(pydantic_object=TurnUnderstanding)
    prompt = ChatPromptTemplate.from_template(raw_prompt).partial(
        format_instructions=parser.get_format_instructions()
    )
    llm_json = get_llm().bind(response_format={"type": "json_object"})
    return prompt | llm_json | parser


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def parse_slot(text: Optional[str]) -> Optional[str]:
    """Turn a phrase with a clock hour into a visit window. Returns None when there is no clear time."""
    if not text:
        return None
    t = text.lower()
    time_words = ("am", "pm", "baje", "\u092c\u091c\u0947", "o'clock", "oclock", "morning", "afternoon",
                  "evening", "night", "subah", "shaam", "sham", "\u0938\u0941\u092c\u0939", "\u0936\u093e\u092e",
                  "\u0926\u094b\u092a\u0939\u0930", "\u0930\u093e\u0924")
    hour = None
    for match in re.finditer(r"(\d{1,2})(?::\d{2})?\s*(am|pm|baje|\u092c\u091c\u0947|o'?clock|oclock)?", t):
        value = int(match.group(1))
        suffix = match.group(2) or ""
        if value > 23:
            continue
        before = t[max(0, match.start() - 10):match.start()]
        after = t[match.end():match.end() + 24]
        # A bare number ("Sector 12", "house number 4") is not a time.
        is_time = (bool(suffix)
                   or bool(re.search(r"\b(at|around|by|from|after|before)\s*$", before))
                   or any(w in after for w in time_words)
                   or any(w in before for w in ("subah", "shaam", "sham", "\u0938\u0941\u092c\u0939", "\u0936\u093e\u092e", "\u0926\u094b\u092a\u0939\u0930", "\u0930\u093e\u0924")))
        if is_time:
            hour = value
            break
    if hour is None:
        return None
    evening = any(w in t for w in ("pm", "afternoon", "evening", "night", "shaam", "sham", "\u0936\u093e\u092e", "\u0926\u094b\u092a\u0939\u0930", "\u0930\u093e\u0924"))
    morning = any(w in t for w in ("am", "morning", "subah", "\u0938\u0941\u092c\u0939"))
    if evening and hour < 12:
        hour += 12
    elif not morning and 1 <= hour <= 6:
        hour += 12
    if morning and hour == 12:
        hour = 0
    if hour in (9, 10):
        return "09:00-11:00"
    if hour in (11, 12, 13):
        return "11:00-13:00"
    if hour in (14, 15):
        return "14:00-16:00"
    if hour in (16, 17, 18):
        return "16:00-18:00"
    return None


def _is_vague_time(text: str) -> bool:
    vague = ("after lunch", "before lunch", "lunch", "maybe", "sometime", "some time", "around",
             "later", "evening", "afternoon", "morning", "tomorrow evening", "lunch ke baad",
             "\u0926\u094b\u092a\u0939\u0930", "\u0936\u093e\u092e", "\u0938\u0941\u092c\u0939", "\u092c\u093e\u0926", "\u0915\u094b\u0908 \u092d\u0940 \u0938\u092e\u092f")
    return any(word in text.lower() for word in vague)


def _normalize_slot(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    v = value.strip().replace(" to ", "-").replace(" \u2013 ", "-").replace("\u2013", "-")
    v = re.sub(r"(\d{1,2}):00", lambda m: f"{int(m.group(1)):02d}:00", v)
    if v in SLOT_STRINGS:
        return v
    return parse_slot(value)


# ----------------------------------------------------------------------------
# Public API
# ----------------------------------------------------------------------------
def visit_context(visit: dict[str, Any], state: dict[str, Any]) -> str:
    """One-line call context for the LLM prompt."""
    return (
        f"Customer: {visit['customer_name']}. Tomorrow ({visit['visit_date']}) booked visit: "
        f"{visit['slot_start']} to {visit['slot_end']} for {visit['appliance']} ({visit['problem']}) "
        f"with technician {visit.get('technician_name', '')}. "
        f"Call progress: intent={state.get('intent') or 'not chosen'}, stage={state.get('stage')}."
    )


def understand_turn(customer_text: str, visit_context: str, known_details: dict[str, Any],
                    last_question: Optional[str]) -> tuple[TurnUnderstanding, str]:
    """Understand one free-text customer reply. Returns (understanding, mode)."""
    question_text = QUESTION_TEXT.get(last_question or "", "None")
    llm = get_llm()
    if llm is not None:
        try:
            chain = _turn_chain()
            result: TurnUnderstanding = chain.invoke({
                "visit_context": visit_context,
                "known_details": json.dumps(known_details, ensure_ascii=False),
                "last_question": question_text,
                "customer_text": customer_text,
            })
            result = _normalize(result)
            h = _heuristic(customer_text, last_question)
            result = _merge_gaps(result, h)
            d = result.details
            if h.details.preferred_slot:
                d.preferred_slot = h.details.preferred_slot
                d.preferred_time_unclear = False
            elif d.preferred_slot and not re.search(r"\d", customer_text):
                d.preferred_slot = None          # the model invented a slot; there is no time in the text
            if d.preferred_time_text and not d.preferred_slot and not d.preferred_time_unclear:
                d.preferred_time_text = None
            return result, "llm"
        except Exception as exc:
            print(f"[llm] turn understanding failed, using rule fallback: {type(exc).__name__}: {exc}")
    return _heuristic(customer_text, last_question), "heuristic"


def _normalize(u: TurnUnderstanding) -> TurnUnderstanding:
    u.intent = (u.intent or "other").strip().lower()
    if u.intent not in {"confirm", "cancel", "reschedule", "do_not_call", "question", "other"}:
        u.intent = "other"
    u.language = (u.language or "en").strip().lower()
    if u.language not in {"en", "hi", "hinglish"}:
        u.language = "en"
    u.urgency = "urgent" if u.safety_risk else "normal"
    d = u.details
    d.preferred_slot = _normalize_slot(d.preferred_slot)
    if d.preferred_slot:
        d.preferred_time_unclear = False
    for field in ("appliance_and_problem", "address_landmark", "preferred_time_text"):
        value = getattr(d, field)
        if isinstance(value, str):
            value = value.strip()
            setattr(d, field, value or None)
    return u


def _merge_gaps(llm_u: TurnUnderstanding, h: TurnUnderstanding) -> TurnUnderstanding:
    """Keep the model result, but fill gaps from the rule fallback."""
    if h.safety_risk and not llm_u.safety_risk:
        llm_u.safety_risk = True
        llm_u.urgency = "urgent"
    if llm_u.intent in ("other", "question") and h.intent == "do_not_call":
        llm_u.intent = "do_not_call"
    if llm_u.intent in ("other", "confirm", "reschedule") and h.intent == "cancel":
        llm_u.intent = "cancel"
    if llm_u.intent == "other" and h.intent == "question":
        llm_u.intent = "question"
    ld, hd = llm_u.details, h.details
    if not ld.preferred_slot and hd.preferred_slot:
        ld.preferred_slot = hd.preferred_slot
        ld.preferred_time_unclear = False
    if not ld.preferred_time_text and hd.preferred_time_text:
        ld.preferred_time_text = hd.preferred_time_text
    if hd.preferred_time_unclear and not ld.preferred_slot and not ld.preferred_time_unclear:
        ld.preferred_time_unclear = True
    if not ld.appliance_and_problem and hd.appliance_and_problem:
        ld.appliance_and_problem = hd.appliance_and_problem
    if not ld.address_landmark and hd.address_landmark:
        ld.address_landmark = hd.address_landmark
    if h.language == "hi" and llm_u.language == "en":
        llm_u.language = "hi"
    if llm_u.intent == "other" and (ld.preferred_time_unclear or ld.preferred_slot):
        llm_u.intent = "reschedule"
    return llm_u


# ----------------------------------------------------------------------------
# Rule fallback (no model calls)
# ----------------------------------------------------------------------------
def _heuristic(text: str, last_question: Optional[str]) -> TurnUnderstanding:
    t = text.lower().strip()
    d = ExtractedDetails()
    intent = "other"
    safety = False
    lang = "hi" if re.search(r"[\u0900-\u097f]", text) else ("hinglish" if re.search(r"\b(haan|nahi|kitna|karo|chahiye|theek)\b", t) else "en")

    safety_words = ("burning smell", "burning", "smoke", "sparks", "spark", "gas leak", "shock", "fire", "smoking", "\u0927\u0941\u0906\u0901", "\u0927\u0941\u0906\u0902", "\u0906\u0917", "\u091a\u093f\u0902\u0917\u093e\u0930\u0940", "\u091c\u0932\u0928\u0947 \u0915\u0940 \u092c\u0926\u092c\u0942", "\u092c\u0930\u094d\u0928\u093f\u0902\u0917")
    dnc_words = ("do not call", "don't call", "dont call", "stop calling", "never call", "no more calls", "remove my number", "\u092b\u094b\u0928 \u092e\u0924", "\u0915\u0949\u0932 \u092e\u0924", "\u0928\u0939\u0940\u0902 \u0915\u0930\u094b \u092b\u094b\u0928", "call mat karo", "phone mat karo")
    cancel_words = ("not be home", "won't be home", "will not be home", "not at home", "cancel", "don't come", "do not come", "not needed", "\u0930\u0926\u094d\u0926", "\u0928\u0939\u0940\u0902 \u0906\u090a\u0901\u0917\u093e", "\u0928\u0939\u0940\u0902 \u0906\u090a\u0902\u0917\u0940", "\u0918\u0930 \u092a\u0930 \u0928\u0939\u0940\u0902", "cancel kar", "mat aao", "\u092e\u0924 \u0906\u0913")
    question_words = ("how much", "cost", "price", "charge", "fee", "fees", "warranty", "working hours", "service hours", "payment", "upi", "which areas", "do you repair", "how long", "kitna", "kitne", "\u0915\u093f\u0924\u0928\u093e", "\u0915\u0940\u092e\u0924", "\u0926\u093e\u092e", "\u0935\u093e\u0930\u0902\u091f\u0940", "\u0915\u093f\u0924\u0928\u0947 \u092c\u091c\u0947")
    reschedule_words = ("reschedule", "another time", "different time", "change the time", "change time", "after lunch", "tomorrow instead", "later", "another day", "different day", "can you come", "come at", "come in the", "\u092c\u093e\u0926 \u092e\u0947\u0902", "\u0926\u0942\u0938\u0930\u093e \u0938\u092e\u092f", "\u0938\u092e\u092f \u092c\u0926\u0932", "time change", "baje")

    if any(w in t for w in safety_words):
        safety = True
        intent = "other"
    elif any(w in t for w in dnc_words):
        intent = "do_not_call"
    elif any(w in t for w in cancel_words):
        intent = "cancel"
    elif any(w in t for w in question_words) and ("?" in t or any(w in t for w in question_words[:12])):
        intent = "question"
    elif any(w in t for w in reschedule_words):
        intent = "reschedule"
    elif t in {"1", "yes", "confirm", "ok", "okay", "sure", "haan", "ha", "\u0939\u093e\u0901", "\u0939\u093e\u0902"} or "confirm" in t or "\u0915\u0928\u094d\u092b\u0930\u094d\u092e" in t or "\u0939\u093e\u0901" in t or "\u0939\u093e\u0902" in t:
        intent = "confirm"

    slot = parse_slot(text)
    if slot:
        d.preferred_slot = slot
        d.preferred_time_text = text
    elif _is_vague_time(t) or (last_question == "ask_time"):
        d.preferred_time_text = text
        d.preferred_time_unclear = True

    # Map the reply to the question that was asked.
    if last_question == "ask_problem":
        core = re.split(r"[.\n]\s*landmark\b", text.strip(), maxsplit=1, flags=re.IGNORECASE)[0].strip()
        d.appliance_and_problem = core
    elif last_question == "ask_landmark":
        d.address_landmark = text.strip()
    m = re.search(r"landmark\s*(?:is|:)?\s*([^.,;]+)", t)
    if m and not d.address_landmark:
        d.address_landmark = m.group(1).strip()
    if not d.appliance_and_problem:
        m2 = re.search(r"^(.+?not\s+(?:cooling|heating|working|draining|lighting|spinning|starting)[^.]*)", text.strip(), re.IGNORECASE)
        if m2:
            d.appliance_and_problem = m2.group(1).strip()

    return TurnUnderstanding(
        intent=intent,
        safety_risk=safety,
        urgency="urgent" if safety else "normal",
        language=lang,
        details=d,
    )
