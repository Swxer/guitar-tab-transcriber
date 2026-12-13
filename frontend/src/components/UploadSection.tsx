import { useState, useRef, useEffect } from "react"
import { API_URL } from "../config"
import type { MelodyInfo, TabDocument } from "../types"

type Props = {
  status: 'idle' | 'processing' | 'done' | 'error'
  setStatus: (status: "idle" | "processing" | "done" | "error") => void
  setStage: (stage: string | null) => void
  setJobId: (jobId: string | null) => void
  setTab: (tab: string[][]) => void
  setTabDocument: (document: TabDocument | null) => void
  setMelody: (melody: MelodyInfo | null) => void
  setWarnings: (warnings: string[]) => void
  setErrorMessage: (message: string | null) => void
}

const POLLING_INTERVAL = 2000

function UploadSection({
  status,
  setStatus,
  setStage,
  setJobId,
  setTab,
  setTabDocument,
  setMelody,
  setWarnings,
  setErrorMessage,
}: Props) {

  const [file, setFile] = useState<File | null>(null)
  const [octaveShift, setOctaveShift] = useState<number>(0)
  const [melodyFocus, setMelodyFocus] = useState<boolean>(true)
  const [warmupReady, setWarmupReady] = useState<boolean | null>(null)
  const [isDragging, setIsDragging] = useState<boolean>(false)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const pollRef = useRef<number | null>(null)

  function stopPolling() {
    if (pollRef.current !== null) {
      window.clearInterval(pollRef.current)
      pollRef.current = null
    }
  }

  useEffect(() => {
    return () => {
      if (pollRef.current !== null) {
        window.clearInterval(pollRef.current)
      }
    }
  }, [])

  useEffect(() => {
    const ping = () => fetch(`${API_URL}/health`)
    ping()
    fetch(`${API_URL}/warmup`, { method: 'POST' }).catch(() => {})
    const interval = setInterval(ping, 10 * 60 * 1000)
    return () => clearInterval(interval)
  }, [])

  useEffect(() => {
    let cancelled = false
    let timer: number | null = null

    async function checkWarmup() {
      try {
        const response = await fetch(`${API_URL}/health`)
        const data = await response.json()
        if (cancelled) return

        if (typeof data.warmup_ready !== 'boolean' || data.warmup_ready) {
          setWarmupReady(true)
          return
        }

        setWarmupReady(false)
        timer = window.setTimeout(checkWarmup, 2000)
      } catch {
        if (cancelled) return
        setWarmupReady(false)
        timer = window.setTimeout(checkWarmup, 5000)
      }
    }

    checkWarmup()

    return () => {
      cancelled = true
      if (timer !== null) {
        window.clearTimeout(timer)
      }
    }
  }, [])

  function selectFile(nextFile: File | null) {
    setFile(nextFile)
    if (nextFile) {
      stopPolling()
      setStatus('idle')
      setStage(null)
      setJobId(null)
      setTab([])
      setTabDocument(null)
      setMelody(null)
      setWarnings([])
      setErrorMessage(null)
    }
  }

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    if (e.target.files?.[0]) {
      selectFile(e.target.files[0])
    }
  }

  function handleDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault()
    setIsDragging(false)
    if (e.dataTransfer.files?.[0]) {
      selectFile(e.dataTransfer.files[0])
    }
  }

  function handleDragOver(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault()
    setIsDragging(true)
  }

  function handleDragLeave() {
    setIsDragging(false)
  }

  function pollStatus(jobId: string) {
    stopPolling()

    pollRef.current = window.setInterval(
      async () => {
        try {
          const response = await fetch(`${API_URL}/status/${jobId}`)
          const data = await response.json()

          if (data.status === "done") {
            stopPolling()
            setStage(null)
            setJobId(jobId)
            setTab(data.tab)
            setTabDocument(data.document ?? null)
            setMelody(data.melody ?? null)
            setWarnings(data.warnings ?? [])
            setStatus("done")
          } else if (data.status === "error") {
            stopPolling()
            setStage(null)
            setErrorMessage(data.message || 'Something went wrong.')
            setStatus("error")
          } else if (data.status === "not_found") {
            stopPolling()
            setStage(null)
            setErrorMessage('This transcription expired. Please upload the file again.')
            setStatus("error")
          } else {
            setStage(data.stage ?? null)
          }
        } catch {
          stopPolling()
          setStage(null)
          setErrorMessage('Could not reach the server.')
          setStatus("error")
        }
      },
      POLLING_INTERVAL,
    )
  }

  async function handleSubmit() {
    if (!file) return

    const formData = new FormData()
    formData.append('file', file)
    formData.append('octave_shift', octaveShift.toString())
    formData.append('melody_focus', melodyFocus.toString())

    stopPolling()
    setStage('queued')
    setTabDocument(null)
    setMelody(null)
    setWarnings([])
    setErrorMessage(null)
    setStatus('processing')

    try {
      const controller = new AbortController()
      const timeout = setTimeout(() => controller.abort(), 120000)

      const res = await fetch(`${API_URL}/transcribe`, {
        method: 'POST',
        body: formData,
        signal: controller.signal
      })
      clearTimeout(timeout)
      
      const data = await res.json()

      if (!res.ok) {
        setStage(null)
        setErrorMessage(
          typeof data.detail === 'string' ? data.detail : 'Could not start transcription.',
        )
        setStatus('error')
        return
      }

      if (!data.job_id) {
        setStage(null)
        setErrorMessage('The server did not return a job id.')
        setStatus('error')
        return
      }

      pollStatus(data.job_id)

    } catch (err) {
      setStage(null)
      if (err instanceof DOMException && err.name === 'AbortError') {
        setErrorMessage('Request timed out. The server may be waking up, please try again.')
      } else {
        setErrorMessage('Could not reach the server.')
      }
      setStatus('error')
    }
  }

  const isProcessing = status === "processing"

  return (
    <div className="w-full max-w-lg flex flex-col gap-6">

      {/* Drop zone */}
      <div
        onClick={() => fileInputRef.current?.click()}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        className={`
          border-2 border-dashed rounded-xl p-12
          flex flex-col items-center justify-center gap-3
          cursor-pointer transition-colors duration-200
          ${isDragging
            ? 'border-violet-400 bg-violet-950'
            : 'border-gray-600 bg-gray-900 hover:border-gray-400'
          }
        `}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".mp3,.wav,.flac,.ogg,.m4a"
          onChange={handleFileChange}
          className="hidden"
        />

        <p className="text-gray-400 text-sm">
          {file ? file.name : 'Drag and drop your audio file here, or click to browse'}
        </p>
        <p className="text-gray-600 text-xs">Supports .mp3, .wav, .flac, .ogg, .m4a</p>
      </div>

      {/* Cold-start status */}
      <div
        className={`rounded-xl border px-4 py-3 text-sm ${
          warmupReady === false
            ? 'border-amber-700/60 bg-amber-950/40 text-amber-200'
            : warmupReady === true
              ? 'border-emerald-800/60 bg-emerald-950/30 text-emerald-300'
              : 'border-gray-800 bg-gray-900/60 text-gray-400'
        }`}
      >
        {warmupReady === null && 'Checking server…'}
        {warmupReady === false &&
          'Warming up the audio engine… the first request can take 30–45s.'}
        {warmupReady === true && 'Audio engine ready.'}
      </div>

      <p className="text-xs text-gray-600">
        First request after inactivity can take 30–45s while the server wakes up.
        Later requests are much faster.
      </p>

      {/* Octave shift */}
      <div className="flex flex-col gap-2">
        <label className="text-sm text-gray-400">
          Octave Shift: <span className="text-white font-medium">{octaveShift}</span>
        </label>
        <input
          type="range"
          min={-2}
          max={2}
          value={octaveShift}
          onChange={(e) => setOctaveShift(Number(e.target.value))}
          className="w-full accent-violet-500"
        />
        <div className="flex justify-between text-xs text-gray-600">
          <span>-2 (lower)</span>
          <span>0 (none)</span>
          <span>+2 (higher)</span>
        </div>
      </div>

      {/* Melody focus */}
      <label className="flex items-start justify-between gap-4 rounded-xl border border-gray-800 bg-gray-900/60 px-4 py-3 cursor-pointer">
        <span>
          <span className="block text-sm text-gray-300">Melody focus</span>
          <span className="block text-xs text-gray-500">
            Keep the main lead line and filter accompaniment where possible.
            Turn off for fingerstyle or chord-melody arrangements.
          </span>
        </span>
        <input
          type="checkbox"
          checked={melodyFocus}
          onChange={(e) => setMelodyFocus(e.target.checked)}
          className="mt-1 h-5 w-5 shrink-0 accent-violet-500"
        />
      </label>

      <button
        onClick={handleSubmit}
        disabled={!file || isProcessing}
        className={`
          w-full py-3 rounded-xl font-semibold text-sm transition-colors duration-200
          ${!file || isProcessing
            ? 'bg-gray-700 text-gray-500 cursor-not-allowed'
            : 'bg-violet-600 hover:bg-violet-500 text-white cursor-pointer'
          }
        `}
      >
        {isProcessing ? 'Transcribing...' : 'Transcribe'}
      </button>

    </div>
  )
}

export default UploadSection