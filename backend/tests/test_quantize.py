from models import RawNote
from quantize import estimate_tempo_from_notes, quantize_notes


def test_quantize_snaps_start_and_duration() -> None:
    notes, grid = quantize_notes(
        [RawNote(start=0.13, end=0.33, midi=60, amplitude=0.8)],
        bpm=120.0,
    )

    assert grid == 0.125
    assert notes[0].start == 0.125
    assert round(notes[0].duration, 3) == 0.25
    assert notes[0].end == 0.375


def test_tempo_fallback_uses_note_onsets() -> None:
    tempo = estimate_tempo_from_notes(
        [
            (0.0, 0.4, 60, 0.8),
            (0.5, 0.9, 62, 0.8),
            (1.0, 1.4, 64, 0.8),
        ]
    )

    assert tempo.bpm == 120.0
    assert tempo.source == "onsets"
    assert tempo.confidence > 0


def test_tempo_fallback_without_enough_notes() -> None:
    tempo = estimate_tempo_from_notes([(0.0, 0.4, 60, 0.8)])

    assert tempo.source == "fallback"
    assert tempo.confidence == 0.0
