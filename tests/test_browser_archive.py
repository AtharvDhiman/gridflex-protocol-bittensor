import json
import sys

import pytest

from apps.api import main as api
from scripts import build_browser_archive as archive


def test_archive_matches_the_recorded_demo_api(monkeypatch):
    monkeypatch.setattr(api, "RENDER_PREVIEW", True)
    monkeypatch.setattr(api, "INLINE", False)
    monkeypatch.delenv("GRIDFLEX_CHAIN_SNAPSHOT", raising=False)
    monkeypatch.delenv("GRIDFLEX_ROUND_LEDGER", raising=False)
    result = archive.build_archive()
    assert result == json.loads(archive.OUTPUT.read_text(encoding="utf-8"))
    assert result["index"] == api.network_rounds(None, limit=10, offset=0)
    assert result["cases"] == list(api.attack_cases()["cases"])
    public, local = result["index"]["rounds"]
    assert (public["mode"], public["netuid"]) == ("public-testnet", 721)
    assert (local["mode"], local["netuid"]) == ("localnet", 2)
    assert "offline" in public["archive_context"] and "archive_context" not in local
    assert public["submission"]["verification"] == "verified-reveal"
    assert local["submission"] is None
    for row in (public, local):
        challenge_id = row["challenge_id"]
        assert row["provenance"] == "recorded"
        assert result["details"][challenge_id] == api.network_round_detail(None, challenge_id)


def test_archive_cli_deterministic_and_independent_of_private_state(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GRIDFLEX_CHAIN_SNAPSHOT", str(tmp_path / "nonexistent.json"))
    marker = "excluded-from-the-replay"
    monkeypatch.setenv("GRIDFLEX_LOCAL_TOKEN", marker)
    load = archive._load

    def with_private_data(path):
        data = load(path)
        if "ranking" in data:
            data.update(history=marker, revealed_seed=marker, internal=marker)
            data["ranking"][0]["internal"] = marker
            if "submission" in data:
                data["submission"]["internal"] = marker
        return data

    monkeypatch.setattr(archive, "_load", with_private_data)
    output = tmp_path / "offline" / "archive.json"
    monkeypatch.setattr(sys, "argv", ["build_browser_archive", "--output", str(output)])
    archive.main()
    first = output.read_bytes()
    assert len(json.loads(first)["details"]) == 2
    assert marker.encode() not in first and b"transaction_data" not in first
    monkeypatch.setattr(archive, "_load", load)
    archive.main()
    assert output.read_bytes() == first


@pytest.mark.parametrize(
    ("file", "path", "value"),
    [
        ("bittensor-local-round.json", ("mode",), "public-testnet"),
        ("round-721.json", ("network",), "local"),
        ("round-721.json", ("challenge", "integrity"), "0" * 64),
        ("round-721.json", ("ranking", 0, "response_signature_verified"), False),
        ("round-721.json", ("submission", "verification"), "pending-reveal"),
        ("deployment-721.json", ("miners", 0, "hotkey"), "different"),
        ("weights-721.json", ("receipt_matches",), False),
        ("weights-721.json", ("signed_round", "challenge_id"), "different"),
        ("benchmarks.json", ("adversarial", 0, "case"), "unknown"),
    ],
)
def test_archive_rejects_mismatched_evidence(monkeypatch, file, path, value):
    load = archive._load

    def corrupted(source):
        data = load(source)
        if source.name == file:
            target = data
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
        return data

    monkeypatch.setattr(archive, "_load", corrupted)
    with pytest.raises(ValueError):
        archive.build_archive()
