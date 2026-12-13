from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field


@dataclass(frozen=True)
class RawNote:
    """A note event produced by Basic Pitch, before tab mapping."""

    start: float
    end: float
    midi: int
    amplitude: float

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


class TempoInfo(BaseModel):
    bpm: float = Field(gt=0)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    source: Literal["audio", "onsets", "fallback"] = "fallback"
    beat_offset: float = Field(default=0.0, ge=0.0)


class TabNote(BaseModel):
    midi: int = Field(ge=0, le=127)
    pitch: str
    string: int = Field(ge=0, le=5, description="0 = low E, 5 = high e")
    fret: int = Field(ge=0, le=24)
    start: float = Field(ge=0.0)
    duration: float = Field(gt=0.0)
    velocity: float = Field(default=0.0, ge=0.0, le=1.0)


class MelodyInfo(BaseModel):
    applied: bool = False
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    source: Literal["pYIN+Viterbi", "salience", "none"] = "none"
    polyphony_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    notes_considered: int = Field(default=0, ge=0)
    notes_selected: int = Field(default=0, ge=0)


class TabDocument(BaseModel):
    """The structured source of truth for rendering, playback, and analysis."""

    id: str | None = None
    duration: float = Field(ge=0.0)
    tuning: list[str]
    tempo: TempoInfo
    time_signature: tuple[int, int] = (4, 4)
    grid: float = Field(gt=0.0, description="Seconds per sixteenth note")
    notes: list[TabNote] = Field(default_factory=list)
    melody: MelodyInfo | None = None
    warnings: list[str] = Field(default_factory=list)
