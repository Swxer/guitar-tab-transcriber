"""Compile librosa/numba kernels during the Docker build.

The first real transcription otherwise pays several tens of seconds of numba
JIT compilation on a cold Cloud Run instance. Baking the cache into the image
moves that cost to the build.
"""

import os

import librosa
import numpy as np

os.makedirs(os.environ.get("NUMBA_CACHE_DIR", ".numba_cache"), exist_ok=True)

sr = 22050
time = np.arange(sr, dtype=np.float32) / sr
y = (0.1 * np.sin(2.0 * np.pi * 440.0 * time)).astype(np.float32)

librosa.beat.beat_track(y=y, sr=sr)
librosa.pyin(
    y,
    fmin=80.0,
    fmax=1000.0,
    sr=sr,
    frame_length=2048,
    hop_length=512,
)
