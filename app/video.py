"""Turns a lesson JSON into a 1080x1920 video and poster. Free tools only."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
MODELS = Path(os.getenv("MODEL_DIR", HERE.parent / "models"))
VOICES = {"man": {"teacher": "hm_omega", "student": "hf_beta"},
          "woman": {"teacher": "hf_alpha", "student": "hm_psi"}}
FPS, GAP = 30, 0.25

def voice(lesson, speed):
    tts = Kokoro(str(MODELS / "kokoro-v1.0.onnx"), str(MODELS / "voices-v1.0.bin"))
    parts, t = [], 0.0
    for s in lesson["scenes"]:
        a, sr = tts.create(s["say"], voice=VOICES[lesson.get("teacher", "man")][s["who"]], speed=speed, lang="hi")
        s["start"], s["speech"] = t, len(a) / sr
        a = np.concatenate([a, np.zeros(int(sr * GAP), dtype=a.dtype)])
        parts.append(a)
        t += len(a) / sr
        s["end"] = t
    return np.concatenate(parts), sr

def build(lesson, out_mp4, out_jpg):
    audio, sr = voice(lesson, 1.1)
    secs = len(audio) / sr
    if secs > 120:  # keep the video within two minutes
        audio, sr = voice(lesson, min(1.4, 1.1 * secs / 118))
        secs = len(audio) / sr
    frames, hop = int(secs * FPS), sr // FPS
    loud = [float(np.abs(audio[i*hop:(i+1)*hop]).mean()) if i*hop < len(audio) else 0 for i in range(frames)]
    peak = max(loud) or 1
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        wav, part = f"{tmp}/a.wav", f"{tmp}/v.mp4"
        sf.write(wav, audio, sr)
        page = p.chromium.launch().new_page(viewport={"width": 1080, "height": 1920})
        page.goto((HERE / "scene.html").as_uri())
        page.evaluate("l => load(l)", lesson)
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
