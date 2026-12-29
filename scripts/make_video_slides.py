"""Render the slides for the demo video (1920x1080 PNG) from the real run data.

Inputs (all real output of the project):
- live replay output of `python app.py demo --replay --plain` (run fresh here)
- results/schedule_by_technician.txt, results/mongo_queries.json,
  results/waiting_list_decisions.json, results/double_booking_guard.txt
- docs/flow_diagram.png

Outputs: docs/demo_slides/*.png
Run: python scripts/make_video_slides.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SLIDES = ROOT / "docs" / "demo_slides"
SLIDES.mkdir(parents=True, exist_ok=True)
RESULTS = ROOT / "results"
W, H = 1920, 1080

FONT_DIR = Path("C:/Windows/Fonts")

# colours
BG_TOP = (7, 17, 38)
BG_BOT = (13, 26, 52)
WHITE = (230, 237, 243)
DIM = (139, 148, 158)
CYAN = (121, 192, 255)
PURPLE = (210, 168, 255)
GREEN = (63, 185, 80)
BRIGHT_GREEN = (126, 231, 135)
RED = (248, 81, 73)
YELLOW = (255, 212, 121)
ORANGE = (210, 153, 34)
BLUE = (88, 166, 255)
GREY_LINE = (48, 54, 61)


def seg_font(names: list[str], size: int) -> ImageFont.FreeTypeFont:
    for name in names:
        p = FONT_DIR / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def ui_font(size: int, bold: bool = False):
    return seg_font(["segoeuib.ttf", "arialbd.ttf"] if bold else ["segoeui.ttf", "arial.ttf"], size)


def mono_font(size: int, bold: bool = False):
    return seg_font(["consolab.ttf", "consola.ttf"] if bold else ["consola.ttf", "cour.ttf"], size)


def devanagari_font(size: int, bold: bool = False):
    names = ["Nirmala.ttc", "NirmalaB.ttf", "Nirmala.ttf", "mangal.ttf"]
    return seg_font(names, size)


def has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in text)


def gradient_bg() -> Image.Image:
    img = Image.new("RGB", (W, H), BG_TOP)
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    return img


def center_text(d: ImageDraw.ImageDraw, y: int, text: str, fnt, fill) -> None:
    w = d.textlength(text, font=fnt)
    d.text(((W - w) / 2, y), text, font=fnt, fill=fill)


# ---------------------------------------------------------------------------
# Terminal slide
# ---------------------------------------------------------------------------
def terminal_slide(name: str, lines: list, window_title: str = "python app.py demo --replay") -> None:
    """Draw a terminal window with styled lines.

    A line is a string, or a list of (text, color, bold) segments.
    """
    img = gradient_bg()
    d = ImageDraw.Draw(img)
    left, top, right, bottom = 56, 36, W - 56, H - 36
    d.rounded_rectangle((left, top, right, bottom), radius=16, fill=(13, 17, 23), outline=GREY_LINE, width=2)
    # title bar
    for i, col in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        cx = left + 36 + i * 28
        d.ellipse((cx - 8, top + 28 - 8, cx + 8, top + 28 + 8), fill=col)
    f_title = ui_font(22)
    tw = d.textlength(window_title, font=f_title)
    d.text(((W - tw) / 2, top + 15), window_title, font=f_title, fill=DIM)
    d.text((right - 210, top + 15), "voice-ai-agent", font=f_title, fill=(70, 80, 92))
    d.line([(left, top + 54), (right, top + 54)], fill=(33, 38, 45), width=2)

    # normalise lines to (segments, plain length)
    norm: list[list[tuple[str, tuple, bool]]] = []
    for line in lines:
        if isinstance(line, str):
            norm.append([(line, WHITE, False)])
        else:
            norm.append(list(line))
    while norm and not "".join(s[0] for s in norm[-1]).strip():
        norm.pop()
    if not norm:
        norm = [[("(empty)", DIM, False)]]

    max_len = max(len("".join(s[0] for s in segs)) for segs in norm)
    x0, y0 = left + 40, top + 78
    avail_w = right - left - 80
    avail_h = bottom - y0 - 26
    size = 26
    size = min(size, int(avail_w / max(1, max_len * 0.553)))
    size = min(size, int(avail_h / max(1, len(norm) * 1.34)))
    size = max(15, size)
    line_h = int(round(size * 1.34))
    f = mono_font(size)
    fb = mono_font(size, bold=True)
    y = y0 + max(0, (avail_h - len(norm) * line_h) // 2)
    for segs in norm:
        x = x0
        for text, col, bold in segs:
            if has_devanagari(text):
                fnt = devanagari_font(size, bold)
            else:
                fnt = fb if bold else f
            d.text((x, y), text, font=fnt, fill=col)
            x += d.textlength(text, font=fnt)
        y += line_h
    out = SLIDES / name
    img.save(out)
    print("saved", out.name, f"({len(norm)} lines, font {size})")


def tokens(text: str, base=WHITE):
    """Colour PASS / FAIL / (OK) tokens inside a normal text run."""
    out = []
    for part in re.split(r"(PASS|FAIL|\(OK\)|\(no answer[^)]*\))", text):
        if not part:
            continue
        if part == "PASS":
            out.append((part, GREEN, True))
        elif part == "FAIL":
            out.append((part, RED, True))
        elif part.startswith("(OK)"):
            out.append((part, BRIGHT_GREEN, True))
        elif part.startswith("(no answer"):
            out.append((part, PURPLE, True))
        else:
            out.append((part, base, False))
    return out


def style_line(line: str):
    s = line.rstrip("\n")
    st = s.strip()
    if not st:
        return [("", WHITE, False)]
    if set(st) <= {"="}:
        return [(s, (31, 111, 235), False)]
    if set(st) <= {"-"}:
        return [(s, GREY_LINE, False)]
    if re.match(r"^\[\d+/\d+\] ", st):
        return [(s, CYAN, True)]
    if st.upper() == st and any(k in st for k in ("SUMMARY", "WAITING LIST", "SCHEDULE", "MONGODB", "POSTGRESQL", "DOUBLE-BOOKING", "VOICE AI AGENT")):
        return [(s, CYAN, True)]
    m = re.match(r"^(\s*)(Priya|Customer)(\s*):(.*)$", s)
    if m:
        label_col = CYAN if m.group(2) == "Priya" else PURPLE
        return [(m.group(1) + m.group(2) + m.group(3) + ":", label_col, True)] + tokens(m.group(4))
    if st.startswith("Result   :"):
        return [("    Result   :", DIM, False)] + tokens(" " + st[len("Result   :"):].lstrip())
    if st.startswith("Check    :"):
        return [("    Check    :", DIM, False)] + tokens(" " + st[len("Check    :"):].lstrip())
    if "->" in s:
        before, _, after = s.partition("->")
        return [(before, WHITE, False), ("->", BRIGHT_GREEN, True), (after, BRIGHT_GREEN, False)]
    if st.startswith("Booked from") or st.startswith("Still waiting"):
        return [(s, YELLOW, True)]
    if st.startswith("reason:"):
        return [(s, DIM, False)]
    if st.startswith("Technician:"):
        return [(s, YELLOW, True)]
    return tokens(s)


# ---------------------------------------------------------------------------
# Text content slides
# ---------------------------------------------------------------------------
def title_slide() -> None:
    img = gradient_bg()
    d = ImageDraw.Draw(img)
    # soft accent shapes
    d.ellipse((1380, -260, 2180, 540), fill=(17, 36, 74))
    d.ellipse((-420, 760, 380, 1560), fill=(15, 30, 62))
    d.rounded_rectangle((140, 250, 152, 560), radius=6, fill=CYAN)
    d.text((205, 240), "Voice AI Agent", font=ui_font(132, True), fill=WHITE)
    d.text((205, 405), "Home appliance repair visit confirmation", font=ui_font(54), fill=(201, 214, 234))
    d.text((205, 492), "LangGraph  ·  LangChain  ·  RAG  ·  PostgreSQL  ·  MongoDB", font=ui_font(34), fill=CYAN)
    d.rounded_rectangle((205, 585, 930, 655), radius=34, fill=(16, 45, 58), outline=(24, 96, 96), width=2)
    d.text((238, 602), "Text-simulation demo  ·  8 test cases + 2 calls  ·  3 min", font=ui_font(28), fill=(126, 231, 135))
    # terminal chip
    d.rounded_rectangle((205, 720, 1420, 935), radius=18, fill=(13, 17, 23), outline=GREY_LINE, width=2)
    fm = mono_font(27)
    d.text((240, 742), "$ python app.py demo --replay", font=mono_font(27, True), fill=CYAN)
    d.text((240, 788), "10/10 calls passed  ·  12 schedule rows  ·  6 human handoffs", font=fm, fill=WHITE)
    d.text((240, 834), "PostgreSQL double-booking guard: BLOCKED", font=fm, fill=BRIGHT_GREEN)
    d.text((240, 880), "results/: test_results · schedule · transcripts · mongo_queries", font=fm, fill=DIM)
    d.text((205, 990), "github.com/Vishesh-Rao/voice-ai-agent-assignment", font=ui_font(26), fill=(120, 140, 170))
    out = SLIDES / "00_title.png"
    img.save(out)
    print("saved", out.name)


def arch_slide() -> None:
    img = gradient_bg()
    d = ImageDraw.Draw(img)
    d.text((90, 44), "Architecture: five LangGraph agents", font=ui_font(54, True), fill=WHITE)
    d.text((92, 112), "One call = one thread_id  ·  each customer turn is one graph.invoke()  ·  LangChain JSON mode + Pydantic schema",
           font=ui_font(26), fill=CYAN)
    diagram = Image.open(ROOT / "docs" / "flow_diagram.png").convert("RGB")
    card = (70, 162, W - 70, H - 36)
    d.rounded_rectangle(card, radius=18, fill=(248, 250, 252), outline=GREY_LINE, width=2)
    max_w, max_h = (card[2] - card[0] - 36), (card[3] - card[1] - 36)
    scale = min(max_w / diagram.width, max_h / diagram.height)
    resized = diagram.resize((int(diagram.width * scale), int(diagram.height * scale)), Image.LANCZOS)
    px = card[0] + (card[2] - card[0] - resized.width) // 2
    py = card[1] + (card[3] - card[1] - resized.height) // 2
    img.paste(resized, (px, py))
    out = SLIDES / "01_arch.png"
    img.save(out)
    print("saved", out.name)


def result_slide() -> None:
    img = gradient_bg()
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((60, 44, W - 60, H - 44), radius=22, fill=(13, 17, 23), outline=GREY_LINE, width=2)
    # green check circle
    cx, cy, r = 180, 220, 64
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(18, 52, 34), outline=GREEN, width=4)
    d.line([(cx - 28, cy + 2), (cx - 8, cy + 24), (cx + 30, cy - 22)], fill=BRIGHT_GREEN, width=10, joint="curve")
    d.text((290, 168), "10 / 10 calls passed", font=ui_font(88, True), fill=WHITE)
    d.text((294, 278), "8 assignment cases + 2 normal confirmations (English and Hindi)", font=ui_font(34), fill=(201, 214, 234))
    tiles = [
        ("12", "schedule rows", "9 bookings + 3 from the waiting list", CYAN),
        ("3", "waiting-list fills", "priority order, skill match", BRIGHT_GREEN),
        ("6", "human handoffs", "wrong key, unclear, full slot, safety, price, DNC", YELLOW),
        ("2", "inserts blocked", "unique index stops double booking", RED),
    ]
    x, y, tw, th, gap = 110, 390, 404, 240, 24
    for i, (num, label, note, col) in enumerate(tiles):
        col_x = x + (i % 2) * (tw + gap)
        row_y = y + (i // 2) * (th + gap)
        d.rounded_rectangle((col_x, row_y, col_x + tw, row_y + th), radius=18, fill=(18, 24, 34), outline=GREY_LINE, width=2)
        d.text((col_x + 30, row_y + 16), num, font=ui_font(76, True), fill=col)
        d.text((col_x + 30, row_y + 116), label, font=ui_font(34, True), fill=WHITE)
        for j, ln in enumerate(textwrap.wrap(note, 38)[:2]):
            d.text((col_x + 30, row_y + 168 + j * 30), ln, font=ui_font(24), fill=DIM)
    d.text((110, 950), "Saved in results/:  test_results.md  ·  schedule_by_technician.txt  ·  call_transcripts.json  ·  mongo_queries.json  ·  double_booking_guard.txt",
           font=ui_font(23), fill=DIM)
    out = SLIDES / "11_result.png"
    img.save(out)
    print("saved", out.name)


def close_slide() -> None:
    img = gradient_bg()
    d = ImageDraw.Draw(img)
    d.text((100, 64), "Included in the repository", font=ui_font(64, True), fill=WHITE)
    d.text((102, 152), "github.com/Vishesh-Rao/voice-ai-agent-assignment", font=ui_font(32), fill=CYAN)
    items = [
        ("LangGraph app", "5 agents: calling, detail, RAG, decision, human handoff"),
        ("LangChain", "ChatOpenAI JSON mode, prompts, Pydantic structured output"),
        ("RAG", "hand-written FAQ + price list; price questions go to a human"),
        ("PostgreSQL", "schema, SQL query by technician, double-booking unique index"),
        ("MongoDB", "call transcripts, extracted JSON, agent decision logs"),
        ("Tests + data", "8 test cases + 2 calls, results/, 10 JSONL training examples"),
        ("Docs", "README, flow diagram, one-page integration design, demo script"),
        ("Run it", "python app.py all  |  python app.py demo --replay  |  interactive"),
    ]
    y = 240
    for head, body in items:
        d.rounded_rectangle((100, y, W - 100, y + 78), radius=14, fill=(16, 23, 36), outline=GREY_LINE, width=2)
        d.text((132, y + 19), head, font=ui_font(30, True), fill=YELLOW)
        d.text((470, y + 20), body, font=ui_font(29), fill=WHITE)
        y += 92
    d.text((100, 1000), "Next step: real phone line (IVR + speech to text) and LangSmith traces with your own API key.  Thank you.",
           font=ui_font(28), fill=(170, 185, 205))
    out = SLIDES / "12_close.png"
    img.save(out)
    print("saved", out.name)


# ---------------------------------------------------------------------------
# Parse the real demo output
# ---------------------------------------------------------------------------
def demo_replay_text() -> str:
    proc = subprocess.run([sys.executable, str(ROOT / "app.py"), "demo", "--replay", "--plain"],
                          cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise SystemExit("demo --replay failed:\n" + proc.stderr[-2000:])
    return proc.stdout


def parse_sections(text: str) -> dict[str, list[str]]:
    lines = text.splitlines()
    sections: dict[str, list[str]] = {}
    current = None
    i = 0
    while i < len(lines):
        line = lines[i]
        if (set(line.strip()) == {"="} and len(line.strip()) > 10 and i + 2 < len(lines)
                and set(lines[i + 2].strip()) == {"="}):
            # banner line, heading line, banner line: keep all three once
            current = lines[i + 1].strip()
            sections[current] = [lines[i], lines[i + 1], lines[i + 2]]
            i += 3
            continue
        if current is not None:
            sections[current].append(line)
        i += 1
    for key in sections:
        while sections[key] and not sections[key][-1].strip():
            sections[key].pop()
    return sections


def parse_case_blocks(text: str) -> list[list[str]]:
    blocks, cur = [], None
    for line in text.splitlines():
        if re.match(r"^\[\d+/\d+\] ", line):
            cur = [line]
        elif cur is not None:
            cur.append(line)
            if re.match(r"^-{20,}$", line):
                blocks.append(cur[:-1])
                cur = None
    return blocks


def parse_schedule_rows(text: str) -> list[dict[str, str]]:
    rows, tech = [], ""
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("Technician:"):
            tech = s.split(":", 1)[1].strip()
        elif re.match(r"^\d{2}:\d{2}-\d{2}:\d{2} \| ", s):
            parts = [p.strip() for p in s.split("|")]
            slot = parts[0]
            customer = parts[1].split(" (")[0].strip()
            appliance = parts[2]
            status = parts[3]
            source = parts[4].replace("source=", "") if len(parts) > 4 else ""
            rows.append({"technician": tech, "slot": slot, "customer": customer,
                         "appliance": appliance, "status": status, "source": source})
    return rows


STATUS_COLORS = {
    "confirmed": BRIGHT_GREEN,
    "pending_human": YELLOW,
    "no_answer_retry": ORANGE,
    "urgent_human": RED,
    "do_not_call_hold": RED,
    "rescheduled": BLUE,
    "filled_from_waiting_list": BLUE,
}


def main() -> None:
    title_slide()
    arch_slide()

    text = demo_replay_text()
    blocks = parse_case_blocks(text)
    print("case blocks:", len(blocks))
    for idx, name in ((0, "02_case1.png"), (4, "03_case5.png"), (6, "04_case7.png"), (9, "05_case10.png")):
        if idx < len(blocks):
            styled = [style_line(l) for l in blocks[idx]]
            terminal_slide(name, styled)

    sections = parse_sections(text)
    for heading in sections:
        print("section:", heading)

    summary = sections.get("TEST CASE SUMMARY")
    if summary:
        terminal_slide("06_summary.png", [style_line(l) for l in summary])

    waiting = sections.get("WAITING LIST DECISIONS (PRIORITY ORDER)")
    if waiting:
        # add a little colour to the waiting lines that contain ->
        lines = []
        for l in waiting:
            lines.append(style_line(l))
        terminal_slide("07_waiting.png", lines)

    # compact schedule table from the real schedule file
    sched_text = (RESULTS / "schedule_by_technician.txt").read_text(encoding="utf-8")
    rows = parse_schedule_rows(sched_text)
    print("schedule rows:", len(rows))
    table: list = [
        [("final_schedule for tomorrow - one row per technician and slot", DIM, False)],
        [("", WHITE, False)],
        [(f"  {'Technician':<15}{'Slot':<13}{'Customer':<17}{'Appliance':<17}Status", CYAN, True)],
        [(f"  {'-' * 15}{'-' * 13}{'-' * 17}{'-' * 17}{'-' * 26}", GREY_LINE, False)],
    ]
    for r in rows:
        color = STATUS_COLORS.get(r["status"], WHITE)
        table.append([
            (f"  {r['technician']:<15}{r['slot']:<13}{r['customer']:<17}{r['appliance']:<17}", WHITE, False),
            (r["status"], color, True),
        ])
    table.append([("", WHITE, False)])
    table.append([("  Blue rows were filled from the waiting list by the decision agent.", DIM, False)])
    terminal_slide("08_schedule.png", table, window_title="final_schedule - tomorrow by technician (from PostgreSQL)")

    # MongoDB handoffs from the real query result
    mongo = json.loads((RESULTS / "mongo_queries.json").read_text(encoding="utf-8"))
    cases = sorted(mongo["query_find_human_handoff_cases"]["results"], key=lambda c: c.get("visit_id") or 0)
    mongo_lines: list = [
        [("  Query: db.agent_decision_logs.find({ human_handoff: true })", CYAN, True)],
        [(f"  {len(cases)} cases sent to a human team member", DIM, False)],
        [("", WHITE, False)],
    ]
    for c in cases:
        mongo_lines.append([
            (f"  Visit {c.get('visit_id'):>2}  ", YELLOW, True),
            (f"{c.get('agent'):<15}", CYAN, False),
            (f"{c.get('handoff_category'):<17}", WHITE, True),
        ])
        reason = textwrap.shorten(str(c.get("reason", "")), width=86, placeholder="...")
        for m in textwrap.wrap(reason, width=86):
            mongo_lines.append([("        " + m, DIM, False)])
        mongo_lines.append([("", WHITE, False)])
    mongo_lines.append([("  MongoDB also keeps one transcript + one extracted JSON document per call.", DIM, False)])
    terminal_slide("09_mongo.png", mongo_lines, window_title="python app.py demo --replay  (MongoDB query results)")

    # double-booking guard from the real guard output
    guard = (RESULTS / "double_booking_guard.txt").read_text(encoding="utf-8").splitlines()
    def pick(prefix: str) -> list[str]:
        return [l.strip() for l in guard if l.strip().startswith(prefix)]
    existing = pick("Existing active visit")
    attempt = pick("Attempt:")
    results = pick("RESULT:")
    check = pick("CHECK:")
    guard_lines: list = [
        [("  Rule: one technician can hold only ONE active visit per date and time slot.", WHITE, False)],
        [("  Index: visits_one_active_visit_per_tech_slot (technician_id, visit_date, slot_start)", DIM, False)],
        [("         WHERE status <> 'cancelled'", DIM, False)],
        [("", WHITE, False)],
    ]
    for line in existing + attempt:
        label, _, rest = line.partition(":")
        wrapped = textwrap.wrap(rest.strip(), width=84)
        guard_lines.append([(f"  {label}: ", CYAN, True)] + ([(wrapped[0], WHITE, False)] if wrapped else []))
        for extra in wrapped[1:]:
            guard_lines.append([("  " + " " * len(label) + "  " + extra, WHITE, False)])
    guard_lines.append([("", WHITE, False)])
    if results:
        label, _, rest = results[0].partition(":")
        wrapped = textwrap.wrap(rest.strip(), width=84)
        guard_lines.append([("  RESULT: ", BRIGHT_GREEN, True), (wrapped[0] if wrapped else "", BRIGHT_GREEN, True)])
        for extra in wrapped[1:]:
            guard_lines.append([("          " + extra, BRIGHT_GREEN, True)])
    for line in check:
        guard_lines.append([("  " + line, BRIGHT_GREEN, False)])
    if len(results) > 1:
        guard_lines.append([("", WHITE, False)])
        guard_lines.append([("  Same rule on the published final_schedule (UNIQUE constraint):", DIM, False)])
        label, _, rest = results[1].partition(":")
        wrapped = textwrap.wrap(rest.strip(), width=84)
        guard_lines.append([("  RESULT: ", BRIGHT_GREEN, True), (wrapped[0] if wrapped else "", BRIGHT_GREEN, True)])
        for extra in wrapped[1:]:
            guard_lines.append([("          " + extra, BRIGHT_GREEN, True)])
    terminal_slide("10_guard.png", guard_lines, window_title="python app.py demo --replay  (PostgreSQL guard)")

    result_slide()
    close_slide()


if __name__ == "__main__":
    main()
