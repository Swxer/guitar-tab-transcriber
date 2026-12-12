from jobs import JobStore


def test_job_store_round_trip() -> None:
    store = JobStore(ttl_seconds=60)
    store.create("job-1", status="processing", stage="queued")
    store.update("job-1", status="done", stage="done", tab=[["e |3-|"]])

    job = store.get("job-1")

    assert job is not None
    assert job["status"] == "done"
    assert job["tab"] == [["e |3-|"]]
    assert "_cleanup_scheduled" not in job


def test_missing_job_returns_none() -> None:
    store = JobStore(ttl_seconds=60)

    assert store.get("missing") is None
