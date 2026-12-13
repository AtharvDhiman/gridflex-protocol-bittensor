# Validator guide

Use a pre-registered hotkey with a current validator permit. Run separate configurations for independent hotkeys. A dry round scores peers discovered in the metagraph or explicitly mapped by UID. The report includes the initial commitment and post-round reveal.

```sh
uv run --group subnet python -m neurons.validator --mode localnet --netuid NETUID \
  --wallet gridflex --hotkey validator --peer MINER_UID=http://127.0.0.1:9100
```

Use `--submit --confirm localnet:NETUID` only for deliberate local writes. For a funded official test subnet, use `--mode public-testnet` and the associated confirmation string. Use a separate report path per validator. A commit can take extra time before weights become readable. Record both transaction evidence and a later independent read.
