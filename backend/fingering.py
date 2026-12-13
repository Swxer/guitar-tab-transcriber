from __future__ import annotations

from dataclasses import dataclass
from itertools import permutations
from typing import Sequence

from config import MAX_FRET, OPEN_STRING_MIDI
from models import RawNote, TabNote

MAX_COMBINATIONS = 128
GROUP_TOLERANCE = 0.05
MAX_NOTES_PER_GROUP = 4

PITCH_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


@dataclass(frozen=True)
class Fingering:
    string: int
    fret: int


def midi_to_pitch_name(midi: int) -> str:
    return f"{PITCH_NAMES[midi % 12]}{midi // 12 - 1}"


def candidates_for_midi(midi: int) -> list[Fingering]:
    candidates = []
    for string, open_midi in enumerate(OPEN_STRING_MIDI):
        fret = midi - open_midi
        if 0 <= fret <= MAX_FRET:
            candidates.append(Fingering(string=string, fret=fret))
    return candidates


def group_notes(notes: Sequence[RawNote]) -> list[list[RawNote]]:
    """Group notes that start close together and remove duplicate pitches."""
    groups: list[list[RawNote]] = []

    for note in sorted(notes, key=lambda item: (item.start, item.midi)):
        if groups and abs(note.start - groups[-1][0].start) <= GROUP_TOLERANCE:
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


def _group_combinations(
    group: Sequence[RawNote],
) -> list[tuple[tuple[RawNote, Fingering], ...]]:
    notes = sorted(group, key=lambda note: note.midi)
    candidates = [candidates_for_midi(note.midi) for note in notes]

    # Drop pitches that the guitar cannot play.
    playable: list[RawNote] = []
    playable_candidates: list[list[Fingering]] = []
    for note, options in zip(notes, candidates):
        if options:
            playable.append(note)
            playable_candidates.append(options)

    if not playable:
        return []
    if len(playable) > MAX_NOTES_PER_GROUP:
        playable = playable[:MAX_NOTES_PER_GROUP]
        playable_candidates = playable_candidates[:MAX_NOTES_PER_GROUP]

    if len(playable) == 1:
        return [((playable[0], fingering),) for fingering in playable_candidates[0]]

    combinations: list[tuple[tuple[RawNote, Fingering], ...]] = []
    for strings in permutations(range(6), len(playable)):
        combination: list[tuple[RawNote, Fingering]] = []
        for note, string in zip(playable, strings):
            fret = note.midi - OPEN_STRING_MIDI[string]
            if 0 <= fret <= MAX_FRET:
                combination.append((note, Fingering(string=string, fret=fret)))
        if len(combination) == len(playable):
            combinations.append(tuple(combination))
        if len(combinations) >= MAX_COMBINATIONS:
            break

    return combinations


def _emission_cost(combination: Sequence[tuple[RawNote, Fingering]]) -> float:
    cost = 0.0
    for _, fingering in combination:
        cost += fingering.fret * 0.08
        if fingering.fret == 0:
            cost -= 0.2
        if fingering.fret > 12:
            cost += (fingering.fret - 12) * 0.1
    return cost


def _transition_cost(
    previous: Sequence[tuple[RawNote, Fingering]],
    current: Sequence[tuple[RawNote, Fingering]],
) -> float:
    if not previous:
        return 0.0

    cost = 0.0
    for note, fingering in current:
        cost += min(
            abs(fingering.fret - prev_fingering.fret)
            + 0.6 * abs(fingering.string - prev_fingering.string)
            for _, prev_fingering in previous
        )

        # A string cannot ring two notes at the same time.
        for prev_note, prev_fingering in previous:
            if (
                prev_fingering.string == fingering.string
                and prev_note.start + prev_note.duration > note.start
            ):
                cost += 8.0

    previous_center = sum(f.fret for _, f in previous) / len(previous)
    current_center = sum(f.fret for _, f in current) / len(current)
    cost += abs(current_center - previous_center) * 0.5
    return cost


def select_fingerings(notes: Sequence[RawNote]) -> tuple[list[TabNote], list[str]]:
    """Choose a playable fingering sequence with Viterbi dynamic programming."""
    groups = group_notes(notes)
    prepared: list[list[tuple[tuple[RawNote, Fingering], ...]]] = []

    for group in groups:
        combinations = _group_combinations(group)
        if combinations:
            prepared.append(combinations)

    if not prepared:
        return [], ["No playable notes were found on the guitar fretboard."]

    costs: list[list[float]] = []
    backrefs: list[list[int]] = []

    for index, combinations in enumerate(prepared):
        if index == 0:
            costs.append([_emission_cost(combination) for combination in combinations])
            backrefs.append([-1] * len(combinations))
            continue

        group_costs: list[float] = []
        group_backrefs: list[int] = []
        for combination in combinations:
            best_cost = float("inf")
            best_index = -1
            for previous_index, previous in enumerate(prepared[index - 1]):
                candidate = costs[index - 1][previous_index] + _transition_cost(
                    previous, combination
                )
                if candidate < best_cost:
                    best_cost = candidate
                    best_index = previous_index
            group_costs.append(_emission_cost(combination) + best_cost)
            group_backrefs.append(best_index)

        costs.append(group_costs)
        backrefs.append(group_backrefs)

    chosen_index = min(range(len(costs[-1])), key=lambda item: costs[-1][item])
    chosen: list[tuple[tuple[RawNote, Fingering], ...]] = []
    for index in range(len(prepared) - 1, -1, -1):
        chosen.append(prepared[index][chosen_index])
        chosen_index = backrefs[index][chosen_index]
    chosen.reverse()

    tab_notes: list[TabNote] = []
    seen: set[tuple[float, int, int]] = set()
    for combination in chosen:
        for note, fingering in combination:
            key = (round(note.start, 3), note.midi, fingering.string)
            if key in seen:
                continue
            seen.add(key)
            tab_notes.append(
                TabNote(
                    midi=note.midi,
                    pitch=midi_to_pitch_name(note.midi),
                    string=fingering.string,
                    fret=fingering.fret,
                    start=round(note.start, 4),
                    duration=round(max(note.duration, 0.01), 4),
                    velocity=round(min(max(note.amplitude, 0.0), 1.0), 3),
                )
            )

    tab_notes.sort(key=lambda note: (note.start, note.string))

    warnings: list[str] = []
    if len(tab_notes) < len(notes):
        skipped = len(notes) - len(tab_notes)
        warnings.append(
            f"{skipped} note(s) were outside the playable guitar range or could not be fingered."
        )

    return tab_notes, warnings
