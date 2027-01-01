"""Offline check that one long recording is cut back into its lines."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import video

sr = 24000
tone = lambda s: (0.5 * np.sin(np.linspace(0, 2000 * s, int(sr * s)))).astype("float32")
hush = lambda s: np.zeros(int(sr * s), dtype="float32")
audio = np.concatenate([tone(2), hush(0.3), tone(2), hush(1), tone(3), hush(1), tone(2)])
scenes = [{"say": "x" * 60}, {"say": "x" * 45}, {"say": "x" * 30}]
video.split_turns(audio, sr, scenes)
assert 4.4 < scenes[0]["end"] < 5.4 and 8.4 < scenes[1]["end"] < 9.4, scenes
print("PASS voice split")
