import argparse

import httpx
import pytest

from scripts import verify_deployment


def test_reject_credential_bearing_origin():
    with pytest.raises(argparse.ArgumentTypeError):
        verify_deployment.origin("https://user:token@example.test/")
    with pytest.raises(argparse.ArgumentTypeError):
        verify_deployment.origin("https://example.test:invalid/")


def test_testnet_status_requires_matching_fresh_observation(monkeypatch):
    real_client = httpx.Client
    observed = {
        "mode": "public-testnet",
        "status": "observed",
        "netuid": 8,
        "block": 52,
        "fresh": True,
    }
    bodies = {
        "/health/live": {"status": "live"},
        "/health/ready": {"status": "ready", "profile": "local", "persistent_storage": True},
        "/api/v1/network/status": observed,
        "/api/v1/network/rounds": {"rounds": []},
        "/api/v1/benchmarks": {"scenario_count": 3, "summary": []},
    }

    def request_handler(request):
        assert request.method == "GET"
        return httpx.Response(200, json=bodies[request.url.path])

    def client(**kwargs):
        return real_client(transport=httpx.MockTransport(request_handler), **kwargs)

    monkeypatch.setattr(verify_deployment.httpx, "Client", client)
    result = verify_deployment.verify(
        None,
        "https://api.example.test",
        expect_mode="public-testnet",
        expect_netuid=8,
    )
    assert all(row["status"] == "PASS" for row in result["checks"])
    observed["fresh"] = False
    result = verify_deployment.verify(
        None,
        "https://api.example.test",
        expect_mode="public-testnet",
        expect_netuid=8,
    )
    provenance = next(row for row in result["checks"] if row["check"] == "Network provenance")
    assert provenance["status"] == "FAIL"
