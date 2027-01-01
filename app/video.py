"""Turns a lesson JSON into a video and poster (vertical Short or wide weekly). Free tools only."""
import base64, io, json, os, re, subprocess, sys, tempfile, urllib.request
from pathlib import Path
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
MODELS = Path(os.getenv("MODEL_DIR", HERE.parent / "models"))
VOICES = {"man": {"teacher": "hm_omega", "student": "hf_beta"},
          "woman": {"teacher": "hf_alpha", "student": "hm_psi"}}
FPS, GAP = 30, 0.45

SENTENCE = re.compile(r"[^।.?!]+[।.?!]*")
# Gemini voices, used when the free key allows it
NATURAL = {"man": {"teacher": "Puck", "student": "Leda"}, "woman": {"teacher": "Kore", "student": "Puck"}}

def voice(lesson, speed):
    """Offline voice: one sentence at a time, with a breath after each."""
    tts = Kokoro(str(MODELS / "kokoro-v1.0.onnx"), str(MODELS / "voices-v1.0.bin"))
    parts, t = [], 0.0
    for s in lesson["scenes"]:
        name = VOICES[lesson.get("teacher", "man")][s["who"]]
        sentences = [x.strip() for x in SENTENCE.findall(s["say"]) if x.strip()]
        pieces = []
        for n, text in enumerate(sentences):
            pace = speed * (0.96 if text.endswith("?") else 1.04 if text.endswith("!") else 1.0)
            a, sr = tts.create(text, voice=name, speed=pace, lang="hi")
            pieces.append(a)
            if n < len(sentences) - 1:
                pieces.append(np.zeros(int(sr * 0.32), dtype=a.dtype))
        a = np.concatenate(pieces)
        s["start"], s["speech"] = t, len(a) / sr
        a = np.concatenate([a, np.zeros(int(sr * GAP), dtype=a.dtype)])
        parts.append(a)
        t += len(a) / sr
        s["end"] = t
    return np.concatenate(parts), sr

def split_turns(audio, sr, scenes):
    """Finds where each line starts: the longest silences are the breaks between lines."""
    hop = sr // 100
    level = np.array([np.abs(audio[i:i + hop]).mean() for i in range(0, len(audio), hop)])
    quiet = level < level.max() * 0.03
    gaps, begin = [], None
    for i, q in enumerate(quiet):
        if q and begin is None:
            begin = i
        elif not q and begin is not None:
            if begin > 0:
                gaps.append((i - begin, begin, i))
            begin = None
    need = len(scenes) - 1
    if len(gaps) < need:
        raise ValueError("pauses between lines not found")
    cuts = [(b + e) // 2 * hop for _, b, e in sorted(sorted(gaps, reverse=True)[:need], key=lambda g: g[1])]
    edges = [0, *cuts, len(audio)]
    lengths = [(edges[i + 1] - edges[i]) / sr for i in range(len(scenes))]
    rate = [sec / max(20, len(s["say"])) for sec, s in zip(lengths, scenes)]
    middle = float(np.median(rate))
    if any(r < middle * 0.4 or r > middle * 2.5 for r in rate):
        raise ValueError("lines did not split cleanly")
    for i, s in enumerate(scenes):
        s["start"], s["end"] = edges[i] / sr, edges[i + 1] / sr
        s["speech"] = max(0.5, lengths[i] - 0.3)

def natural_voice(lesson, limit):
    """More human two-person voice from Gemini, in one request."""
    key = os.environ["GEMINI_API_KEY"]
    voices = NATURAL[lesson.get("teacher", "man")]
    style = {"teacher": "warm, lively Indian teacher talking to a class in natural Hinglish, with real emotion and natural breaths",
             "student": "curious young Indian student, casual and expressive"}
    turns = [{"type": "text", "text": s["say"], "annotations": [{"type": "speech_metadata", "speaker": s["who"],
              "style": style[s["who"]] + "; finish the line, then stay silent for one full second"}]} for s in lesson["scenes"]]
    body = {"model": os.getenv("TTS_MODEL", "gemini-3.8-flash-tts"), "input": [{"type": "user_input", "content": turns}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": {"mode": "conversational",
                                  "speakers": [{"speaker": w, "voice": n} for w, n in voices.items()]}}}
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/interactions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=600) as r:
        reply = json.load(r)
    data = [c["data"] for step in reply["steps"] for c in (step.get("content") or []) if c.get("data")]
    audio, sr = sf.read(io.BytesIO(base64.b64decode(data[-1])), dtype="float32")
    secs = len(audio) / sr
    if secs > limit:
        faster = secs / (limit - 1)
        if faster > 1.2:
            raise ValueError("speech is too long")
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
                              "-af", f"atempo={faster:.4f}", "-f", "f32le", "-"],
                             input=audio.tobytes(), capture_output=True, check=True).stdout
        audio = np.frombuffer(raw, dtype=np.float32)
    split_turns(audio, sr, lesson["scenes"])
    return audio, sr

