from __future__ import annotations

import threading
import time
from typing import Any


class JobStore:
    """Small thread-safe in-memory job store with TTL cleanup."""

    def __init__(self, ttl_seconds: int = 900) -> None:
        self._jobs: dict[str, dict[str, Any]] = {}
        self._lock = threading.RLock()
        self._ttl_seconds = ttl_seconds

    def create(self, job_id: str, **fields: Any) -> None:
        now = time.time()
        with self._lock:
            self._jobs[job_id] = {
                "created_at": now,
                "updated_at": now,
                "_cleanup_scheduled": False,
                **fields,
            }

    def update(self, job_id: str, **fields: Any) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            job.update(fields)
            job["updated_at"] = time.time()

            if fields.get("status") in {"done", "error"} and not job.get(
                "_cleanup_scheduled", False
            ):
                job["_cleanup_scheduled"] = True
                self._schedule_cleanup(job_id)

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None

            updated_at = job.get("updated_at", job["created_at"])
            if time.time() - updated_at > self._ttl_seconds:
                self._jobs.pop(job_id, None)
                return None

            return {key: value for key, value in job.items() if not key.startswith("_")}

    def _schedule_cleanup(self, job_id: str) -> None:
        timer = threading.Timer(self._ttl_seconds, self._remove, args=(job_id,))
        timer.daemon = True
        timer.start()

    def _remove(self, job_id: str) -> None:
        with self._lock:
            self._jobs.pop(job_id, None)
