"""Build videos/c9-timeout-demo.mp4 from videos/narration.json, the hosted demo and videos/jetbrains.mp4.

One-time setup:
    uv sync --group video
    uv run playwright install chromium
    winget install Gyan.FFmpeg
Run:
    uv run python scripts/make_video.py

Why one continuous browser recording: the app keeps the chosen Start here case in its session, so each
scene continues where the previous one stopped; the recording is cut into clips afterwards.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIDEOS = ROOT / "videos"
WORK = VIDEOS / "work"
NARRATION = VIDEOS / "narration.json"
JETBRAINS = VIDEOS / "jetbrains.mp4"
OUTPUT = VIDEOS / "c9-timeout-demo.mp4"
DEMO_URL = "https://c9-timeout.streamlit.app"
VOICE = "am_michael"
SAMPLE_RATE = 24000
WIDTH, HEIGHT, FPS = 1920, 1080, 30
GAP = 0.5  # silence after each narration, so scenes do not run together
MAX_TOTAL = 180.0


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    sys.exit(1)


def load_scenes() -> list[dict]:
    if not NARRATION.exists():
        fail(f"{NARRATION} is missing.")
    return json.loads(NARRATION.read_text(encoding="utf-8"))["scenes"]


def ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        fail("FFmpeg not found. Install it with: winget install Gyan.FFmpeg (then open a new terminal).")
    return path


def run(cmd: list[str]) -> None:
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode:
        fail(f"{' '.join(cmd[:3])} failed:\n{done.stderr[-1500:]}")


def duration(path: Path) -> float:
    import soundfile

    return soundfile.info(str(path)).duration


# --- narration -------------------------------------------------------------------------------------------

def speak_kokoro(scenes: list[dict]) -> None:
    import numpy as np
    import soundfile
    from kokoro import KPipeline

    pipeline = KPipeline(lang_code="a")
    for scene in scenes:
        chunks = [np.asarray(audio) for _, _, audio in pipeline(scene["text"], voice=VOICE, speed=0.95)]
        soundfile.write(str(WORK / f"{scene['id']}.wav"), np.concatenate(chunks), SAMPLE_RATE)


def speak_pyttsx3(scenes: list[dict]) -> None:
    import pyttsx3

    engine = pyttsx3.init()
    engine.setProperty("rate", 150)
    for scene in scenes:
        engine.save_to_file(scene["text"], str(WORK / f"{scene['id']}.wav"))
    engine.runAndWait()


def narrate(scenes: list[dict]) -> dict[str, float]:
    try:
        speak_kokoro(scenes)
        print("Narration: Kokoro")
    except Exception as exc:  # Kokoro needs torch and espeak-ng; any failure falls back to Windows voices
        print(f"Kokoro failed ({exc!r}); falling back to pyttsx3.")
        speak_pyttsx3(scenes)
    return {s["id"]: duration(WORK / f"{s['id']}.wav") + GAP for s in scenes}


# --- footage ---------------------------------------------------------------------------------------------

def wake_app(page) -> None:
    """Open the hosted demo; click 'Yes, get this app back up' if it sleeps and wait up to 90 s."""
    page.goto(DEMO_URL, wait_until="domcontentloaded")
    deadline = time.time() + 90
    while time.time() < deadline:
        for frame in page.frames:
            wake = frame.get_by_role("button", name=re.compile("get this app back up", re.I))
            if wake.count():
                wake.first.click()
                time.sleep(5)
        if any(f.get_by_role("tab", name=re.compile("Timeout card")).count()
               or f.get_by_text(re.compile("Start here")).count() for f in page.frames):
            return
        time.sleep(2)
    fail("The hosted demo did not wake up within 90 seconds.")


def english(page) -> None:
    """The sidebar language selector defaults to English; this only makes sure no other language is on."""
    spanish = page.get_by_text(re.compile("^Español$"))
    if spanish.count() and page.get_by_text("Empieza aquí").count():
        page.get_by_text("English").first.click()


def smooth_scroll(page, total: int, seconds: float) -> None:
    steps = max(int(seconds * 10), 1)
    for _ in range(steps):
        page.mouse.wheel(0, total / steps)
        time.sleep(seconds / steps)


def click_text(page, pattern: str, role: str | None = None) -> None:
    target = (page.get_by_role(role, name=re.compile(pattern, re.I)) if role
              else page.get_by_text(re.compile(pattern, re.I)))
    if target.count():
        target.first.scroll_into_view_if_needed()
        target.first.click()
        time.sleep(1.5)
    else:
        print(f"  (not found: {pattern})")


def act(scene_id: str, page, budget: float) -> None:
    """Do the scene's actions, then the caller waits out whatever is left of the narration."""
    start = time.time()
    if scene_id == "card":
        click_text(page, "Cloud9 GC", "button")
        time.sleep(4)
        smooth_scroll(page, 500, max(budget - 8, 3))
    elif scene_id == "tells":
        click_text(page, "Early tells")
        smooth_scroll(page, 450, max(budget - 4, 3))
    elif scene_id == "changes":
        click_text(page, "What changed recently")
        smooth_scroll(page, 350, max(budget - 4, 3))
    elif scene_id == "map":
        click_text(page, "Tactical map", "tab")
        time.sleep(3)
        smooth_scroll(page, 300, max(budget - 6, 3))
    elif scene_id == "replay":
        click_text(page, "Replay")
        click_text(page, "Play", "button")
    elif scene_id == "operator":
        click_text(page, "Operator", "tab")
        smooth_scroll(page, 600, max(budget - 4, 3))
    elif scene_id == "trust":
        click_text(page, "Can I trust this", "tab")
        smooth_scroll(page, 500, max(budget - 6, 3))
    elif scene_id == "close":
        click_text(page, "Timeout card", "tab")
    left = budget - (time.time() - start)
    if left > 0:
        time.sleep(left)  # slow, readable pause: the clip is as long as its narration


