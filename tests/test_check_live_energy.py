"""Offline cases for the production monitor. No requests to the hosted worker."""

import json
from email.message import Message
from types import SimpleNamespace

import pytest

from scripts import check_live_energy as monitor

NOW = 1_800_000_000


@pytest.fixture
def data(monkeypatch):
    monkeypatch.setattr(monitor.time, "time", lambda: NOW)
    keys = monitor.registered()
    miners = [
        {
            "uid": uid,
            "hotkey": keys[uid],
            "session": monitor.SESSIONS[uid],
            "strategy": monitor.STRATEGIES[uid],
            "reward": 0.8,
            "weight": 0.5,
            "valid": True,
            "latency_ms": 20,
        }
        for uid in (2, 1)
    ]
    live = {
        "netuid": 721,
        "operator_count": 1,
        "schema": 1,
        "status": "online",
        "interval_s": 180,
        "mode": "offchain-delegated",
        "transport": "public-https",
        "chain_writes": False,
        "validator": {
            "uid": 0,
            "permit": True,
            "hotkey": keys[0],
            "session": monitor.SESSIONS[0],
            "expires_at": NOW + 86400,
        },
        "server_time": NOW,
        "last_round": {"evaluated_at": NOW - 25, "block": 123, "verified_replies": 2, "miners": miners},
    }
    return {
        "/health/ready": {"status": "ready"},
        "/v1/live": live,
        **{
            f"/miners/{m['uid']}/health/ready": {
                "status": "ready",
                "hotkey": m["session"],
                "strategy": m["strategy"],
            }
            for m in miners
        },
    }


def test_healthy_and_correctly_rejected_dispatch(data):
    assert monitor.check(data.__getitem__) == (123, 25, 1)
    first, second = data["/v1/live"]["last_round"]["miners"]
    first.update(valid=False, reward=0, weight=0)
    second.update(weight=1)
    assert monitor.check(data.__getitem__) == (123, 25, 1)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("schema",), True),
        (("netuid",), 722),
        (("mode",), "public-testnet"),
        (("status",), "paused"),
        (("transport",), "private-asgi"),
        (("chain_writes",), True),
        (("chain_writes",), 0),
        (("operator_count",), 2),
        (("interval_s",), 3600),
        (("server_time",), NOW + 100),
        (("server_time",), NOW - 200),
        (("validator", "hotkey"), "other"),
        (("validator", "session"), "other"),
        (("validator", "permit"), False),
        (("validator", "uid"), False),
        (("validator", "expires_at"), NOW),
        (("validator", "expires_at"), NOW + 91 * 86400),
        (("last_round",), None),
        (("last_round", "block"), 0),
        (("last_round", "verified_replies"), 1),
        (("last_round", "evaluated_at"), NOW - 540),
        (("last_round", "evaluated_at"), NOW + 1),
        (("last_round", "miners", 0, "uid"), 1),
        (("last_round", "miners", 1, "uid"), True),
        (("last_round", "miners", 0, "session"), "other"),
        (("last_round", "miners", 0, "hotkey"), "other"),
        (("last_round", "miners", 0, "strategy"), "other"),
        (("last_round", "miners", 0, "latency_ms"), -1),
        (("last_round", "miners", 0, "latency_ms"), 9000),
        (("last_round", "miners", 0, "reward"), float("nan")),
        (("last_round", "miners", 0, "reward"), 1.2),
        (("last_round", "miners", 0, "weight"), 0.7),
        (("last_round", "miners", 0, "weight"), True),
        (("last_round", "miners", 0, "valid"), False),
    ],
)
def test_invalid_feed_fails(data, path, value):
    row = data["/v1/live"]
    for part in path[:-1]:
        row = row[part]
    row[path[-1]] = value
    with pytest.raises(monitor.CheckFailed):
        monitor.check(data.__getitem__)


