from __future__ import annotations

import logging
import math
import statistics
from dataclasses import dataclass
from typing import Sequence

import librosa
import numpy as np

from models import MelodyInfo, RawNote

logger = logging.getLogger(__name__)

ONSET_TOLERANCE = 0.06
MAX_CANDIDATES = 6
REST_EMISSION = 0.4
VOICED_PROB_THRESHOLD = 0.3
MIN_F0_MIDI = 24
MAX_F0_MIDI = 108


@dataclass(frozen=True)
class F0Track:
    times: np.ndarray
    frequencies: np.ndarray
    voiced: np.ndarray


def extract_f0(
    audio_path: str,
    notes: Sequence[RawNote] | None = None,
    sr: int = 22050,
    hop_length: int = 512,
) -> F0Track | None:
    """Estimate the predominant pitch contour with pYIN.

    The search range is widened a little beyond the detected notes so octave
    shifts and quiet fundamentals are still tracked. pYIN is CPU-only and is
    deliberately treated as optional: if it fails, melody selection falls back
    to salience ranking.
    """
    try:
        y, sr = librosa.load(audio_path, sr=sr, mono=True)
        if y.size == 0:
            return None

        if notes:
            min_midi = max(MIN_F0_MIDI, min(note.midi for note in notes) - 12)
            max_midi = min(MAX_F0_MIDI, max(note.midi for note in notes) + 12)
        else:
            min_midi, max_midi = 36, 96
        if max_midi <= min_midi:
            max_midi = min_midi + 12

        f0, voiced_flag, voiced_prob = librosa.pyin(
            y,
            fmin=float(librosa.midi_to_hz(min_midi)),
            fmax=float(librosa.midi_to_hz(max_midi)),
            sr=sr,
            frame_length=2048,
            hop_length=hop_length,
        )
        times = librosa.times_like(f0, sr=sr, hop_length=hop_length)
        voiced = np.logical_and(voiced_flag, voiced_prob >= VOICED_PROB_THRESHOLD)

        return F0Track(
            times=times,
            frequencies=np.nan_to_num(f0, nan=0.0),
            voiced=voiced,
        )
    except Exception:
        logger.debug("pYIN melody extraction failed", exc_info=True)
        return None


def select_melody(
    notes: Sequence[RawNote],
    f0_track: F0Track | None = None,
) -> tuple[list[RawNote], MelodyInfo]:
    """Pick a monophonic lead line with a salience/f0-guided Viterbi pass."""
    if not notes:
        return [], MelodyInfo(
            applied=True,
            confidence=0.0,
            source="pYIN+Viterbi" if f0_track is not None else "salience",
        )

    groups = _group_by_onset(notes)
    polyphony_ratio = sum(1 for group in groups if len(group) > 1) / len(groups)
    max_amplitude = max((note.amplitude for note in notes), default=0.0)

    candidate_sets: list[list[tuple[float, RawNote]]] = []
    for group in groups:
        scored = [
            (_note_score(note, f0_track, max_amplitude), note) for note in group
        ]
        scored.sort(key=lambda item: item[0], reverse=True)
        candidate_sets.append(scored[:MAX_CANDIDATES])

    costs: list[list[float]] = []
    backrefs: list[list[int]] = []

    for index, scored in enumerate(candidate_sets):
        states = [None] + [note for _, note in scored]
        emissions = [REST_EMISSION] + [-score for score, _ in scored]

        if index == 0:
            costs.append(emissions)
            backrefs.append([-1] * len(states))
            continue

        previous_states = [None] + [note for _, note in candidate_sets[index - 1]]
        previous_costs = costs[index - 1]
        group_costs: list[float] = []
        group_backrefs: list[int] = []

        for state_index, current in enumerate(states):
            best_cost = float("inf")
            best_previous = -1
            for previous_index, previous in enumerate(previous_states):
                candidate = previous_costs[previous_index] + _transition_cost(
                    previous, current
                )
                if candidate < best_cost:
                    best_cost = candidate
                    best_previous = previous_index

            group_costs.append(emissions[state_index] + best_cost)
            group_backrefs.append(best_previous)

        costs.append(group_costs)
        backrefs.append(group_backrefs)

    chosen_index = min(range(len(costs[-1])), key=lambda item: costs[-1][item])
    chosen: list[RawNote | None] = []
    for index in range(len(candidate_sets) - 1, -1, -1):
        states = [None] + [note for _, note in candidate_sets[index]]
        chosen.append(states[chosen_index])
        chosen_index = backrefs[index][chosen_index]
    chosen.reverse()

    selected = [note for note in chosen if note is not None]
    if not selected:
        selected = [scored[0][1] for scored in candidate_sets]

    deduped: dict[tuple[float, int], RawNote] = {}
    for note in selected:
        deduped.setdefault((round(note.start, 3), note.midi), note)
    selected = sorted(deduped.values(), key=lambda note: (note.start, note.midi))

    confidence = _melody_confidence(selected, groups, f0_track, polyphony_ratio)
    source = "pYIN+Viterbi" if f0_track is not None else "salience"

    return selected, MelodyInfo(
        applied=True,
        confidence=round(confidence, 3),
        source=source,
        polyphony_ratio=round(polyphony_ratio, 3),
        notes_considered=len(notes),
        notes_selected=len(selected),
    )


