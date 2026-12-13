import {
  AlphaTabApi,
  LayoutMode,
  PlayerMode,
  PlayerOutputMode,
  ScrollMode,
  StaveProfile,
  synth,
} from '@coderline/alphatab'
import { useEffect, useMemo, useRef, useState } from 'react'
import { toAlphaTex } from '../lib/alphaTex'
import type { TabDocument } from '../types'
import TabDisplay from './TabDisplay'

type Props = {
  document: TabDocument
  asciiTab: string[][]
}

function AlphaTabView({ document, asciiTab }: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const playheadRef = useRef<HTMLDivElement>(null)
  const apiRef = useRef<AlphaTabApi | null>(null)
  const playheadAnimationRef = useRef<number | null>(null)
  const playheadStateRef = useRef({ tick: 0, at: 0, msPerTick: 0 })
  const [ready, setReady] = useState(false)
  const [rendered, setRendered] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(1)
  const [volume, setVolume] = useState(1)
  const volumeRef = useRef(volume)
  const speedRef = useRef(speed)
  const [error, setError] = useState<string | null>(null)

  const tex = useMemo(() => toAlphaTex(document), [document])

  useEffect(() => {
    const element = containerRef.current
    const playhead = playheadRef.current
    if (!element) return

    setReady(false)
    setRendered(false)
    setPlaying(false)
    setError(null)

    let api: AlphaTabApi
    try {
      api = new AlphaTabApi(element, {
        core: {
          fontDirectory: `${import.meta.env.BASE_URL}font/`,
        },
        display: {
          staveProfile: StaveProfile.Tab,
          layoutMode: LayoutMode.Page,
          scale: 1.1,
          lastSystemFillThreshold: 0,
          resources: {
            staffLineColor: 'rgb(148, 163, 184)',
            barSeparatorColor: 'rgb(100, 116, 139)',
            barNumberColor: 'rgb(196, 181, 253)',
            mainGlyphColor: 'rgb(241, 245, 249)',
            secondaryGlyphColor: 'rgb(203, 213, 225)',
            scoreInfoColor: 'rgb(226, 232, 240)',
          },
        },
        player: {
          playerMode: PlayerMode.EnabledSynthesizer,
          // ScriptProcessor is the reliable output when an AudioWorklet module
          // cannot be loaded (for example in some embedded browsers).
          outputMode: PlayerOutputMode.WebAudioScriptProcessor,
          enableCursor: false,
          enableSeekToClick: false,
          enablePlaybackRangeSelection: false,
          soundFont: `${import.meta.env.BASE_URL}soundfont/sonivox.sf2`,
          scrollMode: ScrollMode.Continuous,
        },
      })
    } catch (err) {
      const message =
        err instanceof Error ? err.message : 'Could not initialise the tab renderer.'
      window.setTimeout(() => setError(message), 0)
      return
    }

    apiRef.current = api
    api.playbackSpeed = speedRef.current
    api.masterVolume = volumeRef.current
    const trackIndexes = new Set([0])
    let playheadRetryTimer: number | null = null
    let playheadRetryCount = 0

    const schedulePlayheadRetry = (tick: number) => {
      if (playheadRetryTimer !== null || playheadRetryCount >= 20) return
      playheadRetryCount += 1
      playheadRetryTimer = window.setTimeout(() => {
        playheadRetryTimer = null
        updatePlayhead(tick)
      }, 100)
    }

    const updatePlayhead = (tick: number) => {
      const line = playhead
      if (!line) return

      const tickCache = api.tickCache
      const boundsLookup = api.boundsLookup
      if (!tickCache || !boundsLookup) {
        line.style.opacity = '0'
        schedulePlayheadRetry(tick)
        return
      }

      const effectiveTick = Math.max(1, tick)
      const lookup = tickCache.findBeat(trackIndexes, effectiveTick)
      if (!lookup) {
        line.style.opacity = '0'
        schedulePlayheadRetry(tick)
        return
      }

      const beatBounds = boundsLookup.findBeat(lookup.beat)
      if (!beatBounds) {
        line.style.opacity = '0'
        schedulePlayheadRetry(tick)
        return
      }

      playheadRetryCount = 0

      const barBounds = beatBounds.barBounds.masterBarBounds.visualBounds
      const startX = beatBounds.onNotesX
      let endX = beatBounds.realBounds.x + beatBounds.realBounds.w

      const nextBeat = lookup.nextBeat?.beat
      if (nextBeat) {
        const nextBounds = boundsLookup.findBeat(nextBeat)
        if (
          nextBounds &&
          nextBounds.barBounds.masterBarBounds.staffSystemBounds ===
            beatBounds.barBounds.masterBarBounds.staffSystemBounds
        ) {
          endX = nextBounds.onNotesX
        }
      }

      const tickDuration = lookup.tickDuration
      const ratio =
        tickDuration > 0
          ? Math.min(1, Math.max(0, (effectiveTick - lookup.start) / tickDuration))
          : 0

      line.style.left = `${startX + (endX - startX) * ratio}px`
      line.style.top = `${barBounds.y}px`
      line.style.height = `${barBounds.h}px`
      line.style.opacity = '1'
    }

    const stopPlayheadAnimation = () => {
      if (playheadAnimationRef.current !== null) {
        window.cancelAnimationFrame(playheadAnimationRef.current)
        playheadAnimationRef.current = null
      }
    }

    const animatePlayhead = () => {
      if (api.playerState !== synth.PlayerState.Playing) {
        playheadAnimationRef.current = null
        return
      }

      const state = playheadStateRef.current
      if (state.msPerTick > 0) {
        const estimatedTick = state.tick + (performance.now() - state.at) / state.msPerTick
        const endTick = api.endTick
        updatePlayhead(endTick > 0 ? Math.min(estimatedTick, endTick) : estimatedTick)
      }

      playheadAnimationRef.current = window.requestAnimationFrame(animatePlayhead)
    }

    const startPlayheadAnimation = () => {
      if (playheadAnimationRef.current === null) {
        playheadAnimationRef.current = window.requestAnimationFrame(animatePlayhead)
      }
    }

    api.scoreLoaded.on((score) => {
      // We do not encode dynamics, and the default forte marking is noise here.
      score.stylesheet.hideDynamics = true
    })
    api.playerReady.on(() => {
      setReady(true)
      updatePlayhead(api.tickPosition)
    })
    api.playerStateChanged.on((args) => {
      const isPlaying = args.state === synth.PlayerState.Playing
      setPlaying(isPlaying)

      if (isPlaying) {
        playheadStateRef.current = {
          tick: api.tickPosition,
          at: performance.now(),
          msPerTick: playheadStateRef.current.msPerTick,
        }
        startPlayheadAnimation()
      } else {
        stopPlayheadAnimation()
        updatePlayhead(api.tickPosition)
      }
    })
    api.playerPositionChanged.on((args) => {
      const now = performance.now()
      const state = playheadStateRef.current
      const fallbackMsPerTick =
        args.modifiedTempo > 0 ? 60000 / (args.modifiedTempo * 960) : 0

      if (args.isSeek) {
        playheadStateRef.current = {
          tick: args.currentTick,
          at: now,
          msPerTick: fallbackMsPerTick,
        }
        updatePlayhead(args.currentTick)
        return
      }

      if (state.at > 0 && state.msPerTick > 0 && args.currentTick > state.tick) {
        const measured = (now - state.at) / (args.currentTick - state.tick)
        if (measured > 0 && measured < 100) {
          state.msPerTick = measured
        } else if (fallbackMsPerTick > 0) {
          state.msPerTick = fallbackMsPerTick
        }
      } else if (fallbackMsPerTick > 0) {
        state.msPerTick = fallbackMsPerTick
      }

      state.tick = args.currentTick
      state.at = now

      if (api.playerState !== synth.PlayerState.Playing) {
        updatePlayhead(args.currentTick)
      }
    })
    api.beatMouseDown.on((beat) => {
      api.tickPosition = beat.absolutePlaybackStart
    })
    api.beatMouseMove.on((beat) => {
      api.tickPosition = beat.absolutePlaybackStart
    })
    api.renderFinished.on(() => {
      setRendered(true)
      updatePlayhead(api.tickPosition)
    })
    api.error.on((err) => {
      setError(err.message || 'Could not render the tab.')
    })

    try {
      api.tex(tex)
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Could not parse the tab.'
      window.setTimeout(() => setError(message), 0)
    }

    return () => {
      stopPlayheadAnimation()
      if (playheadRetryTimer !== null) {
        window.clearTimeout(playheadRetryTimer)
      }
      api.destroy()
      apiRef.current = null
      if (playhead) {
        playhead.style.opacity = '0'
      }
      setReady(false)
      setPlaying(false)
    }
  }, [tex])

  useEffect(() => {
    speedRef.current = speed
    if (apiRef.current) {
      apiRef.current.playbackSpeed = speed
    }
  }, [speed])

  useEffect(() => {
    volumeRef.current = volume
    if (apiRef.current) {
      apiRef.current.masterVolume = volume
    }
  }, [volume])

  return (
    <div className="w-full max-w-5xl mt-12 flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold text-white">Your Tab</h2>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => apiRef.current?.playPause()}
            disabled={!ready || Boolean(error)}
            className="rounded-lg bg-violet-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-violet-500 disabled:cursor-not-allowed disabled:bg-gray-700 disabled:text-gray-500"
          >
            {playing ? 'Pause' : 'Play'}
          </button>
          <button
            type="button"
            onClick={() => apiRef.current?.stop()}
            disabled={!ready || Boolean(error)}
            className="rounded-lg bg-gray-800 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-gray-700 disabled:cursor-not-allowed disabled:bg-gray-800 disabled:text-gray-600"
          >
            Stop
          </button>
          <label className="flex items-center gap-2 text-xs text-gray-500">
            Vol
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={volume}
              onChange={(event) => setVolume(Number(event.target.value))}
              aria-label="Volume"
              className="w-20 accent-violet-500"
            />
            <span className="w-8 text-right text-gray-400">
              {Math.round(volume * 100)}%
            </span>
          </label>
          <label className="flex items-center gap-2 text-xs text-gray-500">
            Speed
            <select
              value={speed}
              onChange={(event) => setSpeed(Number(event.target.value))}
              className="rounded-lg border border-gray-700 bg-gray-900 px-2 py-1.5 text-sm text-gray-200"
            >
              <option value={0.5}>0.5x</option>
              <option value={0.75}>0.75x</option>
              <option value={1}>1x</option>
              <option value={1.25}>1.25x</option>
            </select>
          </label>
        </div>
      </div>

      <p className="-mt-1 text-xs text-gray-500">
        Click or drag anywhere on the tab to choose where playback starts.
      </p>

      {error && (
        <p className="rounded-xl border border-red-900/60 bg-red-950/40 px-4 py-3 text-sm text-red-200">
          Could not render the interactive tab: {error}
        </p>
      )}

      <div
        className={`w-full overflow-x-auto rounded-xl border border-gray-800 bg-gray-900 p-4 ${
          error ? 'hidden' : 'cursor-pointer'
        }`}
      >
        <div className="relative w-full">
          <div ref={containerRef} className="w-full" />
          <div
            ref={playheadRef}
            className="tab-playhead pointer-events-none absolute z-20 w-[3px] -translate-x-1/2 rounded-full bg-violet-400 opacity-0 shadow-[0_0_10px_rgba(167,139,250,0.85)]"
          />
        </div>
        {!rendered && !error && (
          <p className="mt-2 text-sm text-gray-500">Rendering tablature...</p>
        )}
      </div>

      {error && <TabDisplay tab={asciiTab} title={null} />}

      <details className="rounded-xl border border-gray-800 bg-gray-900/60 px-4 py-3">
        <summary className="cursor-pointer text-sm text-gray-400">
          Plain-text tab
        </summary>
        <div className="mt-4">
          <TabDisplay tab={asciiTab} title={null} />
        </div>
      </details>
    </div>
  )
}

export default AlphaTabView
