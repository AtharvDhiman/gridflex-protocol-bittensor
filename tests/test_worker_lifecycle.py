from threading import Event
from unittest.mock import Mock

import httpx
import pytest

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


def test_stale_remote_completion_drops_result_and_keeps_worker_alive(monkeypatch):
    stop = Event()
    calls = []

    def respond(request):
        calls.append(request.url.path.rsplit("/", 1)[-1])
        if len(calls) == 1:
            return httpx.Response(200, json={"id": "job", "kind": "simulation", "token": "lease"})
        if len(calls) == 2:
            return httpx.Response(409, json={"detail": "Stale or closed lease"})
        stop.set()
        return httpx.Response(200, content=b"null")

    monkeypatch.setattr(jobs, "execute", lambda *_: {})
    with httpx.Client(base_url="https://example.test", transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(httpx, "Client", Mock(return_value=client))
        jobs.run_worker(jobs.Remote("https://example.test", "fixture"), stop)
    assert calls == ["claim", "complete", "claim"]


def test_remote_completion_does_not_swallow_other_errors(monkeypatch):
    monkeypatch.setattr(httpx, "Client", Mock())
    remote = jobs.Remote("https://example.test", "fixture")
    request = httpx.Request("POST", "https://example.test/api/v1/worker/complete")
    error = httpx.HTTPStatusError(
        "failed", request=request, response=httpx.Response(503, request=request)
    )
    monkeypatch.setattr(remote, "post", Mock(side_effect=error))
    with pytest.raises(httpx.HTTPStatusError):
        remote.complete("job", "lease", {})
