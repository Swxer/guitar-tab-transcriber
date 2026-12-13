export type MelodyInfo = {
  applied: boolean
  confidence: number
  source: "pYIN+Viterbi" | "salience" | "none"
  polyphony_ratio: number
  notes_considered: number
  notes_selected: number
}

export type TabNote = {
  midi: number
  pitch: string
  /** 0 = low E, 5 = high e. */
  string: number
  fret: number
  start: number
  duration: number
  velocity: number
}

export type TempoInfo = {
  bpm: number
  confidence: number
  source: "audio" | "onsets" | "fallback"
  beat_offset: number
}

export type TabDocument = {
  id: string | null
  duration: number
  tuning: string[]
  tempo: TempoInfo
  time_signature: [number, number]
  grid: number
  notes: TabNote[]
  melody: MelodyInfo | null
  warnings: string[]
}