def _group_by_onset(
    notes: Sequence[RawNote],
    tolerance: float = ONSET_TOLERANCE,
) -> list[list[RawNote]]:
    groups: list[list[RawNote]] = []

    for note in sorted(notes, key=lambda item: (item.start, item.midi)):
        if groups and abs(note.start - groups[-1][0].start) <= tolerance:
            groups[-1].append(note)
        else:
            groups.append([note])

    cleaned: list[list[RawNote]] = []
    for group in groups:
        loudest_by_pitch: dict[int, RawNote] = {}
        for note in group:
            existing = loudest_by_pitch.get(note.midi)
            if existing is None or note.amplitude > existing.amplitude:
                loudest_by_pitch[note.midi] = note
        cleaned.append(list(loudest_by_pitch.values()))

    return cleaned


def _midi_to_hz(midi: int) -> float:
    return 440.0 * 2.0 ** ((midi - 69) / 12.0)


def _f0_at(track: F0Track | None, time: float) -> tuple[float, bool]:
    if track is None or len(track.times) == 0:
        return 0.0, False

    index = int(np.searchsorted(track.times, time))
    index = min(max(index, 0), len(track.times) - 1)
    if index > 0 and abs(track.times[index - 1] - time) < abs(track.times[index] - time):
        index -= 1

    frequency = float(track.frequencies[index])
    voiced = bool(track.voiced[index]) and frequency > 0.0
    return frequency, voiced


def _f0_agreement(midi: int, frequency: float) -> float:
    if frequency <= 0.0:
        return 0.0

    ratio = _midi_to_hz(midi) / frequency
    if ratio <= 0.0:
        return 0.0

    octaves = abs(math.log2(ratio))
    semitones = abs(12.0 * math.log2(ratio))
    folded = semitones % 12.0
    agreement = max(0.0, 1.0 - folded / 2.0)

    # Prefer the tracked octave, but do not discard a plausible octave error.
    if octaves > 0.75:
        agreement *= 0.7

    return agreement


def _note_score(note: RawNote, track: F0Track | None, max_amplitude: float) -> float:
    agreement = 0.0
    if track is not None:
        frequency, voiced = _f0_at(track, note.start)
        if voiced:
            agreement = _f0_agreement(note.midi, frequency)

    salience = min(note.amplitude / max_amplitude, 1.0) if max_amplitude > 0 else 0.0
    duration = min(note.duration / 0.5, 1.0)
    return 2.0 * agreement + 1.0 * salience + 0.2 * duration


def _transition_cost(previous: RawNote | None, current: RawNote | None) -> float:
    if previous is None and current is None:
        return 0.0
    if previous is None:
        return 0.3
    if current is None:
        return 0.6

    jump = abs(current.midi - previous.midi)
    cost = min(jump, 12) * 0.12
    if jump > 12:
        cost += 0.6

    if current.start < previous.end:
        cost += 0.5

    gap = max(0.0, current.start - previous.end)
    cost += min(gap, 1.0) * 0.15
    return cost


def _melody_confidence(
    selected: Sequence[RawNote],
    groups: Sequence[Sequence[RawNote]],
    track: F0Track | None,
    polyphony_ratio: float,
) -> float:
    if not selected:
        return 0.0
    if track is None:
        return 0.25

    agreements: list[float] = []
    voiced_count = 0
    for note in selected:
        frequency, voiced = _f0_at(track, note.start)
        if voiced:
            voiced_count += 1
            agreements.append(_f0_agreement(note.midi, frequency))

    average_agreement = sum(agreements) / len(agreements) if agreements else 0.0
    voiced_ratio = voiced_count / len(selected)

    if len(selected) > 1:
        jumps = [
            abs(later.midi - earlier.midi)
            for earlier, later in zip(selected, selected[1:])
        ]
        continuity = 1.0 - min(statistics.median(jumps) / 12.0, 1.0)
    else:
        continuity = 1.0

    coverage = min(len(selected) / max(len(groups), 1), 1.0)
    confidence = (
        0.45 * average_agreement
        + 0.20 * voiced_ratio
        + 0.20 * continuity
        + 0.15 * coverage
    )
    confidence *= 1.0 - 0.3 * polyphony_ratio

    return max(0.0, min(1.0, confidence))
