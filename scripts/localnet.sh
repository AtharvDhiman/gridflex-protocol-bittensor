#!/usr/bin/env bash
set -euo pipefail
root="${GRIDFLEX_LOCALNET_PATH:-$HOME/.local/share/gridflex/localnet-v501}"
node="$root/node-subtensor"
if [[ ! -x "$node" ]]; then
  echo "Install the official v501 image binary using scripts/localnet_image.py first." >&2
  exit 1
fi
cd "$root"
if [[ ! -s chainspec.json ]]; then
  "$node" build-spec --disable-default-bootnode --raw --chain local > chainspec.json.tmp
  mv chainspec.json.tmp chainspec.json
fi
for identity in one two three; do
  mkdir -p "$root/$identity"
  if [[ ! -s "$root/$identity/p2p.key" ]]; then
    "$node" key generate-node-key --chain chainspec.json --file "$root/$identity/p2p.key" 2> "$root/$identity/peer-id"
  fi
done
p1=$(cat "$root/one/peer-id")
p2=$(cat "$root/two/peer-id")
p3=$(cat "$root/three/peer-id")
"$node" key insert --base-path "$root/three" --chain chainspec.json --scheme Sr25519 --suri //Three --key-type aura
"$node" key insert --base-path "$root/three" --chain chainspec.json --scheme Ed25519 --suri //Three --key-type gran
shared=(--chain chainspec.json --validator --allow-private-ipv4 --no-mdns --no-telemetry --no-prometheus)
pids=()
stop() { for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done; }
trap stop EXIT
trap 'exit 130' INT TERM
"$node" "${shared[@]}" --base-path "$root/one" --one --rpc-port 9944 --port 30351 \
  --node-key-file "$root/one/p2p.key" --bootnodes "/ip4/127.0.0.1/tcp/30352/p2p/$p2" > "$root/one.log" 2>&1 &
pids+=("$!")
"$node" "${shared[@]}" --base-path "$root/two" --two --rpc-port 9945 --port 30352 \
  --node-key-file "$root/two/p2p.key" --bootnodes "/ip4/127.0.0.1/tcp/30353/p2p/$p3" > "$root/two.log" 2>&1 &
pids+=("$!")
"$node" "${shared[@]}" --base-path "$root/three" --name Three --rpc-port 9946 --port 30353 \
  --node-key-file "$root/three/p2p.key" --bootnodes "/ip4/127.0.0.1/tcp/30351/p2p/$p1" > "$root/three.log" 2>&1 &
pids+=("$!")
printf 'Subtensor local authorities started. Logs in %s\n' "$root"
wait -n
