from __future__ import annotations

import logging
import statistics
from dataclasses import replace
from typing import Iterable, Sequence

import librosa
import numpy as np

from config import (
    DEFAULT_BPM,
    GRID_DIVISIONS,
    MAX_BPM,
    MIN_BPM,
)
from models import RawNote, TempoInfo

logger = logging.getLogger(__name__)


def _event_start(event: object) -> float:
    if isinstance(event, RawNote):
        return float(event.start)
    return float(event[0])  # type: ignore[index]


def estimate_tempo(audio_path: str, note_events: Iterable[object] = ()) -> TempoInfo:
    """Estimate tempo from the audio, falling back to note onsets."""
    try:
        y, sr = librosa.load(audio_path, sr=22050, mono=True)
        if y.size == 0:
            raise ValueError("empty audio")
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        bpm = float(np.atleast_1d(tempo)[0])
        if not MIN_BPM <= bpm <= MAX_BPM:
            raise ValueError(f"implausible tempo: {bpm}")
        beat_times = librosa.frames_to_time(beat_frames, sr=sr)
        beat_offset = float(beat_times[0]) if len(beat_times) else 0.0
        return TempoInfo(
            bpm=round(bpm, 2),
            confidence=round(_beat_confidence(beat_times), 2),
            source="audio",
            beat_offset=round(max(0.0, beat_offset), 3),
        )
    except Exception:
        logger.debug("Audio tempo estimate failed; using note onsets", exc_info=True)
        return estimate_tempo_from_notes(note_events)


def _beat_confidence(beat_times: Iterable[float]) -> float:
    times = np.asarray(list(beat_times), dtype=float)
    if len(times) < 3:
        return 0.2
    intervals = np.diff(times)
    mean = float(intervals.mean())
    if mean <= 0:
        return 0.0
    cv = float(intervals.std() / mean)
    return max(0.0, min(1.0, 1.0 - cv))


def estimate_tempo_from_notes(note_events: Iterable[object]) -> TempoInfo:
    """Cheap fallback for when the audio cannot be decoded."""
    starts = sorted({round(_event_start(event), 3) for event in note_events})
    intervals = [
        later - earlier
        for earlier, later in zip(starts, starts[1:])
        if 0.15 <= later - earlier <= 2.0
    ]
    if not intervals:
        return TempoInfo(bpm=DEFAULT_BPM, confidence=0.0, source="fallback")

    bpm = 60.0 / statistics.median(intervals)
    while bpm < MIN_BPM:
        bpm *= 2
    while bpm > MAX_BPM:
        bpm /= 2

    return TempoInfo(bpm=round(bpm, 2), confidence=0.2, source="onsets")


def quantize_notes(
    notes: Sequence[RawNote],
    bpm: float,
    divisions: int = GRID_DIVISIONS,
) -> tuple[list[RawNote], float]:
    """Snap note starts and durations to a sixteenth-note grid."""
    grid = 60.0 / max(bpm, 1.0) / divisions
    quantized: list[RawNote] = []

    for note in notes:
        start = max(0.0, round(note.start / grid) * grid)
        duration = max(grid, round(note.duration / grid) * grid)
        quantized.append(
            replace(
                note,
                start=round(start, 4),
                end=round(start + duration, 4),
            )
        )

    return quantized, round(grid, 6)
