"""Build videos/c9-timeout-demo.mp4 from videos/narration.json, the hosted demo and videos/jetbrains.mp4.

One-time setup:
    uv sync --group video
    uv run playwright install chromium
    winget install Gyan.FFmpeg
Run:
    uv run python scripts/make_video.py [--lang es] [--voice elevenlabs|kokoro|files] [--fallback kokoro]

Voices: elevenlabs (default) needs ELEVENLABS_API_KEY, ELEVENLABS_VOICE_EN and ELEVENLABS_VOICE_ES in the
environment; files uses your recordings in videos/voice/<lang>/<scene>-<line>.wav|mp3 (the ids and texts
are listed in videos/voice/<lang>/lines.txt). Secrets are read from the environment only.

Why one continuous browser recording: the app keeps the chosen Start here case in its session, so each
scene continues where the previous one stopped; the recording is cut into clips afterwards.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIDEOS = ROOT / "videos"
WORK = VIDEOS / "work"
NARRATION = VIDEOS / "narration.json"
JETBRAINS = VIDEOS / "jetbrains.mp4"
OUTPUT = VIDEOS / "c9-timeout-demo.mp4"
DEMO_URL = "https://c9-timeout.streamlit.app"
VOICE = "af_heart"  # Kokoro's most expressive voice; an upbeat pitch suits a product pitch
SPEED = 1.08  # a little faster than neutral reads as energy, not rushing
LANG = "en"  # --lang es: Spanish narration, Spanish UI, no subtitles, separate output file
PROVIDER = "elevenlabs"  # --voice elevenlabs|kokoro|files
FALLBACK = False  # --fallback kokoro: continue with Kokoro if ElevenLabs refuses (401/429/quota)
VOICE_CACHE = VIDEOS / "voice_cache"
OWN_VOICE = VIDEOS / "voice"
ELEVEN_MODEL = "eleven_multilingual_v2"
ELEVEN_SETTINGS = {"stability": 0.45, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True}
CHAR_BUDGET = 9000  # the free plan gives ~10,000 characters a month
LINE_GAP = 0.12  # silence kept between the lines of one scene
# Per-line clean-up: trim silence (keep 80 ms), high-pass 80 Hz, de-ess, light compression, -16 LUFS.
TRIM = "silenceremove=start_periods=1:start_silence=0.08:start_threshold=-50dB"
POST = (f"{TRIM},areverse,{TRIM},areverse,highpass=f=80,deesser=i=0.4,"
        "acompressor=threshold=-18dB:ratio=2.5:attack=15:release=150,loudnorm=I=-16:TP=-1.5:LRA=11")
chars_used = 0


class VoiceError(Exception):
    """The voice provider refused or could not deliver; the message is safe to show (no secrets)."""


# Control names as the app shows them in each language (see i18n.py).
LABELS = {
    "en": {"self": "Self-scout: Cloud9 GC", "tells": "Early tells", "changes": "What changed recently",
           "map": "Tactical map", "replay": "Replay", "play": "Play", "operator": "Operator",
           "trust": "Can I trust this", "card": "Timeout card"},
    "es": {"self": "Auto-scout: Cloud9 GC", "tells": "Señales tempranas", "changes": "Qué cambió recientemente",
           "map": "Mapa táctico", "replay": "Repetición", "play": "Play", "operator": "Operator",
           "trust": "Puedo confiar", "card": "Tarjeta de timeout"},
}
SAMPLE_RATE = 24000
WIDTH, HEIGHT, FPS = 1920, 1080, 30
GAP = 0.5  # silence after each narration, so scenes do not run together
MAX_TOTAL = 180.0


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    sys.exit(1)


def load_scenes() -> list[dict]:
    if LANG == "es":
        globals()["NARRATION"] = VIDEOS / "narration.es.json"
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
    """Media length in seconds; ffprobe reads both the wav narration and the mp4 recording."""
    probe = shutil.which("ffprobe")
    if not probe:
        fail("ffprobe not found (it ships with FFmpeg). Open a new terminal after installing FFmpeg.")
    done = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of",
                           "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
    return float(done.stdout.strip())


# --- narration -------------------------------------------------------------------------------------------

def speak_kokoro(scenes: list[dict]) -> None:
    import numpy as np
    import soundfile
    import torch

    if not hasattr(torch.jit, "script"):  # spaCy's curated-transformers needs it; this torch build lacks it
        torch.jit.script = lambda fn=None, *a, **k: fn if fn is not None else (lambda g: g)
    from kokoro import KPipeline

    spanish = LANG == "es"
    pipeline = KPipeline(lang_code="e" if spanish else "a", repo_id="hexgrad/Kokoro-82M")
    voice = "ef_dora" if spanish else VOICE
    for scene in scenes:
        chunks = [np.asarray(audio) for _, _, audio in pipeline(scene["text"], voice=voice, speed=SPEED)]
        soundfile.write(str(WORK / f"{scene['id']}.wav"), np.concatenate(chunks), SAMPLE_RATE)


def speak_pyttsx3(scenes: list[dict]) -> None:
    import pyttsx3

    engine = pyttsx3.init()
    engine.setProperty("rate", 150)
    for scene in scenes:
        engine.save_to_file(scene["text"], str(WORK / f"{scene['id']}.wav"))
    engine.runAndWait()


def split_lines(text: str) -> list[str]:
    """A scene's sentences; each is one voice line (and one file to record with the files provider)."""
    return [s.strip() for s in re.split(r"(?<=[.?!])\s+", text) if s.strip()]


