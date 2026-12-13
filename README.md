# Guitar Tab Transcriber

A full-stack web application that transcribes audio files into guitar tablature using deep learning.

🎸 **[See it in action →](https://guitar-tab-transcriber.netlify.app/)**

---

## About

Guitar Tab Transcriber analyses an uploaded audio file and converts the detected melody into ASCII guitar tablature. It uses [Basic Pitch](https://basicpitch.spotify.com/) by Spotify for pitch and onset detection, maps each note to the most playable fret position across all six strings, and renders the result directly in the browser.

The transcriber works best on clean, isolated melody tracks. For best results, use [splitter.ai](https://splitter.ai/) to separate your audio into individual components before uploading.

> **Disclaimer:** The transcriber is not 100% accurate. Due to the complexity of audio analysis, it may occasionally detect extra notes or artifacts. Use the output as a guide and apply your own musical judgement.

---

## Features

- **Audio upload** - drag and drop or click to browse. Supports `.mp3`, `.wav`, `.flac`, `.ogg`, `.m4a`
- **Octave shift** - slider control to shift the detected melody up or down by up to 2 octaves
- **Deep learning transcription** - uses Basic Pitch (Spotify) for pitch and onset detection
- **Overlap-aware harmonic filtering** - suppresses quiet overtones that ring during a louder fundamental while keeping real fifths and octaves
- **Melody focus** - uses a pYIN pitch contour plus a Viterbi pass to keep the main lead line and filter accompaniment where possible
- **Melody confidence** - shows how well the selected line matches the pitch contour, plus polyphony and kept-note indicators
- **Tempo detection and quantisation** - estimates BPM, snaps notes to a sixteenth-note grid, and renders bar-aware tablature
- **Dynamic-programming fingering** - chooses a playable sequence of string/fret positions instead of scoring each note independently
- **Structured tab document** - the API returns notes, pitch, string, fret, timing, tempo, and warnings, not just text
- **Interactive tablature** - alphaTab renders real tablature with bars, note values, and a playback cursor
- **Built-in playback** - play/pause, stop, speed control, and a moving cursor, powered by alphaTab's synthesizer
- **Plain-text fallback** - expand the plain-text tab or download it as `.txt`; ASCII is still generated from the same structured notes
- **Async processing** - long-running transcription jobs run in the background with live polling
- **Playability warnings** - tells you when notes were skipped or the tempo estimate is uncertain

---

## Recommended Workflow

For the cleanest results:

1. Find or record the audio you want to transcribe
2. Go to [splitter.ai](https://splitter.ai/) and upload your track
3. Download the isolated melody/lead component
4. Upload that file to Guitar Tab Transcriber
5. Adjust the octave shift if notes seem too high or too low
6. Download or copy the generated tab

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS, Vite, alphaTab |
| Backend | Python, FastAPI, uvicorn |
| ML / Audio | Basic Pitch (Spotify) via ONNX Runtime, librosa |
| Frontend Hosting | Netlify |
| Backend Hosting | GCP Cloud Run |

---

## Project Structure

```
guitar-tab-transcriber/
├── frontend/                         # React + TypeScript frontend
│   ├── src/
│   │   ├── components/
│   │   │   ├── Hero.tsx              # Title, subtitle, tip banner
│   │   │   ├── UploadSection.tsx     # File upload, melody focus, octave controls, polling
│   │   │   ├── AlphaTabView.tsx      # alphaTab renderer, playback controls, plain-text fallback
│   │   │   ├── TabDisplay.tsx        # Bar-aware ASCII tab renderer
│   │   │   ├── DownloadButton.tsx    # Client-side .txt download
│   │   │   ├── LoadingAnimation.tsx  # Note → fret animation and stage messages
│   │   │   └── Footer.tsx            # Footer with GitHub link
│   │   ├── lib/alphaTex.ts           # TabDocument → alphaTex conversion
│   │   ├── types.ts                  # Shared API types
│   │   ├── App.tsx                   # Root component, state management
│   │   └── main.tsx
│   ├── index.html
│   └── vite.config.ts
│
├── backend/                          # Python FastAPI backend
│   ├── main.py                       # FastAPI entry point, routes, job pipeline
│   ├── models.py                     # Pydantic API models and the internal RawNote type
│   ├── transcription.py              # Note conversion, harmonic filtering, validation
│   ├── melody.py                     # pYIN contour extraction and Viterbi melody selection
│   ├── quantize.py                   # Tempo estimation and sixteenth-note quantisation
│   ├── fingering.py                  # Viterbi string/fret selection
│   ├── tab_writer.py                 # Bar-aware ASCII tab renderer
│   ├── jobs.py                       # Thread-safe in-memory job store with TTL cleanup
│   ├── config.py                     # Guitar tuning, thresholds, display constants
│   ├── tests/                        # Pytest unit tests
│   ├── temp/                         # Temporary uploaded audio files (auto-cleaned)
│   ├── Dockerfile                    # GCP Cloud Run ONNX container (no TensorFlow)
│   ├── warmup_numba.py               # Build-time librosa/numba JIT warmup
│   ├── .gcloudignore                 # Excludes venv and cache from GCP builds
│   ├── Procfile                      # Render start command (legacy)
│   ├── runtime.txt                   # Python version pin
│   ├── requirements.txt              # Pinned ONNX runtime dependencies
│   └── requirements-dev.txt
│
└── README.md
```

---

## Running Locally

### Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate       # Windows
# source venv/bin/activate  # Mac/Linux
pip install -r requirements.txt
pip install --no-deps basic-pitch==0.4.0
uvicorn main:app --reload
```

Backend runs at `http://localhost:8000`

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173`

The frontend reads the API URL from `VITE_API_URL`. `.env.development` points at `http://localhost:8000`, and `.env.production` points at the deployed Cloud Run service. To override locally, copy `.env.example` to `.env.local` and change the value.

---

## Python Version

This project requires **Python 3.11**. The `basic-pitch` library has limited Python version support - refer to their [documentation](https://github.com/spotify/basic-pitch) for the latest compatibility info.

---

## Dependencies

```
fastapi
uvicorn
python-multipart
setuptools
librosa
onnxruntime
basic-pitch (installed with --no-deps)

# development
pytest
```

TensorFlow is intentionally not a dependency. Basic Pitch ships an ONNX model
(`nmp.onnx`) and selects it automatically when TensorFlow is absent.

Run the backend tests with:

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```
