from models import RawNote
from transcription import (
    apply_octave_shift_and_range,
    filter_harmonics,
    prepare_notes,
    prepare_source_notes,
)


def test_harmonic_filter_keeps_fifths_and_removes_octaves() -> None:
    notes = [
        RawNote(start=0.0, end=0.5, midi=40, amplitude=0.8),   # E2 fundamental
        RawNote(start=0.01, end=0.5, midi=52, amplitude=0.3),  # E3 overtone
        RawNote(start=0.01, end=0.5, midi=47, amplitude=0.3),  # B2 fifth
    ]

    kept = filter_harmonics(notes)

    assert {note.midi for note in kept} == {40, 47}


def test_harmonic_filter_removes_a_late_overlap_overtone() -> None:
    notes = [
        RawNote(start=0.0, end=1.0, midi=60, amplitude=0.8),   # C4
        RawNote(start=0.3, end=0.5, midi=84, amplitude=0.3),   # C6, while C4 rings
    ]

    kept = filter_harmonics(notes)

    assert [note.midi for note in kept] == [60]


def test_source_notes_keep_high_pitches_until_after_the_shift() -> None:
    events = [(0.0, 0.5, 100, 0.8)]

    source = prepare_source_notes(events)
    shifted_down = apply_octave_shift_and_range(source, octave_shift_semitones=-12)

    assert [note.midi for note in source] == [100]
    assert [note.midi for note in shifted_down] == [88]


def test_octave_shift_is_applied_before_range_filtering() -> None:
    events = [
        (0.0, 0.5, 40, 0.8),
        (1.0, 1.5, 100, 0.8),
    ]

    unshifted = prepare_notes(events, octave_shift_semitones=0)
    shifted_down = prepare_notes(events, octave_shift_semitones=-12)

    assert [note.midi for note in unshifted] == [40]
    assert [note.midi for note in shifted_down] == [88]
