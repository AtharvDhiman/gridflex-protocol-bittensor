"""Exercise the real SDK's signed HTTP protocol with public local test identities."""

import asyncio
import time
from types import SimpleNamespace

import bittensor as bt
import httpx

from gridflex.optimization import optimize
from gridflex.scenarios import ScenarioSettings, make_challenge
from gridflex.transport import PATH, miner_service, query
from scripts.verify_signed_round import authenticate


def dev_wallet(uri):
    key = bt.sp_core.Keypair.create_from_uri(uri)
    return SimpleNamespace(hotkey=key, coldkey=key, coldkeypub=key)


async def main():
    miner = dev_wallet("//Bob")
    validator = dev_wallet("//Alice")
    address = validator.hotkey.ss58_address
    recipient = miner.hotkey.ss58_address
    optimize(make_challenge(ScenarioSettings()))
    challenge = make_challenge(ScenarioSettings(), nonce="query").issued(int(time.time()))
    app = miner_service(miner, "PowerX", {address})
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://miner"
    ) as client:
        transcript = {}
        response, latency, error = await query(
            client, validator, "http://miner", recipient, challenge, transcript=transcript
        )
        if response is None:
            raise RuntimeError(f"Signed round failed: {error}")
        print(f"Signed response identity verified and elapsed {latency:.1f} ms")
        assert authenticate(transcript, address, recipient) == (challenge, response)
        try:
            authenticate({**transcript, "dispatch": transcript["dispatch"] + " "}, address, recipient)
        except bt.http_auth.AuthError:
            print("Historical signature replay matched. Modified bytes rejected.")
        else:
            raise AssertionError("Accepted a modified signed response")
        challenge = make_challenge(ScenarioSettings(), nonce="dedup").issued(int(time.time()))
        payload = challenge.model_dump_json().encode()
        headers = bt.http_auth.sign(
            validator, method="POST", path=PATH, body=payload, receiver_ss58=recipient
        )
        initial = await client.post(PATH, headers=headers, content=payload)
        repeat = await client.post(PATH, headers=headers, content=payload)
        retry = await client.post(
            PATH,
            headers=bt.http_auth.sign(
                validator, method="POST", path=PATH, body=payload, receiver_ss58=recipient
            ),
            content=payload,
        )
        unsigned = await client.post(PATH, content=payload)
        assert (initial.status_code, repeat.status_code, retry.status_code, unsigned.status_code) == (
            200,
            401,
            409,
            401,
        )
        print(
            "Authentic request accepted. Signature replay, duplicate challenge and unsigned request rejected."
        )


if __name__ == "__main__":
    asyncio.run(main())