def export_lines(scenes: list[dict], lang: str) -> Path:
    """Write videos/voice/<lang>/lines.txt: the id and text of every line, so you know what to record."""
    folder = OWN_VOICE / lang
    folder.mkdir(parents=True, exist_ok=True)
    rows = [f"{s['id']}-{i}\t{line}" for s in scenes for i, line in enumerate(split_lines(s["text"]), 1)]
    path = folder / "lines.txt"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def postprocess(ff: str, source: Path, target: Path, pad: float = LINE_GAP) -> None:
    """Any input format -> clean mono 44.1 kHz WAV, so lines can be joined without re-encoding."""
    run([ff, "-y", "-i", str(source), "-af", f"{POST},apad=pad_dur={pad}", "-ar", "44100", "-ac", "1",
         "-c:a", "pcm_s16le", str(target)])


def join_lines(ff: str, parts: list[Path], target: Path) -> None:
    listing = target.with_suffix(".txt")
    listing.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts), encoding="utf-8")
    run([ff, "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(target)])


def eleven_request(text: str, voice_id: str, before: str, after: str) -> bytes:
    """One text-to-speech call. The key comes from the environment and is never printed or stored."""
    body = {"text": text, "model_id": ELEVEN_MODEL, "voice_settings": ELEVEN_SETTINGS}
    if before:
        body["previous_text"] = before
    if after:
        body["next_text"] = after
    request = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128",
        data=json.dumps(body).encode(), method="POST",
        headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json",
                 "Accept": "audio/mpeg"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        if exc.code in (401, 402, 429) or "quota" in detail.lower():
            raise VoiceError(f"ElevenLabs refused the request (HTTP {exc.code}): invalid key, no credits left "
                             f"or rate limit. Detail: {detail}") from None
        raise VoiceError(f"ElevenLabs HTTP {exc.code}: {detail}") from None
    except urllib.error.URLError as exc:
        raise VoiceError(f"ElevenLabs is unreachable: {exc.reason}") from None


def speak_elevenlabs(ff: str, scenes: list[dict]) -> None:
    global chars_used
    voice_id = os.environ.get(f"ELEVENLABS_VOICE_{LANG.upper()}", "").strip()
    if not os.environ.get("ELEVENLABS_API_KEY"):
        raise VoiceError("ELEVENLABS_API_KEY is not set in the environment.")
    if not voice_id:
        raise VoiceError(f"ELEVENLABS_VOICE_{LANG.upper()} is not set: put the ElevenLabs voice ID in that "
                         "environment variable.")
    cache = VOICE_CACHE / LANG
    cache.mkdir(parents=True, exist_ok=True)
    for scene in scenes:
        lines = split_lines(scene["text"])
        parts: list[Path] = []
        for i, line in enumerate(lines):
            key = json.dumps([line, voice_id, ELEVEN_MODEL, ELEVEN_SETTINGS, POST], sort_keys=True)
            cached = cache / f"{hashlib.sha256(key.encode()).hexdigest()[:24]}.wav"
            if not cached.exists():  # only unchanged lines are free; a new or edited line spends credits
                mp3 = cached.with_suffix(".mp3")
                mp3.write_bytes(eleven_request(line, voice_id, " ".join(lines[max(i - 2, 0):i]),
                                               " ".join(lines[i + 1:i + 3])))
                chars_used += len(line)
                postprocess(ff, mp3, cached)
                mp3.unlink()
            parts.append(cached)
        join_lines(ff, parts, WORK / f"{scene['id']}.wav")


def speak_files(ff: str, scenes: list[dict]) -> None:
    lines_file = export_lines(scenes, LANG)
    missing, found = [], {}
    for s in scenes:
        for i, _ in enumerate(split_lines(s["text"]), 1):
            name = f"{s['id']}-{i}"
            hit = next((p for ext in (".wav", ".mp3") if (p := OWN_VOICE / LANG / f"{name}{ext}").exists()), None)
            (found.__setitem__(name, hit) if hit else missing.append(name))
    if missing:
        raise VoiceError(f"Missing recordings in {OWN_VOICE / LANG}: {', '.join(missing[:8])}"
                         f"{' ...' if len(missing) > 8 else ''}. See {lines_file} for the text of every line.")
    for scene in scenes:
        count = len(split_lines(scene["text"]))
        parts = []
        for i in range(1, count + 1):
            part = WORK / f"{scene['id']}-{i}.wav"
            postprocess(ff, found[f"{scene['id']}-{i}"], part)
            parts.append(part)
        join_lines(ff, parts, WORK / f"{scene['id']}.wav")


def speak_kokoro_clean(ff: str, scenes: list[dict]) -> None:
    speak_kokoro(scenes)
    for scene in scenes:
        wav = WORK / f"{scene['id']}.wav"
        raw = WORK / f"{scene['id']}.raw.wav"
        wav.replace(raw)
        postprocess(ff, raw, wav, pad=0)


def budget_check() -> None:
    """Warn when the scripts of both languages together would not fit the free ElevenLabs plan."""
    total = 0
    for name in ("narration.json", "narration.es.json"):
        path = VIDEOS / name
        if path.exists():
            total += sum(len(s) for sc in json.loads(path.read_text(encoding="utf-8"))["scenes"]
                         for s in split_lines(sc["text"]))
    print(f"Script size, both languages: {total} characters.")
    if total > CHAR_BUDGET:
        print(f"WARNING: {total} characters exceed {CHAR_BUDGET}; the free plan (~10,000/month) may run out.")


def narrate(scenes: list[dict], ff: str) -> dict[str, float]:
    global PROVIDER
    if PROVIDER == "files":
        try:
            speak_files(ff, scenes)
        except VoiceError as exc:
            fail(str(exc))
    elif PROVIDER == "elevenlabs":
        budget_check()
        try:
            speak_elevenlabs(ff, scenes)
            print(f"Narration: ElevenLabs ({chars_used} new characters used this run; cached lines are free)")
        except VoiceError as exc:
            print(f"Characters used this run before stopping: {chars_used}")
            if not FALLBACK:
                fail(f"{exc}\nRe-run with --fallback kokoro to continue with Kokoro instead.")
            print(f"WARNING: {exc}\nContinuing with Kokoro.")
            PROVIDER = "kokoro"
    if PROVIDER == "kokoro":
        try:
            speak_kokoro_clean(ff, scenes)
            print("Narration: Kokoro")
        except Exception as exc:  # Kokoro needs torch and espeak-ng; any failure falls back to Windows voices
            print(f"Kokoro failed ({exc!r}); falling back to pyttsx3.")
            speak_pyttsx3(scenes)
    # Sync is unchanged: measure each real file; the timeline and the footage follow these lengths.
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


def app_frame(page):
    """Streamlit Cloud renders the app inside an iframe; controls must be searched there."""
    for frame in page.frames:
        if "/~/+/" in frame.url:
            return frame
    return page.main_frame


def english(page) -> None:
    """The sidebar language selector defaults to English; this only makes sure no other language is on."""
    frame = app_frame(page)
    if LANG == "es":
        if frame.get_by_text("Start here").count():
            frame.get_by_text(re.compile("^Español$")).first.click()
            time.sleep(3)
    elif frame.get_by_text("Empieza aquí").count():
        frame.get_by_text("English").first.click()


def smooth_scroll(page, total: int, seconds: float) -> None:
    page.mouse.move(WIDTH * 0.6, HEIGHT * 0.5)
    steps = max(int(seconds * 10), 1)
    for _ in range(steps):
        page.mouse.wheel(0, total / steps)
        time.sleep(seconds / steps)


def click_text(page, pattern: str, role: str | None = None) -> None:
    frame = app_frame(page)
    target = (frame.get_by_role(role, name=re.compile(pattern, re.I)) if role
              else frame.get_by_text(re.compile(pattern, re.I)))
    if target.count():
        target.first.scroll_into_view_if_needed()
        target.first.click()
        time.sleep(1.5)
    else:
        print(f"  (not found: {pattern})")


def act(scene_id: str, page, budget: float) -> None:
    """Do the scene's actions, then the caller waits out whatever is left of the narration."""
    start = time.time()
    lb = LABELS[LANG]
    if scene_id == "card":
        click_text(page, lb["self"], "button")
        time.sleep(4)
        smooth_scroll(page, 500, max(budget - 8, 3))
    elif scene_id == "tells":
        click_text(page, lb["tells"])
        smooth_scroll(page, 450, max(budget - 4, 3))
    elif scene_id == "changes":
        click_text(page, lb["changes"])
        smooth_scroll(page, 350, max(budget - 4, 3))
    elif scene_id == "map":
        click_text(page, lb["map"], "tab")
        time.sleep(3)
        smooth_scroll(page, 300, max(budget - 6, 3))
    elif scene_id == "replay":
        click_text(page, lb["replay"])
        click_text(page, lb["play"], "button")
    elif scene_id == "operator":
        click_text(page, lb["operator"], "tab")
        smooth_scroll(page, 600, max(budget - 4, 3))
    elif scene_id == "trust":
        click_text(page, lb["trust"], "tab")
        smooth_scroll(page, 500, max(budget - 6, 3))
    elif scene_id == "close":
        click_text(page, lb["card"], "tab")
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
                                      record_video_size={"width": WIDTH, "height": HEIGHT},
                                      locale="es-ES" if LANG == "es" else "en-US")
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


def assemble(ff: str, clips: list[Path], srt: Path | None) -> None:
    listing = WORK / "clips.txt"
    listing.write_text("".join(f"file '{c.name}'\n" for c in clips), encoding="utf-8")
    joined = WORK / "joined.mp4"
    run([ff, "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(joined)])
    if srt is None:  # Spanish edition: no subtitles at all, the joined cut is the final video
        shutil.copyfile(joined, OUTPUT)
        return
    style = "FontName=Arial,FontSize=20,Outline=2,Shadow=0,MarginV=40"
    # Run inside WORK so the subtitles path needs no drive-letter escaping.
    done = subprocess.run([ff, "-y", "-i", "joined.mp4", "-vf", f"subtitles={srt.name}:force_style='{style}'",
                           *VIDEO_ARGS, "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                           str(OUTPUT.resolve())], cwd=WORK, capture_output=True, text=True)
    if done.returncode:
        fail(f"subtitle burn-in failed:\n{done.stderr[-1500:]}")


def main() -> None:
    global LANG, OUTPUT, PROVIDER, FALLBACK
    if "--lang" in sys.argv:
        LANG = sys.argv[sys.argv.index("--lang") + 1]
    if "--voice" in sys.argv:
        PROVIDER = sys.argv[sys.argv.index("--voice") + 1]
    if PROVIDER not in ("elevenlabs", "kokoro", "files"):
        fail("--voice must be elevenlabs, kokoro or files.")
    FALLBACK = "--fallback" in sys.argv and sys.argv[sys.argv.index("--fallback") + 1] == "kokoro"
    if LANG == "es":
        OUTPUT = VIDEOS / "c9-timeout-demo-es.mp4"
    scenes = load_scenes()
    if any(s["kind"] == "jetbrains" for s in scenes) and not JETBRAINS.exists():
        fail(f"{JETBRAINS} is missing. Record your PyCharm/Air walkthrough and save it there, then run again.")
    ff = ffmpeg()
    WORK.mkdir(parents=True, exist_ok=True)
    lengths = narrate(scenes, ff)
    total = sum(lengths.values())
    print(f"Total length: {total:.1f} s")
    if total >= MAX_TOTAL:
        fail(f"The video would be {total:.0f} s; it must be under {MAX_TOTAL:.0f} s. Shorten videos/narration.json.")
    spans = record_web(scenes, lengths)
    clips = [clip_web(ff, s, spans[s["id"]]) if s["kind"] == "web" else clip_jetbrains(ff, s, lengths[s["id"]])
             for s in scenes]
    assemble(ff, clips, write_srt(scenes, lengths) if LANG == "en" else None)
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()
