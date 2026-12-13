import { useState } from "react"
import UploadSection from './components/UploadSection'
import TabDisplay from './components/TabDisplay'
import DownloadButton from './components/DownloadButton'
import Footer from './components/Footer'
import Hero from "./components/Hero"
import LoadingAnimation from "./components/LoadingAnimation"
import type { MelodyInfo } from "./types"

type Status = "idle" | "processing" | "done" | "error"

function App() {

  const [status, setStatus] = useState<Status>("idle")
  const [stage, setStage] = useState<string | null>(null)
  const [jobId, setJobId] = useState<string | null>(null)
  const [tab, setTab] = useState<string[][]>([])
  const [melody, setMelody] = useState<MelodyInfo | null>(null)
  const [warnings, setWarnings] = useState<string[]>([])
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  return (
    <div className="min-h-screen bg-gray-950 text-white flex flex-col items-center py-16 px-4">
      <Hero />

      <UploadSection
        status={status}
        setStatus={setStatus}
        setStage={setStage}
        setJobId={setJobId}
        setTab={setTab}
        setMelody={setMelody}
        setWarnings={setWarnings}
        setErrorMessage={setErrorMessage}
      />

      {status === "processing" && <LoadingAnimation stage={stage} />}

      {status === 'error' && (
        <p className="mt-8 text-red-400">{errorMessage ?? 'Something went wrong.'}</p>
      )}

      {status === "done" && (
        <>
          {melody && (
            <div className="w-full max-w-3xl mt-8 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-gray-400">
              <span>
                Melody focus:{' '}
                <span className="text-gray-200">{melody.applied ? 'on' : 'off'}</span>
              </span>
              {melody.applied && (
                <span>confidence {Math.round(melody.confidence * 100)}%</span>
              )}
              {melody.applied && (
                <span className="text-gray-600">
                  {melody.notes_selected}/{melody.notes_considered} notes kept
                </span>
              )}
              {melody.applied && melody.polyphony_ratio > 0.35 && (
                <span className="text-amber-400">polyphonic input</span>
              )}
            </div>
          )}

          {warnings.length > 0 && (
            <div className="w-full max-w-3xl mt-8 rounded-xl border border-amber-700/60 bg-amber-950/40 px-4 py-3 text-sm text-amber-200">
              <ul className="list-disc space-y-1 pl-5">
                {warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            </div>
          )}
          <TabDisplay tab={tab} />
          <DownloadButton jobId={jobId} tab={tab} />
        </>
      )}

      <Footer />
    </div>
  )
}

export default App
