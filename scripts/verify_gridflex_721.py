"""Independently replay the GridFlex 721 deployment from public chain data."""

import asyncio
import json
from pathlib import Path
from gridflex.chain import client_for, require_network, save_json
from gridflex.weight_evidence import signer_of
from scripts.verify_testnet_registration import verify

ROOT = Path(__file__).resolve().parents[1] / "benchmarks" / "testnet"
RECEIPTS = (
    ("8660261-0009", "Balances", "transfer_keep_alive", "Transfer"),
    ("8660288-0008", "Balances", "transfer_keep_alive", "Transfer"),
    ("8660749-0006", "SubtensorModule", "register_network", "NetworkAdded"),
    ("8660779-0006", "SubtensorModule", "start_call", "FirstEmissionBlockNumberSet"),
    ("8660785-0005", "SubtensorModule", "set_subnet_identity", "SubnetIdentitySet"),
    (
        "8660790-0007",
        "AdminUtils",
        "sudo_set_network_pow_registration_allowed",
        "PowRegistrationAllowed",
    ),
    ("8660795-0009", "SubtensorModule", "pow_register", "NeuronRegistered"),
    ("8660800-0007", "SubtensorModule", "pow_register", "NeuronRegistered"),
)


def checked(value, message):
    if not value:
        raise ValueError(message)


async def collect(chain):
    require_network(chain, "public-testnet")
    reg = json.loads((ROOT / "registration-721.json").read_text(encoding="utf-8"))
    owner, hot = reg["owner"], reg["owner_hotkey"]
    proof = await verify(chain, reg["extrinsic_id"], reg["block_hash"], 721, owner, hot)
    checked(proof["extrinsic_hash"] == reg["extrinsic_hash"], "Registration hash mismatch")
    final = await chain.finalized_block()
    records = []
    miners = []
    funded = fees = 0
    for receipt, module, name, event in RECEIPTS:
        number, index = map(int, receipt.split("-"))
        checked(number <= final, "Not finalized")
        block = await chain.block_info(number)
        checked(block and block.number == number, receipt)
        tx = block.extrinsics[index]
        call = tx["call"]
        args = {a["name"]: a["value"] for a in call["call_args"]}
        checked((call["call_module"], call["call_function"]) == (module, name), receipt)
        events = [
            e
            for e in await chain.query(("System", "Events"), block=number)
            if e.get("phase") == "ApplyExtrinsic" and e.get("extrinsic_idx") == index
        ]

        def attrs(pallet, event_id):
            matches = [
                e["attributes"] for e in events if (e["module_id"], e["event_id"]) == (pallet, event_id)
            ]
            checked(len(matches) == 1, receipt + " " + event_id)
            return matches[0]

        attrs("System", "ExtrinsicSuccess")
        payload = attrs("Balances" if module == "Balances" else "SubtensorModule", event)
        row = {
            "id": receipt,
            "block_hash": block.hash,
            "extrinsic_hash": tx["extrinsic_hash"],
            "timestamp_utc": block.timestamp.isoformat(),
            "call": name,
            "event": event,
        }
        if module == "Balances":
            checked(
                payload["to"] == owner
                and payload["amount"] == args["value"]
                and args["dest"] == owner
                and signer_of(tx) == payload["from"],
                receipt,
            )
            row["received_rao"] = payload["amount"]
            funded += row["received_rao"]
        else:
            checked(
                signer_of(tx) == owner and (name == "register_network" or args["netuid"] == 721), receipt
            )
            paid = attrs("TransactionPayment", "TransactionFeePaid")
            checked(paid["who"] == owner, receipt)
            row["fee_rao"] = paid["actual_fee"]
            fees += row["fee_rao"]
            if name == "pow_register":
                sn, uid, key = payload
                checked(sn == 721 and key == args["hotkey"] and paid["actual_fee"] == 0, receipt)
                checked(
                    await chain.query(("SubtensorModule", "Uids"), [721, key], block=final) == uid,
                    receipt,
                )
                miners.append({"uid": uid, "hotkey": key})
                row["uid"] = uid
        records.append(row)

    async def q(field):
        return await chain.query(("SubtensorModule", field), [721], block=final)

    before = (await chain.balances.get(owner, block=RECEIPT_START - 1)).rao
    after = (await chain.balances.get(owner, block=RECEIPT_END)).rao
    checked(
        before == 0 and funded - fees - proof["registration_cost_rao"] == after,
        "Balance reconciliation failed",
    )
    identity = await q("SubnetIdentitiesV3")
    from bittensor.reads.subnets import utf8_text

    profile = {k: utf8_text(v) for k, v in identity.items() if v}
    checked(profile["subnet_name"] == "GridFlex Protocol", "Profile changed")
    first = await q("FirstEmissionBlockNumber")
    enabled = await q("NetworkPowRegistrationAllowed")
    checked(first and first <= final and enabled is True, "Check activation and PoW")
    owner_uid = await chain.query(("SubtensorModule", "Uids"), [721, hot], block=final)
    permits = await q("ValidatorPermit")
    checked(len({peer["uid"] for peer in miners}) == 2, "Expected two distinct miner UIDs")
    return {
        "mode": "public-testnet",
        "network": "test",
        "endpoint": chain.endpoint,
        "netuid": 721,
        "finalized_block": final,
        "profile": profile,
        "first_emission_block": first,
        "pow_enabled": enabled,
        "owner_uid": owner_uid,
        "owner_validator_permit": permits[owner_uid],
        "miners": miners,
        "funded_rao": funded,
        "registration_cost_rao": proof["registration_cost_rao"],
        "total_fees_rao": fees,
        "balance_after_deployment_rao": after,
        "balance_block": RECEIPT_END,
        "transactions": records,
    }


RECEIPT_START = int(RECEIPTS[0][0].split("-")[0])
RECEIPT_END = int(RECEIPTS[-1][0].split("-")[0])


async def main():
    async with asyncio.timeout(150), client_for("public-testnet") as chain:
        report = await collect(chain)
    save_json(ROOT / "deployment-721.json", report)
    print(json.dumps({k: v for k, v in report.items() if k != "transactions"}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