def speak(lesson, limit):
    if os.getenv("GEMINI_API_KEY"):
        try:
            audio, sr = natural_voice(lesson, limit)
            lesson["voice"] = "natural"
            return audio, sr
        except Exception as e:  # never lose a video because of the voice
            detail = e.read().decode(errors="replace")[:300] if hasattr(e, "read") else ""
            print("natural voice unavailable, using offline voice:", e, detail)
    lesson["voice"] = "offline"
    audio, sr = voice(lesson, 1.0)
    secs = len(audio) / sr
    speed = 1.0
    while len(audio) / sr > limit and speed < 1.35:  # pauses do not shrink with speed, so check again
        speed = min(1.35, speed * len(audio) / sr / (limit - 2))
        audio, sr = voice(lesson, speed)
    return audio, sr

def effects(audio, sr, scenes):
    """Soft whoosh-like chirp at each scene change, made in code so there is nothing to license."""
    out = audio.copy()
    n = int(sr * 0.22)
    x = np.linspace(0, 0.22, n)
    chirp = (0.06 * np.sin(2 * np.pi * (300 * x + 1800 * x * x)) * np.sin(np.pi * x / 0.22)).astype(out.dtype)
    for s in scenes:
        i = int(s["start"] * sr)
        m = min(n, len(out) - i)
        out[i:i + m] += chirp[:m]
    return np.clip(out, -1, 1)

def build(lesson, out_mp4, out_jpg, limit=120, wide=False):
    audio, sr = speak(lesson, limit)
    secs = len(audio) / sr
    frames, hop = int(secs * FPS), sr // FPS
    loud = [float(np.abs(audio[i*hop:(i+1)*hop]).mean()) if i*hop < len(audio) else 0 for i in range(frames)]
    peak = max(loud) or 1
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        wav, part = f"{tmp}/a.wav", f"{tmp}/v.mp4"
        sf.write(wav, effects(audio, sr, lesson["scenes"]), sr)
        page = p.chromium.launch().new_page(viewport={"width": 1920, "height": 1080} if wide else {"width": 1080, "height": 1920})
        page.goto((HERE / "scene.html").as_uri())
        page.evaluate("([l, w]) => load(l, w)", [lesson, wide])
        page.evaluate("poster()")
        page.screenshot(path=str(out_jpg), type="jpeg", quality=92)
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS),
            "-c:v", "mjpeg", "-i", "-", "-i", wav, "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "48000",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", part], stdin=subprocess.PIPE)
        for i in range(frames):
            page.evaluate("([t,m]) => draw(t,m)", [i / FPS, min(1, loud[i] / peak * 1.8)])
            ff.stdin.write(page.screenshot(type="jpeg", quality=92))
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("ffmpeg failed")
        Path(out_mp4).write_bytes(Path(part).read_bytes())
    return secs

if __name__ == "__main__":
    lesson = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print("seconds:", build(lesson, sys.argv[2], sys.argv[3]))
