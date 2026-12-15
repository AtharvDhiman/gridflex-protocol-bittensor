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
| Validator | UID 0 had a permit at finalized block 8,661,142, evaluation block 8,661,145 and commit block 8,661,150. |
| Miner reachability | [Temporary HTTPS check](../benchmarks/testnet/signed-https-721.json) and [scored round](../benchmarks/testnet/round-721.json) verified. Single operator, two hotkeys, synthetic 24-hour campus data. Both tunnels stopped. |
| Weight commitment | `8661150-0006`, signed by UID 0. Transaction hash `0xbfb1337fcbf105d117ac080758eef53f8e5f6822a436c081e454824030500736`. Fee 0 RAO. Owner balance 0.9979329 test TAO at that block. |
| Automatic reveal | [Verified at block 8,661,474](../benchmarks/testnet/weights-721.json) on 15 December at 02:27:36 IST. Drand round 34,826,155. No second transaction. |

## Follow current off-chain rounds

The [live leaderboard and validator monitor](https://atharvdhiman-gridflex-protocol.static.hf.space/console/live/index.html) shows current delegated scoring for [LinearDispatch · UID 1](https://gridflex-energy.go.altare.global/miners/1) and [PowerX · UID 2](https://gridflex-energy.go.altare.global/miners/2) on one host. Check the [public feed](https://gridflex-energy.go.altare.global/v1/live) for advancing observed blocks, permit status, two verified replies and `transport=public-https`. Timing, scores and proposed weights are reported by this operator. They do not establish further transactions or independent participation. The receipts above describe the earlier round signed directly by registered keys.

## Check the public round

Open the [network explorer](https://gridflex-protocol.onrender.com/console/network/#registration). Select **Check live testnet** to compare both historical block hashes, the subnet owner, three UID keys and the recorded weight row with one finalized head. This is a direct read from the official testnet RPC. It cannot establish that a miner is currently online. Under **Subnet rounds**, expand the public testnet entry and choose **Open round replay** to compare schedules or export the 48 miner intervals.

| Miner | Strategy | Measured response | Normalized on-chain weight |
| --- | --- | --- | --- |
| UID 1 | LinearDispatch | 1,463 ms | 0.5010627561 |
| UID 2 | PowerX | 1,527 ms | 0.4989372439 |

The two signed responses passed the physical checks. The [original signed payloads](../benchmarks/testnet/signatures-721.json) enable offline verification of the two requests and two responses. The replay uses the archived challenge window and recorded latency. Those signatures authenticate the messages. They do not independently measure network speed or establish that different organizations operated the miners.

The read-only verifier matches the signer, indexed success event, commit digest and queued ciphertext. It locates the block at which that exact entry left the queue, checks the unique signer candidate and the consecutive `WeightsSet` and `TimelockedWeightsRevealed` events, then reads the historical weight row. The largest absolute difference from the replayed proposal was 0.000000806, within the 0.0001 tolerance. See the [runtime reveal logic](https://github.com/RaoFoundation/subtensor/blob/v502/pallets/subtensor/src/coinbase/reveal_commits.rs) and [SDK weight submission guide](https://www.bittensor.com/docs/tx/set-weights).

Run the first command offline with the pinned subnet dependencies. The second needs official testnet historical RPC access. Neither command needs a wallet.

```sh
python -m scripts.verify_signed_round benchmarks/testnet/round-721.json benchmarks/testnet/signatures-721.json
python -m scripts.verify_round_721
```

## Check registration and activation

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
