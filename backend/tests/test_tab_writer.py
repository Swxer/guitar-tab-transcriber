from models import TabDocument, TabNote, TempoInfo
from tab_writer import build_tab_for_api, render_ascii


def make_document() -> TabDocument:
    return TabDocument(
        duration=1.0,
        tuning=["E2", "A2", "D3", "G3", "B3", "E4"],
        tempo=TempoInfo(bpm=120.0, confidence=0.9, source="audio"),
        grid=0.125,
        notes=[
            TabNote(
                midi=67,
                pitch="G4",
                string=5,
                fret=3,
                start=0.0,
                duration=0.125,
                velocity=0.8,
            )
        ],
    )


def test_tab_has_six_strings_and_a_fret_number() -> None:
    chunks = build_tab_for_api(make_document())

    assert len(chunks) == 1
    assert len(chunks[0]) == 6
    assert chunks[0][0].startswith("e |")
    assert chunks[0][5].startswith("E |")
    assert "3" in chunks[0][0]
    assert chunks[0][0].endswith("|")


def test_tab_is_split_into_bar_lines() -> None:
    document = make_document()
    document.duration = 6.0
    document.notes = [
        TabNote(
            midi=67,
            pitch="G4",
            string=5,
            fret=3,
            start=0.0,
            duration=0.125,
            velocity=0.8,
        ),
        TabNote(
            midi=64,
            pitch="E4",
            string=5,
            fret=0,
            start=5.0,
            duration=0.125,
            velocity=0.8,
        ),
    ]

    chunks = build_tab_for_api(document)

    assert len(chunks) == 2
    assert all(len(chunk) == 6 for chunk in chunks)
    assert "3" in render_ascii(document)


def test_empty_edge_bars_are_trimmed() -> None:
    document = make_document()
    document.duration = 6.0
    document.notes = [
        TabNote(
            midi=67,
            pitch="G4",
            string=5,
            fret=3,
            start=4.0,
            duration=0.125,
            velocity=0.8,
        )
    ]

    chunks = build_tab_for_api(document)

    assert len(chunks) == 1
    assert chunks[0][0].startswith("e |3-")
