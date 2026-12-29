"""Draw the flow diagram and the one-page integration design as PNG files.

Run:  python scripts/make_diagrams.py
Outputs: docs/flow_diagram.png, docs/integration_design.png
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)

FONT_DIR = Path("C:/Windows/Fonts")


def font(size: int, bold: bool = False):
    names = ["arialbd.ttf", "arial.ttf"] if bold else ["arial.ttf"]
    for name in names:
        path = FONT_DIR / name
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


NAVY = (28, 43, 74)
BLUE = (219, 234, 254)
BLUE_B = (37, 99, 235)
GREEN = (220, 252, 231)
GREEN_B = (22, 163, 74)
AMBER = (254, 243, 199)
AMBER_B = (217, 119, 6)
RED = (254, 226, 226)
RED_B = (220, 38, 38)
PURPLE = (237, 233, 254)
PURPLE_B = (124, 58, 237)
GREY = (241, 245, 249)
GREY_B = (100, 116, 139)
WHITE = (255, 255, 255)


def wrap(draw, text: str, fnt, width: int) -> list[str]:
    out: list[str] = []
    for raw in text.split("\n"):
        words = raw.split()
        if not words:
            out.append("")
            continue
        line = ""
        for w in words:
            test = f"{line} {w}".strip()
            if draw.textlength(test, font=fnt) <= width:
                line = test
            else:
                if line:
                    out.append(line)
                line = w
        out.append(line)
    return out


def box(draw, xy, title: str, body: str = "", fill=BLUE, border=BLUE_B, tsize=19, bsize=15):
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle(xy, radius=12, fill=fill, outline=border, width=3)
    f_title = font(tsize, True)
    f_body = font(bsize)
    y = y1 + 10
    for line in wrap(draw, title, f_title, x2 - x1 - 24):
        draw.text((x1 + 12, y), line, font=f_title, fill=NAVY)
        y += tsize + 4
    if body:
        y += 2
        for line in wrap(draw, body, f_body, x2 - x1 - 24):
            draw.text((x1 + 12, y), line, font=f_body, fill=NAVY)
            y += bsize + 4
    return y


def arrow(draw, start, end, color=NAVY, width=3, label: str = "", label_xy=None, dashed: bool = False):
    x1, y1 = start
    x2, y2 = end
    if dashed:
        segments = 14
        for i in range(segments):
            if i % 2 == 0:
                xa = x1 + (x2 - x1) * i / segments
                ya = y1 + (y2 - y1) * i / segments
                xb = x1 + (x2 - x1) * (i + 1) / segments
                yb = y1 + (y2 - y1) * (i + 1) / segments
                draw.line([(xa, ya), (xb, yb)], fill=color, width=width)
    else:
        draw.line([start, end], fill=color, width=width)
    ang = math.atan2(y2 - y1, x2 - x1)
    size = 12
    p1 = (x2, y2)
    p2 = (x2 - size * math.cos(ang - 0.4), y2 - size * math.sin(ang - 0.4))
    p3 = (x2 - size * math.cos(ang + 0.4), y2 - size * math.sin(ang + 0.4))
    draw.polygon([p1, p2, p3], fill=color)
    if label:
        f = font(13)
        if label_xy is None:
            if abs(x2 - x1) < 30:
                label_xy = (x1 + 10, (y1 + y2) // 2 - 9)
            else:
                label_xy = ((x1 + x2) // 2 - int(draw.textlength(label, font=f) / 2), min(y1, y2) - 20)
        tw = draw.textlength(label, font=f)
        draw.rectangle((label_xy[0] - 3, label_xy[1] - 1, label_xy[0] + tw + 3, label_xy[1] + 17), fill=WHITE)
        draw.text(label_xy, label, font=f, fill=GREY_B)


# ----------------------------------------------------------------------------
def flow_diagram() -> None:
    img = Image.new("RGB", (1700, 1130), WHITE)
    d = ImageDraw.Draw(img)
    d.text((40, 22), "Voice AI Agent - call flow (LangGraph + LangChain + PostgreSQL + MongoDB)",
           font=font(28, True), fill=NAVY)

    # --- Main column --------------------------------------------------------
    box(d, (40, 90, 350, 170), "Call starts",
        "calling_agent: greeting + IVR menu. Press 1 confirm, 2 cancel, 3 reschedule.",
        fill=GREY, border=GREY_B)
    box(d, (40, 215, 350, 310), "Customer reply (text input)",
        "Keypad digit 1 / 2 / 3 / other, free text in Hindi, English or Hinglish, or no answer.",
        fill=BLUE, border=BLUE_B)
    box(d, (40, 355, 350, 560), "calling_agent",
        "Menu keypad handling\n- 1 -> confirm flow\n- 2 -> cancel\n- 3 -> reschedule flow\n"
        "- other digit -> wrong_key (2x -> human)\n- no_answer -> retry at 18:00\n- free text -> understand_turn first",
        fill=BLUE, border=BLUE_B)

    box(d, (440, 355, 780, 575), "detail_agent",
        "LLM turn understanding -> typed JSON:\nintent, safety_risk, language,\nappliance_and_problem, landmark,\n"
        "preferred time text / slot / unclear.\nAsks problem -> landmark -> time.\nSafety, do-not-call, cancel, question\nare handled at any stage.",
        fill=GREEN, border=GREEN_B)

    box(d, (850, 355, 1200, 555), "rag_agent",
        "Question -> BM25 retriever over\nfaq.md + price_list.md (LangChain\nBaseRetriever) -> LLM grounded answer.\n"
        "Price question or no answer:\nanswer policy + hand off to human.",
        fill=AMBER, border=AMBER_B)

    box(d, (440, 645, 780, 880), "decision_agent",
        "Checks technician skill + free slot.\n- free slot -> reschedule visit\n- full slot -> offer alternatives\n"
        "- declined -> waiting list + human\n- writes visit status:\n  confirmed / cancelled / no_answer /\n  rescheduled\n"
        "- builds final_schedule and fills\n  free slots from the waiting list",
        fill=PURPLE, border=PURPLE_B)

    box(d, (850, 645, 1200, 880), "human_handoff",
        "One place that records a handoff in\nPostgreSQL (human_handoffs, visit\nstatus) and MongoDB decision logs:\n"
        "- urgent_safety -> escalated, 15 min\n- wrong_key, unclear_details\n- full_slot (waiting list)\n"
        "- price_question (visit stays confirmed)\n- do_not_call -> do_not_call flag",
        fill=RED, border=RED_B)

    box(d, (440, 935, 1200, 1020), "End of call",
        "Agent reply saved on call_responses; full transcript + extracted JSON saved in MongoDB;\n"
        "after all calls: final_schedule published, waiting list filled, results written to results/.",
        fill=GREY, border=GREY_B)

    # --- External systems ---------------------------------------------------
    box(d, (1300, 90, 1680, 215), "LLM - LangChain ChatOpenAI",
        "NVIDIA NIM model, JSON mode +\nPydanticOutputParser. Prompts in prompts/.\nFallback rules when no key / on error.",
        fill=AMBER, border=AMBER_B)
    box(d, (1300, 245, 1680, 375), "Knowledge base (RAG)",
        "knowledge_base/faq.md\nknowledge_base/price_list.md\nFinal repair cost section = handoff: true",
        fill=AMBER, border=AMBER_B)
    box(d, (1300, 405, 1680, 590), "MongoDB - free-form documents",
        "call_transcripts\nextracted_details\nagent_decision_logs\n(transcript, extracted JSON, every decision)",
        fill=GREEN, border=GREEN_B)
    box(d, (1300, 620, 1680, 835), "PostgreSQL - system of record",
        "customers, technicians, visits,\nwaiting_list, call_responses,\nhuman_handoffs, final_schedule.\n"
        "Partial unique index blocks a second\nactive visit for one technician + slot.",
        fill=PURPLE, border=PURPLE_B)
    box(d, (1300, 865, 1680, 965), "LangSmith tracing (optional)",
        "Set LANGSMITH_API_KEY + LANGSMITH_TRACING=true to trace every graph step.",
        fill=GREY, border=GREY_B)

    # --- Main arrows --------------------------------------------------------
    arrow(d, (195, 170), (195, 213))
    arrow(d, (195, 310), (195, 353))
    arrow(d, (350, 440), (438, 440), label="1 / 3 / text", label_xy=(358, 416))
    arrow(d, (780, 420), (848, 420), label="question", label_xy=(786, 396))
    arrow(d, (610, 575), (610, 643), label="confirmed / cancel / slot", label_xy=(622, 592))
    arrow(d, (300, 560), (440, 700), label="keypad 2 / no answer", label_xy=(70, 600))
    arrow(d, (740, 560), (900, 643), label="safety / do-not-call / unclear", label_xy=(700, 600))
    arrow(d, (1025, 555), (1025, 643), label="price / no answer", label_xy=(1037, 580))
    arrow(d, (780, 760), (848, 760), label="full slot", label_xy=(788, 736))
    arrow(d, (610, 880), (610, 933), label="status saved", label_xy=(622, 892))
    arrow(d, (1025, 880), (1025, 933), label="handoff saved", label_xy=(1037, 892))

    # --- Dashed arrows to external systems ----------------------------------
    arrow(d, (760, 355), (1298, 150), color=AMBER_B, dashed=True, width=2)
    arrow(d, (1180, 355), (1298, 300), color=AMBER_B, dashed=True, width=2)
    arrow(d, (1200, 385), (1298, 200), color=AMBER_B, dashed=True, width=2)
    arrow(d, (1200, 700), (1298, 500), color=GREEN_B, dashed=True, width=2)
    arrow(d, (1200, 800), (1298, 700), color=PURPLE_B, dashed=True, width=2)

    d.text((40, 1080),
           "Solid arrows = graph transitions inside one LangGraph app. Dashed arrows = reads / writes to external systems.",
           font=font(15), fill=GREY_B)
    out = DOCS / "flow_diagram.png"
    img.save(out)
    print("saved", out)


# ----------------------------------------------------------------------------
def integration_design() -> None:
    img = Image.new("RGB", (1700, 1120), WHITE)
    d = ImageDraw.Draw(img)
    d.text((40, 22), "Integration design - Voice AI Agent for QuickFix Home Appliances (one page)",
           font=font(28, True), fill=NAVY)
    d.text((40, 62),
           "Demo uses text simulation; in production the same LangGraph app is called by the telephony layer, one thread per phone call.",
           font=font(16), fill=GREY_B)

    # 1 Telephony
    box(d, (40, 110, 350, 620), "1. Telephony / IVR",
        "Outbound call to tomorrow's customers.\n\n"
        "IVR keypad (DTMF) -> digits 1/2/3\nSpeech-to-text for free speech\n(Hindi / English / Hinglish)\n\n"
        "Text-to-speech reads Priya's replies.\n\n"
        "Call events sent to the agent API:\n- customer_text or keypad digit\n- no_answer after 3 rings\n- hangup\n\n"
        "Example providers: Exotel, Twilio,\nPlivo (not connected in this demo).",
        fill=GREY, border=GREY_B, tsize=21, bsize=15)

    # 2 Agent
    d.rounded_rectangle((400, 110, 900, 850), radius=14, fill=(248, 250, 252), outline=NAVY, width=3)
    d.text((416, 122), "2. LangGraph voice agent (Python service)", font=font(21, True), fill=NAVY)
    box(d, (420, 165, 880, 245), "calling_agent", "Greeting, IVR menu, wrong keys, no answer",
        fill=BLUE, border=BLUE_B, tsize=17, bsize=14)
    box(d, (420, 265, 880, 355), "detail_agent",
        "LangChain LLM -> typed JSON (Pydantic): intent, safety, problem, landmark, preferred time",
        fill=GREEN, border=GREEN_B, tsize=17, bsize=14)
    box(d, (420, 375, 880, 450), "rag_agent", "Retriever + FAQ/price list -> grounded answer; price or unknown -> human",
        fill=AMBER, border=AMBER_B, tsize=17, bsize=14)
    box(d, (420, 470, 880, 535), "decision_agent", "Slot availability, full-slot offer, waiting list, visit status, final schedule",
        fill=PURPLE, border=PURPLE_B, tsize=17, bsize=14)
    box(d, (420, 555, 880, 605), "human_handoff", "Records handoff and closes the call",
        fill=RED, border=RED_B, tsize=17, bsize=14)
    d.text((420, 640), "State: one LangGraph thread per call_id.", font=font(14), fill=GREY_B)
    d.text((420, 668), "API: POST /calls (start), POST /calls/{id}/turn (reply),", font=font(14), fill=GREY_B)
    d.text((420, 696), "GET /schedule?date=tomorrow (published schedule).", font=font(14), fill=GREY_B)
    d.text((420, 724), "Retries / timeouts; rule fallback if the model is down.", font=font(14), fill=GREY_B)
    d.text((420, 765), "Flow: call event -> calling_agent -> detail_agent /", font=font(14), fill=NAVY)
    d.text((420, 790), "rag_agent -> decision_agent -> human_handoff -> reply", font=font(14), fill=NAVY)
    d.text((420, 815), "to telephony (text-to-speech).", font=font(14), fill=NAVY)

    # 3 Models & KB
    box(d, (950, 110, 1300, 355), "3. Models and knowledge",
        "LLM API (OpenAI-compatible):\nNVIDIA NIM nemotron-3.5-lightning\nwith JSON mode; key in .env only.\n\n"
        "Prompts: turn_understanding.txt,\nrag_answer.txt (LangChain templates).\n\n"
        "RAG: faq.md + price_list.md, BM25\nretriever, handoff flag on prices.",
        fill=AMBER, border=AMBER_B, tsize=20, bsize=15)

    box(d, (950, 380, 1300, 640), "4. PostgreSQL (rules / truth)",
        "customers, technicians, visits,\nwaiting_list, call_responses,\nhuman_handoffs, final_schedule.\n\n"
        "Unique index on (technician_id,\nvisit_date, slot_start) blocks double\nbooking at database level.\n\n"
        "Used for schedule, constraints,\njoins and reporting.",
        fill=PURPLE, border=PURPLE_B, tsize=20, bsize=15)

    box(d, (950, 665, 1300, 860), "5. MongoDB (documents / logs)",
        "call_transcripts (full transcript)\nextracted_details (typed JSON)\nagent_decision_logs (every decision,\nhuman_handoff flag)\n\n"
        "Flexible fields, high volume,\nfast search of handoff cases.",
        fill=GREEN, border=GREEN_B, tsize=20, bsize=15)

    # 4 Ops / human team
    box(d, (1350, 110, 1680, 490), "6. Human team console",
        "Open handoffs list (from PostgreSQL\nhuman_handoffs and MongoDB logs):\n- urgent safety: call within 15 min\n"
        "- wrong key / unclear details\n- full slot: confirm waiting list\n- price question: written quote\n"
        "- do not call: SMS only\n\nWAITING LIST view (priority order)\nCALLBACK QUEUE (no answer, 18:00)",
        fill=RED, border=RED_B, tsize=20, bsize=14)

    box(d, (1350, 515, 1680, 700), "7. Monitoring and tracing",
        "LangSmith: trace of every graph\nnode and LLM call (API key).\nMongoDB decision logs: audit trail.\n"
        "results/ files: test results,\nschedule, queries, transcripts.\nDaily run report to the ops team.",
        fill=GREY, border=GREY_B, tsize=20, bsize=14)

    box(d, (1350, 725, 1680, 890), "8. Security and privacy",
        "Keys only in .env (gitignored).\nPhone numbers masked in logs where\nneeded; PII stays inside the company\n"
        "network. Human approval for price\npromises or refunds.",
        fill=GREY, border=GREY_B, tsize=20, bsize=14)

    # Arrows
    arrow(d, (350, 300), (398, 300), width=3)
    arrow(d, (350, 400), (398, 400), width=3)
    arrow(d, (900, 300), (948, 240), width=3)
    arrow(d, (900, 420), (948, 250), color=AMBER_B, width=3)
    arrow(d, (900, 510), (948, 480), width=3)
    arrow(d, (900, 620), (948, 730), width=3)
    arrow(d, (1300, 280), (1348, 230), color=AMBER_B, width=3)
    arrow(d, (1300, 490), (1348, 420), color=PURPLE_B, width=3)
    arrow(d, (1300, 760), (1348, 580), color=GREEN_B, width=3)
    arrow(d, (1100, 860), (1100, 880), color=GREY_B, width=2)

    # Footer
    d.rounded_rectangle((40, 915, 1680, 1090), radius=12, fill=(248, 250, 252), outline=GREY_B, width=2)
    d.text((56, 927), "Production notes", font=font(17, True), fill=NAVY)
    notes = [
        "1) Same code path as the demo: the telephony layer sends text/keypad events and reads back the agent reply; no agent logic lives in the IVR.",
        "2) One call = one visit = one LangGraph thread_id (call_id). A second call for the same visit (retry) uses attempt_no=2 and re-checks the latest visit status.",
        "3) Tomorrow's schedule is published by decision_agent.build_tomorrow_schedule(): active visits first, then the waiting list by priority into free slots with a matching skill.",
        "4) If a human resolves a handoff, the team updates visits.status / human_handoffs.status; the next schedule build reflects it. Double booking is always blocked by the database.",
        "5) The LLM key and database addresses come from environment variables (.env, gitignored). Missing key or model error falls back to the rule-based understanding in agents/llm.py.",
    ]
    y = 955
    for line in notes:
        d.text((56, y), line, font=font(14), fill=NAVY)
        y += 25

    out = DOCS / "integration_design.png"
    img.save(out)
    print("saved", out)


if __name__ == "__main__":
    flow_diagram()
    integration_design()