@pytest.mark.parametrize("route", ["/health/ready", "/miners/1/health/ready", "/miners/2/health/ready"])
def test_unready_fails(data, route):
    data[route]["status"] = "paused"
    with pytest.raises(monitor.CheckFailed):
        monitor.check(data.__getitem__)


def test_session_replacement_even_when_both_surfaces_match(data):
    ready = data["/miners/1/health/ready"]
    ready["hotkey"] = "replacement"
    with pytest.raises(monitor.CheckFailed):
        monitor.check(data.__getitem__)
    data["/v1/live"]["last_round"]["miners"][1]["session"] = "replacement"
    with pytest.raises(monitor.CheckFailed):
        monitor.check(data.__getitem__)


def test_get_only_fixed_origin_no_redirects_or_payload_leaks(data, monkeypatch, capsys):
    data["/v1/live"]["validator"]["expires_at"] = NOW + 60 * 86400
    calls = []
    headers = Message()
    headers["Content-Type"] = "application/json"
    response = SimpleNamespace(status=200, headers=headers)

    def connection(host, timeout):
        assert host == monitor.HOST and 0 < timeout <= 15
        return SimpleNamespace(
            request=lambda method, path, headers: calls.append((method, path)),
            getresponse=lambda: response,
            close=lambda: None,
        )

    monkeypatch.setattr(monitor.http.client, "HTTPSConnection", connection)
    response.read = lambda limit: json.dumps(data[calls[-1][1]]).encode()[:limit]
    assert monitor.main() == 0
    assert len(calls) == 4 and set(calls) == {("GET", path) for path in data}
    response.status = 302
    assert monitor.main() == 1 and len(calls) == 5
    response.status = 200
    response.read = lambda limit: b"do-not-log-body"
    assert monitor.main() == 1
    assert "do-not-log-body" not in capsys.readouterr().err
    response.read = lambda limit: b"x" * limit
    assert monitor.main() == 1


@pytest.mark.parametrize(("days", "code", "warn"), [(15, 0, False), (14, 0, True), (7, 1, True)])
def test_renewal_notice_before_expiry(monkeypatch, capsys, days, code, warn):
    monkeypatch.setattr(monitor, "check", lambda: (456, 10, days))
    assert monitor.main() == code
    out = capsys.readouterr()
    assert ("::warning::" in out.out) is warn
    assert ("Renew from the owner PC" in out.err) is bool(code)


@pytest.mark.parametrize("error", [TimeoutError, ConnectionResetError])
def test_reconnects_once_and_reports_interruption(data, monkeypatch, capsys, error):
    calls = []
    pauses = []

    def request(path):
        calls.append(path)
        if len(calls) == 1:
            raise error("private detail")
        return data[path]

    monkeypatch.setattr(monitor, "_request", request)
    monkeypatch.setattr(monitor.time, "sleep", pauses.append)
    assert monitor.check() == (123, 25, 1)
    assert calls == [
        "/health/ready",
        "/health/ready",
        "/miners/1/health/ready",
        "/miners/2/health/ready",
        "/v1/live",
    ]
    assert pauses == [2]
    warning = capsys.readouterr().err
    assert "retrying once" in warning and "private detail" not in warning


@pytest.mark.parametrize(
    ("failure", "expected_requests"),
    [
        (TimeoutError, 2),
        (monitor.CheckFailed, 1),
        (ValueError, 1),
        (monitor.http.client.BadStatusLine, 1),
    ],
)
def test_persistent_errors_fail_and_invalid_data_is_never_retried(
    monkeypatch, failure, expected_requests
):
    calls = []

    def request(path):
        calls.append(path)
        raise failure("unavailable")

    monkeypatch.setattr(monitor, "_request", request)
    monkeypatch.setattr(monitor.time, "sleep", lambda _: None)
    with pytest.raises(monitor.CheckFailed):
        monitor.fetch("/v1/live")
    assert calls == ["/v1/live"] * expected_requests
