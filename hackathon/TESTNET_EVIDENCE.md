# Public testnet evidence

**GridFlex registered NetUID 721** on the official Bittensor testnet at 00:02:36 IST on 15 December 2026. The [registration record](../benchmarks/testnet/registration-721.json) contains the block hash, transaction hash, public owner addresses and chain endpoint. Its UTC timestamp is 18:32:36 on 14 December.

| Field | Status |
| --- | --- |
| SDK | Bittensor and btcli 11.3.11 verified on WSL |
| Network | `test` at `wss://test.finney.opentensor.ai:443` |
| Funding | 2 free test TAO received. Personal spend was ₹0. |
| Registration cost | 1,000,000,000 RAO (1 test TAO), excluding transaction fees |
| NetUID | **721**, verified through `SubtensorModule.NetworkAdded` |
| Registration | `SubtensorModule.register_network`, extrinsic `8660749-0006` at block 8,660,749. Finalized head was 8,660,751 at verification. |
| Activation | `8660779-0006` set the first emission block to 8,660,780. |
| Identity | `8660785-0005` recorded GridFlex Protocol and the GitHub and Render URLs. |
| Free admission | `8660790-0007` enabled proof-of-work registration. |
| Registered miners | UID 1 at `8660795-0009` and UID 2 at `8660800-0007`. Both keys are locally operated. Each paid zero fees. |
| Accounting | 1 test TAO for creation plus 0.0020671 test TAO in fees. The balance at block 8,660,800 was 0.9979329 test TAO. |
| Validator | Owner hotkey registered as UID 0. No validator permit at block 8,660,804. |
| Miner reachability | Pending registered endpoint and independent validation |
| Weight inclusion and reveal | Require a permitted validator and independently verified transaction evidence |

The [verified deployment record](../benchmarks/testnet/deployment-721.json) includes the two faucet transfers, six owner transactions, their hashes and the observed state. Run these read-only checks in the pinned Linux or WSL environment. The replay checks the original indexed events and current state. It needs historical state access and refreshes the generated record on success.

```sh
btcli subnet show 721 --network test --fallback-endpoints none --json
btcli hparams check-start --netuid 721 --network test --fallback-endpoints none --json
python -m scripts.verify_gridflex_721
```

See [release status](../FINAL_DEPLOYMENT_STATUS.md), [blockers](../BLOCKERS.md) and [testnet procedure](../docs/TESTNET_GUIDE.md).

## Historical evidence

The [14 December preflight](../benchmarks/final/testnet-read-only.json) observed best block 8,660,111 and finalized block 8,660,109. The registration quote then was 1 test TAO and varied during development.

Independent local evidence is available in [the localnet weight verification](../benchmarks/localnet/weight-verification.json). Local NetUID 2 and transaction 104-0010 are for the isolated chain only.

See [the signed localnet round](../benchmarks/final/localnet-round.json) and [the strict historical recheck](../benchmarks/final/local-receipt-recheck.json). The restored local RPC has pruned the old receipt block.
