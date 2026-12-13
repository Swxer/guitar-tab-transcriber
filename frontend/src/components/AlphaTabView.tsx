import {
  AlphaTabApi,
  LayoutMode,
  PlayerMode,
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
  const apiRef = useRef<AlphaTabApi | null>(null)
  const [ready, setReady] = useState(false)
  const [rendered, setRendered] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(1)
  const [error, setError] = useState<string | null>(null)

  const tex = useMemo(() => toAlphaTex(document), [document])

  useEffect(() => {
    const element = containerRef.current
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
          enableCursor: true,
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
    api.scoreLoaded.on((score) => {
      // We do not encode dynamics, and the default forte marking is noise here.
      score.stylesheet.hideDynamics = true
    })
    api.playerReady.on(() => setReady(true))
    api.playerStateChanged.on((args) => {
      setPlaying(args.state === synth.PlayerState.Playing)
    })
    api.renderFinished.on(() => setRendered(true))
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
      api.destroy()
      apiRef.current = null
      setReady(false)
      setPlaying(false)
    }
  }, [tex])

  useEffect(() => {
    if (apiRef.current) {
      apiRef.current.playbackSpeed = speed
    }
  }, [speed])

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

      {error && (
        <p className="rounded-xl border border-red-900/60 bg-red-950/40 px-4 py-3 text-sm text-red-200">
          Could not render the interactive tab: {error}
        </p>
      )}

      <div
        className={`w-full overflow-x-auto rounded-xl border border-gray-800 bg-gray-900 p-4 ${
          error ? 'hidden' : ''
        }`}
      >
        <div ref={containerRef} className="w-full" />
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
