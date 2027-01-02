"""Turns a lesson JSON into a video and poster (vertical Short or wide weekly). Free tools only."""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
MODELS = Path(os.getenv("MODEL_DIR", HERE.parent / "models"))
VOICES = {"man": {"teacher": "hm_omega", "student": "hf_beta"},
          "woman": {"teacher": "hf_alpha", "student": "hm_psi"}}
FPS, GAP = 30, 0.25

# mood: (pace, loudness, pitch in semitones, pause between sentences)
FEEL = {"excited": (1.0, 1.15, 0.7, 0.22), "surprised": (1.02, 1.22, 2.0, 0.40), "happy": (1.03, 1.05, 0.8, 0.22),
        "curious": (0.97, 1.00, 1.0, 0.28), "thinking": (0.90, 0.80, -0.8, 0.55), "serious": (0.93, 1.05, -1.2, 0.40),
        "worried": (0.92, 0.78, -0.6, 0.45)}

TEMPO = 1.12  # overall speaking rate, applied after synthesis so words stay clear

def pitch(a, sr, semitones):
    """Raises or lowers the voice without changing how long it lasts."""
    k = 2 ** (semitones / 12)
    out = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af",
                          f"asetrate={int(sr * k)},aresample={sr},atempo={TEMPO / k:.5f}", "-f", "f32le", "-"],
                         input=a.astype("float32").tobytes(), capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32)

def voice(lesson, speed):
    tts = Kokoro(str(MODELS / "kokoro-v1.0.onnx"), str(MODELS / "voices-v1.0.bin"))
    parts, t = [], 0.0
    for s in lesson["scenes"]:
        name = VOICES[lesson.get("teacher", "man")][s["who"]]
        pace, loud, tone, pause = FEEL.get(s.get("mood"), (1.0, 1.0, 0.0, 0.25))
        sentences = [x.strip() for x in re.findall(r"[^।.?!]+[।.?!]*", s["say"]) if x.strip()]
        joined = []  # very short sentences come out garbled, so keep them with the next one
        for x in sentences:
            if joined and len(joined[-1]) < 25:
                joined[-1] += " " + x
            else:
                joined.append(x)
        sentences = joined
        pieces = []
        for n, text in enumerate(sentences):
            # each sentence gets its own tune: questions go up, exclamations get a lift
            lift = 0.8 if text.endswith("?") else 0.5 if text.endswith("!") else 0.0
            a, sr = tts.create(text, voice=name, speed=speed * pace, lang="hi")
            pieces.append(np.clip(pitch(a, sr, tone + lift) * loud, -1, 1).astype("float32"))
            if n < len(sentences) - 1:
                pieces.append(np.zeros(int(sr * pause / TEMPO), dtype="float32"))
        a = np.concatenate(pieces)
        s["start"], s["speech"] = t, len(a) / sr
        a = np.concatenate([a, np.zeros(int(sr * GAP), dtype="float32")])
        parts.append(a)
        t += len(a) / sr
        s["end"] = t
    return np.concatenate(parts), sr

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
    speed = 1.1
    audio, sr = voice(lesson, speed)
    # talk a little faster if too long, but never so fast that words blur
    while len(audio) / sr > limit and speed < 1.22:
        speed = min(1.22, speed * len(audio) / sr / (limit - 2))
        audio, sr = voice(lesson, speed)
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
