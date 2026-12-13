from __future__ import annotations

import logging
import os
import threading
import time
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
from melody import extract_f0, select_melody
from models import MelodyInfo, TabDocument
from quantize import estimate_tempo, quantize_notes
from tab_writer import build_tab_for_api
from transcription import apply_octave_shift_and_range, prepare_source_notes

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
warmup_started = False
warmup_ready = False
warmup_lock = threading.Lock()


def warmup_pipeline() -> None:
    """Compile librosa/numba kernels in the background.

    The first transcription otherwise pays tens of seconds of JIT compilation.
    This is triggered by the frontend on page load so the cost can happen before
    the user uploads a file.
    """
    global warmup_ready
    try:
        import numpy as np
        import soundfile as sf

        warmup_path = TEMP_DIR / "warmup.wav"
        sr = 22050
        time_axis = np.arange(sr, dtype=np.float32) / sr
        signal = (0.05 * np.sin(2.0 * np.pi * 440.0 * time_axis)).astype(np.float32)
        sf.write(warmup_path, signal, sr)
        try:
            estimate_tempo(str(warmup_path), [])
            extract_f0(str(warmup_path))
        finally:
            warmup_path.unlink(missing_ok=True)
        logger.info("Audio engine warmup complete.")
    except Exception:
        logger.exception("Audio engine warmup failed.")
    finally:
        warmup_ready = True


@asynccontextmanager
async def lifespan(app: FastAPI):
    global basic_pitch_model
    logger.info("Loading Basic Pitch model from %s", ICASSP_2022_MODEL_PATH)
    basic_pitch_model = Model(ICASSP_2022_MODEL_PATH)
    logger.info("Basic Pitch model ready (%s).", basic_pitch_model.model_type)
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


def run_pipeline(
    job_id: str,
    file_path: Path,
    octave_shift_semitones: int,
    melody_focus: bool,
) -> None:
    started = time.perf_counter()
    try:
        jobs.update(job_id, stage="detecting")
        stage_started = time.perf_counter()
        _, _, note_events = predict(str(file_path), basic_pitch_model)
        note_events = list(note_events)
        logger.info(
            "job %s: basic_pitch %.2fs",
            job_id,
            time.perf_counter() - stage_started,
        )

        stage_started = time.perf_counter()
        source_notes = prepare_source_notes(note_events)
        logger.info(
            "job %s: prepare_notes %.2fs",
            job_id,
            time.perf_counter() - stage_started,
        )
        if not source_notes:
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

        jobs.update(job_id, stage="tempo")
        stage_started = time.perf_counter()
        tempo = estimate_tempo(str(file_path), note_events)
        logger.info(
            "job %s: tempo %.2fs",
            job_id,
            time.perf_counter() - stage_started,
        )

        if melody_focus:
            jobs.update(job_id, stage="melody")
            stage_started = time.perf_counter()
            f0_track = extract_f0(str(file_path), source_notes)
            logger.info(
                "job %s: pyin %.2fs",
                job_id,
                time.perf_counter() - stage_started,
            )
            stage_started = time.perf_counter()
            selected_notes, melody_info = select_melody(source_notes, f0_track)
            logger.info(
                "job %s: melody_selection %.2fs",
                job_id,
                time.perf_counter() - stage_started,
            )
        else:
            selected_notes = source_notes
            melody_info = MelodyInfo(
                applied=False,
                confidence=0.0,
                source="none",
                polyphony_ratio=0.0,
                notes_considered=len(source_notes),
                notes_selected=len(source_notes),
            )

        jobs.update(job_id, stage="mapping")
        stage_started = time.perf_counter()
        notes = apply_octave_shift_and_range(selected_notes, octave_shift_semitones)
        if not notes:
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
        if melody_info.applied:
            if melody_info.confidence < 0.5:
                warnings.append(
                    "Melody focus confidence is low. The tab may include accompaniment "
                    "or miss notes; try a cleaner stem or turn melody focus off."
                )
            if melody_info.polyphony_ratio > 0.35:
                warnings.append(
                    "This audio has overlapping notes, so melody focus may still "
                    "include some accompaniment."
                )
            if melody_info.notes_selected * 2 < melody_info.notes_considered:
                warnings.append(
                    f"Melody focus kept {melody_info.notes_selected} of "
                    f"{melody_info.notes_considered} detected notes."
                )

        duration = max(note.start + note.duration for note in tab_notes)
        document = TabDocument(
            id=job_id,
            duration=round(duration, 4),
            tuning=OPEN_STRINGS_LOW_TO_HIGH,
            tempo=tempo,
            grid=grid,
            notes=tab_notes,
            melody=melody_info,
            warnings=warnings,
        )
        tab = build_tab_for_api(document)
        logger.info(
            "job %s: mapping %.2fs",
            job_id,
            time.perf_counter() - stage_started,
        )
        logger.info(
            "job %s: total %.2fs",
            job_id,
            time.perf_counter() - started,
        )

        jobs.update(
            job_id,
            status="done",
            stage="done",
            tab=tab,
            document=document.model_dump(),
            melody=melody_info.model_dump(),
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
    melody_focus: bool = Form(True),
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
        melody_focus,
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
        "melody": job.get("melody"),
        "warnings": job.get("warnings", []),
        "message": job.get("message"),
    }


@app.post("/warmup")
def warmup():
    global warmup_started
    with warmup_lock:
        if warmup_started:
            return {"status": "already_started", "warmup_ready": warmup_ready}
        warmup_started = True

    threading.Thread(target=warmup_pipeline, daemon=True).start()
    return {"status": "warming", "warmup_ready": warmup_ready}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_loaded": basic_pitch_model is not None,
        "model_type": (
            basic_pitch_model.model_type.name if basic_pitch_model is not None else None
        ),
        "warmup_ready": warmup_ready,
    }
