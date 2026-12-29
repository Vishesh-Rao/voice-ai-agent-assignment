"""Make the demo video narration with edge-tts and compute the exact slide timeline.

Each slide gets its own narration clip and a small pause, so viewers have time to read
the screen. The clips are joined into one MP3 and docs/demo_timeline.json is written.

Run: python scripts/make_narration.py
Outputs: docs/demo_narration.mp3, docs/demo_timeline.json
"""
from __future__ import annotations

import asyncio
import json
import re
import subprocess
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
VOICE = "en-US-AriaNeural"
RATE = "-2%"
SAMPLE_RATE = 44100

# (slide image, narration text for the slide, pause in seconds after the clip)
SCENES = [
    ("00_title.png",
     "Hi. This is a voice AI agent for QuickFix Home Appliances. It calls tomorrow's customers to confirm repair visits. "
     "It understands Hindi, English and Hinglish. It can cancel or reschedule a visit, offer another slot, manage a waiting "
     "list, answer FAQs, and pass urgent or unclear cases to a human. The demo uses text instead of a phone call.", 1.0),
    ("01_arch.png",
     "The app uses LangGraph with five agents. The calling agent plays the greeting and IVR menu. The detail agent uses "
     "LangChain and an LLM to turn replies into typed JSON. The RAG agent answers FAQ questions from a small retriever. "
     "The decision agent checks skills and free slots and builds the final schedule. Human handoff records cases for the team. "
     "PostgreSQL keeps visits, the waiting list, call responses and the schedule, with a unique index that stops double "
     "booking. MongoDB keeps transcripts, extracted JSON and decision logs.", 0.5),
    ("02_case1.png",
     "Now the test cases. One command runs the eight test cases and two normal confirmations. Case one: the customer presses "
     "seven twice. The agent records a wrong key and sends the visit to a human.", 0.8),
    ("03_case5.png",
     "Case five: the customer wants a full eleven AM slot. The agent offers other slots. He declines and joins the waiting list.", 0.8),
    ("04_case7.png",
     "Case seven: the customer asks the repair cost. The agent shares the inspection fee, cannot confirm the final price, keeps "
     "the visit confirmed, and passes a quote to a human.", 1.0),
    ("05_case10.png",
     "Case ten is a confirmation in Hindi.", 1.2),
    ("06_summary.png",
     "All ten calls pass.", 3.2),
    ("08_schedule.png",
     "The decision agent then publishes tomorrow's schedule by technician and fills free slots from the waiting list.", 2.0),
    ("07_waiting.png",
     "Three customers get slots. Two stay waiting because eleven AM is full.", 1.2),
    ("09_mongo.png",
     "In MongoDB, a query finds the six cases sent to a human.", 1.8),
    ("10_guard.png",
     "PostgreSQL blocked a double booking: the insert failed with a unique violation for the same technician and slot.", 1.0),
    ("11_result.png",
     "The repository has the code, README, flow diagram, integration design, training examples and results.", 1.8),
    ("12_close.png",
     "Next steps are a real phone line and LangSmith traces with your own keys. Thank you for watching.", 3.0),
]


def ffmpeg_exe() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def run_ffmpeg(args: list[str]) -> None:
    proc = subprocess.run([ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error"] + args,
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-800:])


def audio_duration(path: Path) -> float:
    proc = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not m:
        raise RuntimeError("duration not found for " + str(path))
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


async def synth(text: str, out_mp3: Path) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, VOICE, rate=RATE)
    with open(out_mp3, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="narration_"))
    timeline = []
    clips: list[tuple[Path, float, float]] = []  # (wav path, clip duration, pause)
    t = 0.0
    for i, (slide, text, extra) in enumerate(SCENES):
        mp3 = tmp / f"clip_{i:02d}.mp3"
        wav = tmp / f"clip_{i:02d}.wav"
        asyncio.run(synth(text, mp3))
        run_ffmpeg(["-i", str(mp3), "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", str(wav)])
        dur = round(audio_duration(wav), 2)
        start = round(t, 2)
        end = round(t + dur + extra, 2)
        timeline.append({"image": slide, "start": start, "end": end, "audio_seconds": dur, "pause_after": extra})
        clips.append((wav, dur, extra))
        t = end

    # Join all clips with silence of `extra` seconds after each one.
    combined_wav = tmp / "combined.wav"
    with wave.open(str(combined_wav), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        for wav_path, _, pause in clips:
            with wave.open(str(wav_path), "rb") as src:
                out.writeframes(src.readframes(src.getnframes()))
            silence_frames = int(pause * SAMPLE_RATE)
            out.writeframes(b"\x00\x00\x00\x00" * silence_frames)
    out_mp3 = DOCS / "demo_narration.mp3"
    run_ffmpeg(["-i", str(combined_wav), "-codec:a", "libmp3lame", "-b:a", "192k", str(out_mp3)])

    total = round(t, 2)
    payload = {"voice": VOICE, "rate": RATE, "audio": out_mp3.name, "duration": total,
               "fps": 30, "scenes": timeline}
    (DOCS / "demo_timeline.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    # Full script for the repo / subtitles
    (DOCS / "demo_narration.txt").write_text(
        "\n\n".join(scene[1] for scene in SCENES) + "\n", encoding="utf-8")

    print(f"video duration: {total:.2f}s ({int(total // 60)}:{int(total % 60):02d}) | audio: {out_mp3.stat().st_size} bytes")
    for s in timeline:
        print(f"  {s['start']:6.2f} - {s['end']:6.2f}  ({s['end'] - s['start']:5.2f}s)  {s['image']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
