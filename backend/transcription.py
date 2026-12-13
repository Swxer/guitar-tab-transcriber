from __future__ import annotations

from dataclasses import replace
from typing import Iterable, Sequence

from config import (
    HARMONIC_AMPLITUDE_RATIO,
    HARMONIC_INTERVALS,
    HARMONIC_TIME_WINDOW,
    MAX_MIDI,
    MIN_AMPLITUDE,
    MIN_DURATION,
    MIN_MIDI,
)
from models import RawNote


def to_raw_notes(note_events: Iterable[Sequence[object]]) -> list[RawNote]:
    notes: list[RawNote] = []
    for event in note_events:
        if len(event) < 4:
            continue
        notes.append(
            RawNote(
                start=float(event[0]),
                end=float(event[1]),
                midi=int(round(float(event[2]))),
                amplitude=float(event[3]),
            )
        )
    return notes


def filter_harmonics(
    notes: Sequence[RawNote],
    time_window: float = HARMONIC_TIME_WINDOW,
    amplitude_ratio: float = HARMONIC_AMPLITUDE_RATIO,
) -> list[RawNote]:
    """Remove quiet overtones that duplicate a louder fundamental.

    Intervals are the first overtones of the harmonic series (12, 19, 24,
    28, 31 semitones). A perfect fifth (7 semitones) is deliberately kept
    because it is a real musical interval, not an overtone of the lower note.

    The check is overlap-based: a quiet octave that begins while a louder
    lower note is still ringing is almost always a harmonic, even if it does
    not start at exactly the same instant.
    """
    ordered = sorted(notes, key=lambda note: note.start)
    kept: list[RawNote] = []

    for note in ordered:
        is_harmonic = False

        for other in ordered:
            if other is note or other.midi >= note.midi:
                continue
            if note.midi - other.midi not in HARMONIC_INTERVALS:
                continue
            if other.amplitude <= note.amplitude * amplitude_ratio:
                continue

            # The overtone must begin during (or just before) the fundamental.
            if other.start - time_window <= note.start <= other.end + time_window:
                is_harmonic = True
                break

        if not is_harmonic:
            kept.append(note)

    return kept


def is_valid_event(note: RawNote) -> bool:
    return note.amplitude >= MIN_AMPLITUDE and note.duration >= MIN_DURATION


def is_in_guitar_range(note: RawNote) -> bool:
    return MIN_MIDI <= note.midi <= MAX_MIDI


def _dedupe_notes(notes: Sequence[RawNote]) -> list[RawNote]:
    loudest: dict[tuple[float, int], RawNote] = {}
    for note in notes:
        key = (round(note.start, 2), note.midi)
        existing = loudest.get(key)
        if existing is None or note.amplitude > existing.amplitude:
            loudest[key] = note

    return sorted(loudest.values(), key=lambda note: (note.start, note.midi))


def prepare_source_notes(note_events: Iterable[Sequence[object]]) -> list[RawNote]:
    """Clean Basic Pitch events before melody selection.

    Guitar range and octave shift are applied later so a melody that is too
    high can still be shifted down into a playable range.
    """
    notes = filter_harmonics(to_raw_notes(note_events))
    return _dedupe_notes([note for note in notes if is_valid_event(note)])


def apply_octave_shift_and_range(
    notes: Sequence[RawNote],
    octave_shift_semitones: int,
) -> list[RawNote]:
    shifted = [
        replace(note, midi=note.midi + octave_shift_semitones) for note in notes
    ]
    return _dedupe_notes([note for note in shifted if is_in_guitar_range(note)])


def prepare_notes(
    note_events: Iterable[Sequence[object]],
    octave_shift_semitones: int,
) -> list[RawNote]:
    """Backwards-compatible path: clean, shift, and range-filter in one call."""
    return apply_octave_shift_and_range(
        prepare_source_notes(note_events),
        octave_shift_semitones,
    )
