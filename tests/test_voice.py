"""Offline checks of the voice changes: pitch keeps timing, and every mood is known everywhere."""
import sys
from pathlib import Path
import numpy as np
APP = Path(__file__).resolve().parent.parent / "app"
sys.path.insert(0, str(APP))
import main, video

sr = 24000
tone = (0.5 * np.sin(np.linspace(0, 4000, sr * 2))).astype("float32")
for semitones in (-1.2, 0, 2.0):
    out = video.pitch(tone, sr, semitones)
    assert abs(len(out) / sr - 2 / video.TEMPO) < 0.1, (semitones, len(out) / sr)
page = (APP / "scene.html").read_text()
for mood in main.MOODS:
    assert mood in video.FEEL and f"{mood}:{{brow" in page, mood
print("PASS voice")
