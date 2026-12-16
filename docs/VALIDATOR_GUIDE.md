# Validator guide

For a consented [independent operator trial](INDEPENDENT_TRIAL.md), use `--only-peers` with explicit origins. It runs once, isolates its report and forbids settlement. An ordinary `--peer` override still allows other registered miners to receive challenges.

Use a pre-registered hotkey with a current validator permit. Run separate configurations for independent hotkeys. A dry round scores peers discovered in the metagraph or explicitly mapped by UID. The report includes the initial commitment and post-round reveal.

```sh
uv run --group subnet python -m neurons.validator --mode localnet --netuid NETUID \
  --wallet gridflex --hotkey validator --peer MINER_UID=http://127.0.0.1:9100
```

Use `--submit --confirm localnet:NETUID` only for deliberate local writes. For a funded official test subnet, use `--mode public-testnet` and the associated confirmation string. Use a separate report path per validator. A commit can take extra time before weights become readable. Record both transaction evidence and a later independent read.

Use `--interval 30 --concurrency 8` for recurring rounds. Each validator and block gets one evaluated round in the SQLite ledger. Each validator reuses history only when the current metagraph hotkey matches the recorded hotkey and the reward policy is identical. An unavailable response from this round cannot inherit a proposed weight.

Pass `--ledger .runtime/rounds.db` and configure the API with the same `GRIDFLEX_ROUND_LEDGER` path. Run `python -m scripts.chain status --mode localnet --netuid NETUID --refresh-seconds 30 --output .runtime/chain.json` separately and configure `GRIDFLEX_CHAIN_SNAPSHOT=.runtime/chain.json`. The API reads both locally. Use separate evidence files per validator and keep each wallet operator-controlled.

`--scoring weights.json` accepts numeric values for `cost`, `peak`, `carbon`, `battery`, `robustness` and `latency`. The validator normalizes the values and caps latency at 15% of the total. The ledger records the scoring policy for each round.
