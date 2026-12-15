import copy
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import hosted_721 as host


def receipt(name):
    return json.loads((Path("benchmarks/testnet") / name).read_text(encoding="utf-8"))


def observation():
    return {
        "mode": "public-testnet",
        "network": "test",
        "netuid": 721,
        "snapshot_at": time.time(),
        "participants": [
            {"uid": uid, "hotkey": key, "permit": uid == 0} for uid, key in host.IDENTITIES.items()
        ],
    }


def test_public_identities_and_scope():
    deployed = receipt("deployment-721.json")
    assert host.IDENTITIES == {
        0: receipt("weights-721.json")["signer"],
        **{row["uid"]: row["hotkey"] for row in deployed["miners"]},
    }
    state = observation()
    state["participants"].append({"uid": 3, "hotkey": "unexpected", "ip": "127.0.0.1"})
    assert [row["uid"] for row in host.pinned_state(state)["participants"]] == [0, 1, 2]
    assert len(state["participants"]) == 4


@pytest.mark.parametrize(
    "changes",
    [
        {"netuid": 722},
        {"network": "finney"},
        {"mode": "localnet"},
        {"snapshot_at": 1},
        {"snapshot_at": 9999999999},
        {"participants": []},
    ],
)
def test_reject_incorrect_or_stale_chain(changes):
    with pytest.raises(ValueError):
        host.pinned_state({**observation(), **changes})


@pytest.mark.parametrize(
    "uid,changes",
    [
        (0, {"permit": False}),
        (1, {"permit": True}),
        (2, {"hotkey": "replaced"}),
    ],
)
def test_stop_when_authority_changes(uid, changes):
    obs = observation()
    obs["participants"][uid].update(changes)
    with pytest.raises(ValueError):
        host.pinned_state(obs)


def test_signer_rejects_wrong_role(monkeypatch):
    key = SimpleNamespace(ss58_address=host.IDENTITIES[1])
    monkeypatch.setattr(host, "wallet_for", lambda *_: SimpleNamespace(hotkey=key))
    assert host.signer(1).hotkey == key
    with pytest.raises(ValueError):
        host.signer(0)


def test_health_requires_recent_signed_pair_without_submission():
    # Load a copy into memory, leaving the real, settled evidence untouched.
    archived = receipt("round-721.json")
    assert not host.healthy(archived)
    fresh = {**archived, "observed_at": time.time(), "transport": "private-unix", "operator_count": 1}
    assert not host.healthy(fresh)
    fresh.pop("submission")
    assert host.healthy(fresh)
    assert not host.healthy({**fresh, "observed_at": time.time() - host.HEALTH_LIMIT})
    assert not host.healthy({**fresh, "ranking": fresh["ranking"][:1]})
    assert not host.healthy({**fresh, "network": "local"})
    assert not host.healthy({**fresh, "transport": "public"})
    modified = copy.deepcopy(fresh)
    modified["ranking"][0]["response_signature_verified"] = False
    assert not host.healthy(modified)
