from __future__ import annotations

import logging
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from basic_pitch.inference import ICASSP_2022_MODEL_PATH, Model, predict

from config import (
    MAX_FILE_SIZE,
    OPEN_STRINGS_LOW_TO_HIGH,
    SEMITONES_PER_OCTAVE,
    SUPPORTED_EXTENSIONS,
)
from fingering import select_fingerings
from jobs import JobStore
from models import TabDocument
from quantize import estimate_tempo, quantize_notes
from tab_writer import build_tab_for_api
from transcription import prepare_notes

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("guitar_tab")

BASE_DIR = Path(__file__).resolve().parent
TEMP_DIR = BASE_DIR / "temp"
TEMP_DIR.mkdir(exist_ok=True)

basic_pitch_model: Model | None = None
jobs = JobStore(ttl_seconds=900)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global basic_pitch_model
    logger.info("Loading Basic Pitch model...")
    basic_pitch_model = Model(ICASSP_2022_MODEL_PATH)
    logger.info("Basic Pitch model ready.")
    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://guitar-tab-transcriber.netlify.app",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


def run_pipeline(job_id: str, file_path: Path, octave_shift_semitones: int) -> None:
    try:
        jobs.update(job_id, stage="detecting")
        _, _, note_events = predict(str(file_path), basic_pitch_model)
        note_events = list(note_events)

        jobs.update(job_id, stage="tempo")
        tempo = estimate_tempo(str(file_path), note_events)

        jobs.update(job_id, stage="mapping")
        notes = prepare_notes(note_events, octave_shift_semitones)
        if not notes:
            jobs.update(
                job_id,
                status="error",
                stage="done",
                message=(
                    "No notes detected. Try a cleaner audio file or adjust the "
                    "octave shift."
                ),
            )
            return

        quantized, grid = quantize_notes(notes, tempo.bpm)
        tab_notes, fingering_warnings = select_fingerings(quantized)
        if not tab_notes:
            jobs.update(
                job_id,
                status="error",
                stage="done",
                message=(
                    "Notes were detected but none fit the guitar fretboard. Try "
                    "shifting the octave."
                ),
            )
            return

        warnings = list(fingering_warnings)
        if tempo.confidence < 0.4:
            warnings.append(
                "The tempo estimate is uncertain, so the tab spacing may be approximate."
            )

        duration = max(note.start + note.duration for note in tab_notes)
        document = TabDocument(
            id=job_id,
            duration=round(duration, 4),
            tuning=OPEN_STRINGS_LOW_TO_HIGH,
            tempo=tempo,
            grid=grid,
            notes=tab_notes,
            warnings=warnings,
        )
        tab = build_tab_for_api(document)

        jobs.update(
            job_id,
            status="done",
            stage="done",
            tab=tab,
            document=document.model_dump(),
            warnings=warnings,
        )
    except Exception:
        logger.exception("Transcription failed for job %s", job_id)
        jobs.update(
            job_id,
            status="error",
            stage="done",
            message="Transcription failed. Please try again with a different file.",
        )
    finally:
        try:
            file_path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not remove temporary file %s", file_path)


@app.post("/transcribe")
async def transcribe(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    octave_shift: int = Form(0),
):
    if not -2 <= octave_shift <= 2:
        raise HTTPException(status_code=400, detail="Octave shift must be between -2 and 2.")

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File too large. Please upload a file under 10MB.",
        )

    extension = Path(file.filename or "").suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format: {extension}",
        )

    job_id = str(uuid.uuid4())
    temp_path = TEMP_DIR / f"{job_id}{extension}"

    try:
        temp_path.write_bytes(contents)
    except OSError as exc:
        logger.exception("Could not save upload for job %s", job_id)
        raise HTTPException(status_code=500, detail="Could not save the uploaded file.") from exc

    jobs.create(job_id, status="processing", stage="queued")
    background_tasks.add_task(
        run_pipeline,
        job_id,
        temp_path,
        octave_shift * SEMITONES_PER_OCTAVE,
    )

    return {"job_id": job_id}


@app.get("/status/{job_id}")
def get_status(job_id: str):
    job = jobs.get(job_id)
    if job is None:
        return JSONResponse(status_code=404, content={"status": "not_found"})

    return {
        "status": job["status"],
        "stage": job.get("stage"),
        "tab": job.get("tab"),
        "document": job.get("document"),
        "warnings": job.get("warnings", []),
        "message": job.get("message"),
    }


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": basic_pitch_model is not None}
