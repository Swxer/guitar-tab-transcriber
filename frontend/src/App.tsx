import { useState } from "react"
import UploadSection from './components/UploadSection'
import TabDisplay from './components/TabDisplay'
import DownloadButton from './components/DownloadButton'
import Footer from './components/Footer'
import Hero from "./components/Hero"
import LoadingAnimation from "./components/LoadingAnimation"

type Status = "idle" | "processing" | "done" | "error"

function App() {

  const [status, setStatus] = useState<Status>("idle")
  const [jobId, setJobId] = useState<string | null>(null)
  const [tab, setTab] = useState<string[][]>([])
  const [warnings, setWarnings] = useState<string[]>([])
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  return (
    <div className="min-h-screen bg-gray-950 text-white flex flex-col items-center py-16 px-4">
      <Hero />

      <UploadSection
        status={status}
        setStatus={setStatus}
        setJobId={setJobId}
        setTab={setTab}
        setWarnings={setWarnings}
        setErrorMessage={setErrorMessage}
      />

      {status === "processing" && (
        <>
          <LoadingAnimation />
        </>
      )}

      {status === 'error' && (
        <p className="mt-8 text-red-400">{errorMessage ?? 'Something went wrong.'}</p>
      )}

      {status === "done" && (
        <>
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
