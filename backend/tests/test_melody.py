import numpy as np

from melody import F0Track, select_melody
from models import RawNote


def test_melody_follows_the_predominant_pitch_over_accompaniment() -> None:
    notes = [
        RawNote(start=0.0, end=0.4, midi=48, amplitude=0.9),  # C3 accompaniment
        RawNote(start=0.0, end=0.4, midi=72, amplitude=0.6),  # C5 melody
        RawNote(start=0.5, end=0.9, midi=50, amplitude=0.9),  # D3 accompaniment
        RawNote(start=0.5, end=0.9, midi=74, amplitude=0.6),  # D5 melody
    ]
    f0 = F0Track(
        times=np.array([0.0, 0.5]),
        frequencies=np.array([523.25, 587.33]),  # C5, D5
        voiced=np.array([True, True]),
    )

    selected, info = select_melody(notes, f0)

    assert [note.midi for note in selected] == [72, 74]
    assert info.applied is True
    assert info.source == "pYIN+Viterbi"
    assert info.polyphony_ratio == 1.0
    assert info.notes_considered == 4
    assert info.notes_selected == 2
    assert info.confidence > 0.5


def test_salience_fallback_returns_a_low_confidence_melody() -> None:
    notes = [
        RawNote(start=0.0, end=0.4, midi=48, amplitude=0.9),
        RawNote(start=0.0, end=0.4, midi=72, amplitude=0.6),
        RawNote(start=0.5, end=0.9, midi=50, amplitude=0.9),
        RawNote(start=0.5, end=0.9, midi=74, amplitude=0.6),
    ]

    selected, info = select_melody(notes, None)

    assert len(selected) == 2
    assert info.source == "salience"
    assert info.confidence == 0.25


def test_empty_input_is_safe() -> None:
    selected, info = select_melody([], None)

    assert selected == []
    assert info.notes_considered == 0
    assert info.notes_selected == 0
