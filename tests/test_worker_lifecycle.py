from threading import Event
from unittest.mock import Mock

import httpx

from workers import jobs


def test_finish_already_claimed_job_when_shutdown_arrives(monkeypatch):
    stop = Event()
    scheduled = {"id": "fixture-job", "kind": "simulation"}
    store = Mock()

    def claim():
        stop.set()
        return scheduled

    store.claim.side_effect = claim
    process = Mock()
    monkeypatch.setattr(jobs, "process", process)
    jobs.run_worker(store, stop)
    store.claim.assert_called_once_with()
    process.assert_called_once_with(store, scheduled)


def test_worker_waits_after_retryable_storage_response():
    stop = Mock(spec=Event)
    stop.is_set.side_effect = [False, True]
    store = Mock()
    request = httpx.Request("POST", "https://example.test/api/v1/worker/claim")
    store.claim.side_effect = httpx.HTTPStatusError(
        "unavailable", request=request, response=httpx.Response(503, request=request)
    )
    jobs.run_worker(store, stop)
    stop.wait.assert_called_once_with(8)
