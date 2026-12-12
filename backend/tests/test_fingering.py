from fingering import midi_to_pitch_name, select_fingerings
from models import RawNote


def test_midi_to_pitch_name() -> None:
    assert midi_to_pitch_name(40) == "E2"
    assert midi_to_pitch_name(60) == "C4"
    assert midi_to_pitch_name(69) == "A4"
    assert midi_to_pitch_name(88) == "E6"


def test_a4_prefers_the_high_e_string() -> None:
    notes, warnings = select_fingerings([RawNote(start=0.0, end=0.5, midi=69, amplitude=0.8)])

    assert warnings == []
    assert len(notes) == 1
    assert notes[0].pitch == "A4"
    assert notes[0].string == 5
    assert notes[0].fret == 5


def test_simultaneous_notes_use_distinct_strings() -> None:
    notes, _ = select_fingerings(
        [
            RawNote(start=0.0, end=0.5, midi=40, amplitude=0.8),  # E2
            RawNote(start=0.0, end=0.5, midi=59, amplitude=0.8),  # B3
        ]
    )

    assert len(notes) == 2
    assert len({note.string for note in notes}) == 2
    assert {note.pitch for note in notes} == {"E2", "B3"}


def test_open_strings_are_preferred_for_a_scale() -> None:
    notes, _ = select_fingerings(
        [
            RawNote(start=0.0, end=0.4, midi=40, amplitude=0.8),  # E2
            RawNote(start=0.5, end=0.9, midi=45, amplitude=0.8),  # A2
            RawNote(start=1.0, end=1.4, midi=50, amplitude=0.8),  # D3
        ]
    )

    assert [(note.string, note.fret) for note in notes] == [(0, 0), (1, 0), (2, 0)]


def test_unplayable_notes_are_skipped_with_a_warning() -> None:
    notes, warnings = select_fingerings(
        [RawNote(start=0.0, end=0.5, midi=20, amplitude=0.8)]
    )

    assert notes == []
    assert warnings
