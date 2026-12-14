"""Bittensor v11 adapter. SDK imports remain outside offline simulation."""

import ipaddress
import json
import math
import time
from pathlib import Path


def client_for(mode, rpc=None):
    import bittensor as bt

    if mode == "localnet":
        address = rpc or "ws://127.0.0.1:9944"
        if address not in ("ws://127.0.0.1:9944", "ws://127.0.0.1:9945", "ws://localhost:9944"):
            raise ValueError("Localnet requires a supported loopback RPC")
        return bt.Client(address, fallback_endpoints=[])
    if mode == "public-testnet" and rpc is None:
        return bt.Client("test", fallback_endpoints=[])
    raise ValueError("Only localnet and official public testnet are allowed")


async def snapshot(client, mode, netuid):
    graph = await client.subnets.metagraph(netuid, commitments=False)
    if graph is None:
        raise ValueError(f"Subnet {netuid} unavailable")
    block = int(graph.block)
    rows = await client.weights.weights(netuid, block=block)
    peers = []
    for neuron in graph.neurons:
        axon = str(neuron.axon or "")
        host, sep, port = axon.rpartition(":")
        peers.append(
            {
                "uid": neuron.uid,
                "hotkey": neuron.hotkey,
                "permit": neuron.validator_permit,
                "active": neuron.active,
                "ip": host if sep else None,
                "port": int(port) if port.isdigit() else None,
                "endpoint": axon or None,
            }
        )
    return {
        "mode": mode,
        "network": client.network,
        "endpoint": client.endpoint,
        "netuid": netuid,
        "block": block,
        "snapshot_at": time.time(),
        "status": "observed",
        "name": graph.name,
        "participants": peers,
        "spec_version": await client.spec_version(),
        "commit_reveal": await client.subnets.commit_reveal_enabled(netuid),
        "weights": [
            {"uid": int(uid), "weights": [[int(dest), float(w)] for dest, w in sorted(row.items())]}
            for uid, row in sorted(rows.items())
            if row
        ],
    }


def peer_url(mode, peer):
    if not peer.get("ip") or not peer.get("port"):
        return None
    try:
        ip = ipaddress.ip_address(peer["ip"].strip("[]"))
    except ValueError:
        return None
    if not (ip.is_loopback if mode == "localnet" else ip.is_global and not ip.is_multicast):
        return None
    host = f"[{ip}]" if ip.version == 6 else str(ip)
    return f"http://{host}:{peer['port']}"


def save_json(path, data):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, default=str), encoding="utf8")
    temp.replace(target)


def wallet_for(name, hotkey, path=None):
    import bittensor as bt

    return bt.Wallet(name, hotkey, path) if path else bt.Wallet(name, hotkey)


async def settle(client, mode, netuid, wallet, weights, confirm=False, *, expected_hotkeys=None):
    import bittensor as bt

    expected = {"localnet": "local", "public-testnet": "test"}.get(mode)
    if not expected or client.network != expected:
        raise ValueError("Weight submission requires a verified localnet or testnet client")
    hotkey = wallet.hotkey.ss58_address
    state = await snapshot(client, mode, netuid)
    validator = next((x for x in state["participants"] if x["hotkey"] == hotkey and x["permit"]), None)
    if validator is None:
        raise ValueError("This hotkey has no current validator permit")
    hotkeys = {p["uid"]: p["hotkey"] for p in state["participants"]}
    if not weights or any(
        uid not in hotkeys or uid == validator["uid"] or not math.isfinite(weight) or weight <= 0
        for uid, weight in weights.items()
    ):
        raise ValueError("Weights require positive finite values for registered non-self UIDs")
    if expected_hotkeys and any(hotkeys[uid] != expected_hotkeys.get(uid) for uid in weights):
        raise ValueError("A scored UID changed hotkey before submission")
    intent = bt.SetWeights(netuid, uids=list(weights), weights=list(weights.values()))
    evidence = {
        "network": state["network"],
        "mode": mode,
        "netuid": netuid,
        "block": state["block"],
        "hotkey": hotkey,
        "uid": validator["uid"],
        "observed_at": time.time(),
        "proposed_weights": weights,
        "commit_reveal": state["commit_reveal"],
        "status": "planned",
    }
    if not confirm:
        plan = await client.plan(intent, wallet)
        evidence["plan"] = str(plan)
        return evidence
    result = await client.execute(intent, wallet)
    evidence.update(
        success=result.success,
        message=result.message,
        block_hash=result.block_hash,
        extrinsic_id=result.extrinsic_id,
        status="submitted" if result.success else "failed",
        transaction_data=result.data,
    )
    if result.success:
        try:
            observed = await snapshot(client, mode, netuid)
        except (bt.BittensorError, OSError, TimeoutError, ValueError) as error:
            evidence.update(verification="readback-required", verification_error=type(error).__name__)
            return evidence
        weights_row = next(
            (row["weights"] for row in observed["weights"] if row["uid"] == validator["uid"]), []
        )
        evidence["verified_weights"] = weights_row
        evidence["verification_block"] = observed["block"]
        observed_row = {uid: value for uid, value in weights_row if value > 0}
        total = sum(weights.values())
        values_match = observed_row.keys() == weights.keys() and all(
            abs(observed_row[uid] - value / total) <= 0.0001 for uid, value in weights.items()
        )
        evidence["verification"] = (
            "pending-reveal"
            if state["commit_reveal"]
            else "matched-values"
            if values_match
            else "pending"
        )
    return evidence
