# Localnet

Use Linux or WSL with the pinned v11 SDK. Windows native SDK installation may require the MSVC linker when a compatible wheel is unavailable. The simulation works on Windows without that dependency.

Use the official Subtensor v501 Linux build. To install the published image binary without Docker and start an isolated three-authority chain:

```sh
GRIDFLEX_NODE_IMAGE=raofoundation/subtensor GRIDFLEX_NODE_TAG=v501 \
GRIDFLEX_LOCALNET_PATH="$HOME/.local/share/gridflex/localnet-v501" python3 scripts/localnet_image.py
bash scripts/localnet.sh
```

Use local development identities and loopback-only RPC. `btcli subnet list --network ws://127.0.0.1:9944` and the independent adapter status command can inspect the chain. Use the [official setup guide](https://www.bittensor.com/docs/guides/local-development) to check current chain and wallet prerequisites before registering participants.

Local chain records, if generated, are labeled localnet in [development status](../DEVELOPMENT_STATUS.md). They are separate from the public testnet deliverable.

The local helper defaults to a read-only registration plan. In a fresh isolated chain, provision the demonstration hotkeys with `python -m scripts.provision_localnet --apply --confirm localnet`. Inspect the resulting NetUID and wait for the scheduled epoch. Then use `python -m scripts.localnet_smoke --netuid NETUID --submit --confirm localnet:NETUID` to score two signed miner endpoints and submit. Finally run `python -m scripts.verify_weights .runtime/local-round.json` to independently read the finalized receipt and current normalized weights.

Observed local evidence is in `benchmarks/localnet/`, including the successful weight write and independent readback for NetUID 2. The three consensus authorities and all GridFlex participant processes ran on the same machine. The test used plaintext weights on the isolated network, with public testnet commit-reveal still pending verification.
