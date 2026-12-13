# Miner guide

Implement the `Strategy` callable with a `Challenge` input and a `Dispatch` result. Use the protocol's units, report a truthful solver status and preserve terminal service. Do not depend on a hidden realized profile. Independently check representative challenges with `gridflex.energy.check`.

For network operation, install the subnet and optimizer profiles in Linux or WSL. Register the chosen hotkey through the owner-controlled process and run:

```sh
uv run --group subnet python -m neurons.miner --wallet gridflex --hotkey powerx \
  --strategy PowerX --allow-validator VALIDATOR_SS58 --port 9100
```

Use a reachable endpoint, and share it with the validator. Port, IP and signature identity are separate checks. Protect the coldkey and provision only the miner's required signing key to that process.