def record_web(scenes: list[dict], lengths: dict[str, float]) -> dict[str, tuple[float, float]]:
    """Record one continuous webm; return each web scene's (start, length) offsets within it."""
    from playwright.sync_api import sync_playwright

    spans: dict[str, tuple[float, float]] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": WIDTH, "height": HEIGHT},
                                      record_video_dir=str(WORK / "raw"),
                                      record_video_size={"width": WIDTH, "height": HEIGHT}, locale="en-US")
        page = context.new_page()
        t0 = time.time()
        wake_app(page)
        english(page)
        time.sleep(2)
        for scene in scenes:
            if scene["kind"] != "web":
                continue
            begin = time.time() - t0
            act(scene["id"], page, lengths[scene["id"]])
            spans[scene["id"]] = (begin, lengths[scene["id"]])
        video = page.video
        context.close()
        raw = Path(video.path())
        browser.close()
    raw.replace(WORK / "web.webm")
    return spans


# --- assembly --------------------------------------------------------------------------------------------

VIDEO_ARGS = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS), "-preset", "medium", "-crf", "18"]
FIT = (f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,"
       f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2,setsar=1")


def clip_web(ff: str, scene: dict, span: tuple[float, float]) -> Path:
    out = WORK / f"{scene['id']}.mp4"
    run([ff, "-y", "-ss", f"{span[0]:.2f}", "-t", f"{span[1]:.2f}", "-i", str(WORK / "web.webm"),
         "-i", str(WORK / f"{scene['id']}.wav"), "-vf", FIT, *VIDEO_ARGS, "-c:a", "aac", "-b:a", "160k",
         "-ar", "48000", "-af", f"apad=pad_dur={GAP}", "-t", f"{span[1]:.2f}", str(out)])
    return out


def clip_jetbrains(ff: str, scene: dict, length: float) -> Path:
    """Scale the recording to 1080p and stretch or trim it to the narration length."""
    out = WORK / f"{scene['id']}.mp4"
    source = duration(JETBRAINS)
    factor = length / source if source < length else 1.0  # slow down only when it is too short
    run([ff, "-y", "-i", str(JETBRAINS), "-i", str(WORK / f"{scene['id']}.wav"),
         "-vf", f"setpts={factor:.4f}*PTS,{FIT}", *VIDEO_ARGS, "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
         "-af", f"apad=pad_dur={GAP}", "-map", "0:v:0", "-map", "1:a:0", "-t", f"{length:.2f}", str(out)])
    return out


def timestamp(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def write_srt(scenes: list[dict], lengths: dict[str, float]) -> Path:
    """One subtitle per sentence, timed in proportion to its length within the scene."""
    lines, clock, index = [], 0.0, 1
    for scene in scenes:
        sentences = [s.strip() for s in re.split(r"(?<=[.?!])\s+", scene["text"]) if s.strip()]
        spoken = lengths[scene["id"]] - GAP
        total = sum(len(s) for s in sentences)
        at = clock
        for sentence in sentences:
            span = spoken * len(sentence) / total
            lines += [str(index), f"{timestamp(at)} --> {timestamp(at + span)}", sentence, ""]
            index += 1
            at += span
        clock += lengths[scene["id"]]
    path = WORK / "subtitles.srt"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def assemble(ff: str, clips: list[Path], srt: Path) -> None:
    listing = WORK / "clips.txt"
    listing.write_text("".join(f"file '{c.name}'\n" for c in clips), encoding="utf-8")
    joined = WORK / "joined.mp4"
    run([ff, "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(joined)])
    style = "FontName=Arial,FontSize=20,Outline=2,Shadow=0,MarginV=40"
    # Run inside WORK so the subtitles path needs no drive-letter escaping.
    done = subprocess.run([ff, "-y", "-i", "joined.mp4", "-vf", f"subtitles={srt.name}:force_style='{style}'",
                           *VIDEO_ARGS, "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                           str(OUTPUT.resolve())], cwd=WORK, capture_output=True, text=True)
    if done.returncode:
        fail(f"subtitle burn-in failed:\n{done.stderr[-1500:]}")


def main() -> None:
    scenes = load_scenes()
    if any(s["kind"] == "jetbrains" for s in scenes) and not JETBRAINS.exists():
        fail(f"{JETBRAINS} is missing. Record your PyCharm/Air walkthrough and save it there, then run again.")
    ff = ffmpeg()
    WORK.mkdir(parents=True, exist_ok=True)
    lengths = narrate(scenes)
    total = sum(lengths.values())
    print(f"Total length: {total:.1f} s")
    if total >= MAX_TOTAL:
        fail(f"The video would be {total:.0f} s; it must be under {MAX_TOTAL:.0f} s. Shorten videos/narration.json.")
    spans = record_web(scenes, lengths)
    clips = [clip_web(ff, s, spans[s["id"]]) if s["kind"] == "web" else clip_jetbrains(ff, s, lengths[s["id"]])
             for s in scenes]
    assemble(ff, clips, write_srt(scenes, lengths))
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()
