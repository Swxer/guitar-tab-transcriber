export type MelodyInfo = {
  applied: boolean
  confidence: number
  source: "pYIN+Viterbi" | "salience" | "none"
  polyphony_ratio: number
  notes_considered: number
  notes_selected: number
}
