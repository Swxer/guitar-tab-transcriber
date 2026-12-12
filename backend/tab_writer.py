from __future__ import annotations

import math

from config import BARS_PER_LINE, COLUMN_WIDTH, STEPS_PER_BAR, STRING_LABELS_LOW_TO_HIGH
from models import TabDocument

BAR_WIDTH = STEPS_PER_BAR * COLUMN_WIDTH


def _empty_bar() -> list[list[str]]:
    return [["-"] * BAR_WIDTH for _ in range(6)]


def _bar_is_empty(bar: list[list[str]]) -> bool:
    return all(character == "-" for row in bar for character in row)


def _build_bars(document: TabDocument) -> list[list[list[str]]]:
    grid = max(document.grid, 1e-6)
    step_count = max(1, math.ceil(document.duration / grid) + 1)
    bar_count = max(1, math.ceil(step_count / STEPS_PER_BAR))
    bars = [_empty_bar() for _ in range(bar_count)]

    for note in document.notes:
        step = int(round(note.start / grid))
        bar_index = step // STEPS_PER_BAR
        while bar_index >= len(bars):
            bars.append(_empty_bar())

        bar = bars[bar_index]
        row = 5 - note.string  # row 0 is the high e string
        column = (step % STEPS_PER_BAR) * COLUMN_WIDTH
        padded_fret = str(note.fret).ljust(COLUMN_WIDTH, "-")

        for offset, character in enumerate(padded_fret):
            position = column + offset
            if position < BAR_WIDTH:
                bar[row][position] = character

    # Remove empty bars at the start and end so silence does not dominate the view.
    while len(bars) > 1 and _bar_is_empty(bars[0]):
        bars.pop(0)
    while len(bars) > 1 and _bar_is_empty(bars[-1]):
        bars.pop()

    return bars


def _render_bar_group(bars: list[list[list[str]]]) -> list[str]:
    lines = []
    for row in range(6):
        label = STRING_LABELS_LOW_TO_HIGH[5 - row]
        body = "|".join("".join(bar[row]) for bar in bars)
        lines.append(f"{label} |{body}|")
    return lines


def build_tab_chunks(document: TabDocument) -> list[list[str]]:
    """Render ASCII tablature as chunks of six string lines."""
    bars = _build_bars(document)
    chunks: list[list[str]] = []

    for start in range(0, len(bars), BARS_PER_LINE):
        chunks.append(_render_bar_group(bars[start : start + BARS_PER_LINE]))

    return chunks


def render_ascii(document: TabDocument) -> str:
    return "\n\n".join("\n".join(chunk) for chunk in build_tab_chunks(document))


def create_ascii_tabs(document: TabDocument, output_path: str = "output.txt") -> None:
    with open(output_path, "w", encoding="utf-8") as output_file:
        output_file.write(render_ascii(document))


# Backwards-compatible name used by the API layer.
def build_tab_for_api(document: TabDocument) -> list[list[str]]:
    return build_tab_chunks(document)
