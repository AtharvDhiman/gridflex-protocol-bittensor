# Miner guide

Implement the `Strategy` callable with a `Challenge` input and a `Dispatch` result. Use the protocol's units, report a truthful solver status and preserve terminal service. Do not depend on a hidden realized profile. Independently check representative challenges with `gridflex.energy.check`.

For network operation, install the subnet and optimizer profiles in Linux or WSL. Register the chosen hotkey through the owner-controlled process and run:

```sh
uv run --group subnet python -m neurons.miner --wallet gridflex --hotkey powerx \
  --strategy PowerX --allow-validator VALIDATOR_SS58 --port 9100
```

Use a reachable endpoint, and share it with the validator. Port, IP and signature identity are separate checks. Protect the coldkey and provision only the miner's required signing key to that process.
Available standalone strategies include `GridAlpha` (tariff rule), `LinearDispatch` (carbon-aware continuous HiGHS with a feasibility-checked integer repair), and `PowerX` (HiGHS mixed integer). Run them with distinct wallet aliases and ports. To install a custom strategy, place it on your Python module path and use `--strategy packages.sdk.custom_miner:solve` as an example. The function receives a validated `Challenge` and returns a `Dispatch`.

Run `uv run --locked --group subnet python -m scripts.miner_competition` on Linux or WSL to start three independent processes and check signed results without a chain account. The output uses off-chain slots, independently verified metrics, and proposed weights.

Build a node image with `docker build -f infrastructure/subnet.Dockerfile -t gridflex-node .`. Pass `neurons.miner --host 0.0.0.0 --allow-validator VALIDATOR_HOTKEY` after the image name, publish the configured port, and mount the operator wallet directory at the path provided in `BITTENSOR_WALLET_PATH`. Run the validator by changing the module to `neurons.validator`. The container's UID needs access to its mounted hotkey and writable evidence directory.
