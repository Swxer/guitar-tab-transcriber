import type { TabDocument, TabNote } from "../types"

const DURATION_BY_STEPS = [
  { steps: 16, value: "1" },
  { steps: 8, value: "2" },
  { steps: 4, value: "4" },
  { steps: 2, value: "8" },
  { steps: 1, value: "16" },
] as const

function durationValueForSteps(steps: number): string {
  if (steps >= 16) return "1"
  if (steps >= 8) return "2"
  if (steps >= 4) return "4"
  if (steps >= 2) return "8"
  return "16"
}

function stepsForDuration(value: string): number {
  switch (value) {
    case "1":
      return 16
    case "2":
      return 8
    case "4":
      return 4
    case "8":
      return 2
    default:
      return 1
  }
}

function restTokens(steps: number): string[] {
  let remaining = Math.max(0, Math.round(steps))
  const tokens: string[] = []

  for (const { steps: size, value } of DURATION_BY_STEPS) {
    while (remaining >= size) {
      tokens.push(`r.${value}`)
      remaining -= size
    }
  }

  return tokens
}

function durationSteps(note: TabNote, grid: number): number {
  return Math.max(1, Math.round(note.duration / grid))
}

function noteToken(note: TabNote): string {
  // alphaTab counts strings from the highest-pitched string (1) down.
  return `${note.fret}.${6 - note.string}`
}

export function toAlphaTex(document: TabDocument): string {
  const [beats, beatUnit] = document.time_signature
  const stepsPerBar = Math.max(1, Math.round(beats * (16 / beatUnit)))
  const grid = Math.max(document.grid, 1e-6)
  const tuningHighToLow = [...document.tuning].reverse()
  const tuningLabel = document.tuning
    .map((note, index) => {
      const letter = note.replace(/\d+$/, '')
      return index === document.tuning.length - 1 ? letter.toLowerCase() : letter
    })
    .join('')
  const tuningDisplayLabel =
    tuningLabel === 'EADGBe' ? 'Standard Tuning (EADGBe)' : tuningLabel

  const playableNotes = document.notes.filter(
    (note) => note.string >= 0 && note.string <= 5 && note.fret >= 0,
  )

  const notesByStep = new Map<number, TabNote[]>()
  for (const note of playableNotes) {
    const step = Math.max(0, Math.round(note.start / grid))
    const notes = notesByStep.get(step) ?? []
    notes.push(note)
    notesByStep.set(step, notes)
  }

  const firstStep = playableNotes.length
    ? Math.min(...playableNotes.map((note) => Math.max(0, Math.round(note.start / grid))))
    : 0
  const lastStep = playableNotes.length
    ? Math.max(
        ...playableNotes.map(
          (note) =>
            Math.max(0, Math.round(note.start / grid)) + durationSteps(note, grid),
        ),
      )
    : stepsPerBar

  const firstBar = Math.floor(firstStep / stepsPerBar)
  const lastBar = Math.floor(Math.max(firstStep, lastStep - 1) / stepsPerBar)
  const bars: string[] = []
  let lastBarWithNotes = firstBar

  for (let bar = firstBar; bar <= lastBar; bar += 1) {
    const barStart = bar * stepsPerBar
    const barEnd = barStart + stepsPerBar
    const tokens: string[] = []
    let step = barStart

    while (step < barEnd) {
      const notesAtStep = notesByStep.get(step)

      if (notesAtStep && notesAtStep.length > 0) {
        let nextOnset = barEnd
        for (let candidate = step + 1; candidate < barEnd; candidate += 1) {
          if (notesByStep.has(candidate)) {
            nextOnset = candidate
            break
          }
        }

        const maxDuration = Math.max(
          ...notesAtStep.map((note) => durationSteps(note, grid)),
        )
        const available = Math.min(maxDuration, nextOnset - step, barEnd - step)
        const durationValue = durationValueForSteps(available)
        const advance = stepsForDuration(durationValue)
        const content =
          notesAtStep.length === 1
            ? noteToken(notesAtStep[0])
            : `(${notesAtStep.map(noteToken).join(" ")})`

        tokens.push(`${content}.${durationValue}`)
        step += advance
        continue
      }

      let nextOnset = barEnd
      for (let candidate = step + 1; candidate < barEnd; candidate += 1) {
        if (notesByStep.has(candidate)) {
          nextOnset = candidate
          break
        }
      }

      tokens.push(...restTokens(nextOnset - step))
      step = nextOnset
    }

    if (tokens.some((token) => !token.startsWith('r.'))) {
      lastBarWithNotes = bar
    }
    bars.push(`${tokens.join(" ")} |`)
  }

  if (bars.length === 0) {
    bars.push(`r.1 |`)
  } else {
    bars.length = Math.max(1, lastBarWithNotes - firstBar + 1)
  }

  const header = [
    `\\tempo ${Math.max(20, Math.round(document.tempo.bpm || 120))}`,
    tuningHighToLow.length === 6
      ? `\\tuning (${tuningHighToLow.join(" ")}) { label "${tuningDisplayLabel}" }`
      : null,
    `\\ts (${beats} ${beatUnit})`,
  ].filter((line): line is string => line !== null)

  const barLines: string[] = []
  for (let index = 0; index < bars.length; index += 4) {
    barLines.push(bars.slice(index, index + 4).join(" "))
  }

  return [...header, ...barLines].join("\n")
}
