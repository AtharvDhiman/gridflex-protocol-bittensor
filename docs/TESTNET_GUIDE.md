# Public testnet

1. Install `bittensor==11.3.11` in Linux/WSL. `btcli --version` should return 11.3.11. This SDK includes the CLI and `bittensor.http_auth`.
2. Owner creates the coldkey and individual miner/validator hotkeys using the current `btcli wallet` help. Keep recovery material offline. The coldkey funds and authorizes registrations, while the hotkeys sign HTTP exchanges and weight submissions.
3. Use `--network test`. Request test TAO through the Requests for Testnet TAO channel in the official Bittensor Discord. Verify sufficient balance before planning mutations.
4. Check `btcli subnet create-cost --network test` and `btcli subnet create --help`. The live read returned **1 test TAO** on 13 December 2026. Re-read the cost and allow for fees and registration/permit requirements. Use the CLI dry-run first.
5. After confirming subnet creation, record the actual NetUID and transaction. Inspect `btcli subnet show`, the start schedule and any activation action. Check the current burn cost, register miner and validator hotkeys and obtain the permit required by the chain.
6. Run the miner with its validator allowlist. Verify the announced connection from the validator host with a signed challenge. A mapped HTTPS origin is supported where direct IPv4 ingress is unavailable. Record the endpoint and observed challenge result.
7. Run the validator without submission, inspect its report, then submit with the exact confirmation string after owner approval. Verify the chain event and a later weight read. Record the network, NetUID, UID, block, transaction evidence and commit/reveal state.

Mainnet is excluded by the adapter. The public testnet connection and registration-cost read are verified. Subnet registration and funding require owner action.

Sources: [Bittensor SDK v11 migration](https://www.bittensor.com/docs/migration) · [SetWeights](https://www.bittensor.com/docs/tx/set-weights) · [Test TAO](https://learnbittensor.org/concepts/tokenomics/tao)
