# Independent operator trial

**Independent participation remains unverified.** The [recorded testnet round](../hackathon/TESTNET_EVIDENCE.md) used two miners controlled by one operator. The [hosted worker](NETWORK_OPERATIONS.md) evaluates a fixed pair using delegated off-chain signatures. Its public status pages do not enroll participants.

## Partner and maintainer · reproduce locally

For an initial wallet-free run using standard GitHub runners, see [process recovery](CONTINUITY.md). A public fork can run the manual **GridFlex reproducibility trial** under Actions. The jobs exchange synthetic test records only. A successful run documents reproduction. A separately operated solver or validator needs the distinct trial below.

Each person can run this separately on Linux or WSL with Python 3.12 and `uv` from the same clean repository revision. The first install needs package access. After installation the checks use only local processes and archived files. No wallet, funds or hosted account are required.

```sh
(
  set -eu
  mkdir -p .runtime
  trial=$(mktemp -d .runtime/trial.XXXXXX)
  echo "Results in $trial"
  git rev-parse HEAD > "$trial/revision.txt"
  date -u +%FT%TZ > "$trial/start.txt"
  export UV_PROJECT_ENVIRONMENT=.runtime/trial-env
  uv run --locked --no-default-groups --group subnet --group optimizer \
    python -m scripts.miner_competition --base-port 9140 --output "$trial/local.json"
  uv run --locked --no-default-groups --group subnet --group optimizer \
    python -m scripts.verify_signed_round benchmarks/testnet/round-721.json \
    benchmarks/testnet/signatures-721.json > "$trial/replay.json"
  sha256sum "$trial"/*.json
)
```

- [ ] Check both commands exit successfully. The [local competition](../scripts/miner_competition.py) needs three consecutive free loopback ports. Expect `offchain-signed-simulation` with GridAlpha, LinearDispatch and PowerX each reporting `metrics.valid=true`. The three processes use public development identities.
- [ ] The [historical replay](../scripts/verify_signed_round.py) should verify four signatures and two dispatches. Compare the challenge ID and recomputed weights across runs. Recorded latency comes from the original operator. Local timings, scores, process IDs and file hashes can vary.
- [ ] Keep the revision, UTC time, results and any failed checks. A passing reproduction shows that another machine can run the software. It provides no evidence of a new network round.

## Future testnet trial · requires separate coordination

- [ ] **Maintainer and partner** agree on one synthetic, evaluation-only trial and what may be published. Each party controls its own host and signing keys. Record which role is independently operated. A partner miner alone cannot establish independent validation. Keep the budget at ₹0 and stop if participation would require payment, registration or a chain write.
- [ ] **Maintainer** checks existing registrations, UID-to-hotkey mappings and validator permit on NetUID 721 using the [testnet guide](TESTNET_GUIDE.md). After consent, this read-only command prints a snapshot for local review. It may include endpoint details, so keep the raw output private.

```sh
UV_PROJECT_ENVIRONMENT=.runtime/trial-env \
  uv run --locked --no-default-groups --group subnet --group optimizer \
  python -m scripts.chain status --mode public-testnet --netuid 721
```

- [ ] **Partner miner** follows the [miner guide](MINER_GUIDE.md) with an agreed public validator hotkey and its own HTTPS origin. Use a separate environment from the hosted pair. Never reuse development identities, delegated sessions or another operator's wallet.
- [ ] **Validator operator** reviews the [validator guide](VALIDATOR_GUIDE.md) and confirms the current UID, hotkey and origin with the partner. For an authorized trial only, provide the validator's local wallet and hotkey aliases, the partner's numeric UID and their approved HTTPS origin without a path or trailing slash. The following command reads the metagraph and signs an off-chain request. Keep `--only-peers` in the command. Without it, the [validator](../neurons/validator.py) may also contact other advertised miners.

```sh
UV_PROJECT_ENVIRONMENT=.runtime/trial-env \
  uv run --locked --no-default-groups --group subnet --group optimizer \
  python -m neurons.validator --mode public-testnet --netuid 721 \
    --wallet "${VALIDATOR_WALLET:?}" --hotkey "${VALIDATOR_HOTKEY:?}" \
    --only-peers --interval 0 --peer "${MINER_UID:?}=${MINER_ORIGIN:?}"
```

Repeat `--peer` once per additional consenting miner. Every UID must match a registered non-validator miner in the current snapshot. A missing or ineligible UID stops the entire trial before dispatch. The CLI checks the current key for each UID, so compare it against the agreed key in the report before accepting results.

The command runs once, skips the normal ledger and starts with empty scores. It rejects `--submit`, `--confirm`, `--ledger` and `--evidence`. Open the unique JSON file printed under `.runtime/trials/`. Verify `mode=offchain-trial`, `network=offchain`, `chain_writes=false` and the expected `trial_uids`. Inspect each ranking entry even if the status is `evaluated`. A timeout can produce an evaluated round with no valid replies.

## Evidence for a participation claim

Record both parties' confirmation of separate operational control, UTC window, revisions, network, NetUID, observed block, public UIDs, public hotkeys and permit. Agree in advance how to record the challenge ID and digest on both sides. Keep per-miner signature verification, measured latency, feasibility, violations and reward, including failures. Require a matching hotkey, `response_signature_verified=true` and `report.valid=true` for each successful miner. The `trial_weights` field applies only to this one group and round.

The standard validator CLI does not export replayable signed transcripts. Label its results as validator-reported. Claim independent signature replay only after a separate verifier has checked the original signed messages. Share only consented, reviewed summaries. Exclude wallet files, secrets, private addresses, raw logs and credentials. Keep trial data separate from the [historical evidence](../benchmarks/testnet/round-721.json).
