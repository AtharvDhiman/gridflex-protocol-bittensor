#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 4 ]]; then
  echo "Usage: $0 simulate|apply|plan onyx|mainnet NAMESPACE WALLET_ALIAS" >&2
  exit 2
fi
action=$1 network=$2 namespace=$3 wallet=$4
[[ $namespace =~ ^[a-z0-9_]{3,63}$ && $wallet =~ ^[A-Za-z0-9_-]+$ ]]
case "$network" in
  onyx) chain=onyx-1; rpc=https://rpc.onyx.testnets.gno.land:443 ;;
  mainnet) chain=gnoland-1; rpc=https://rpc.gno.land:443 ;;
  *) echo "Choose onyx or mainnet" >&2; exit 2 ;;
esac
case "$action" in
  simulate|plan) ;;
  apply)
    if [[ $network != onyx || ${GRIDFLEX_CONFIRM_GNO:-} != "onyx-1:$namespace" ]]; then
      echo "Apply requires owner confirmation for the Onyx realm. Mainnet is prepared only." >&2
      exit 2
    fi
    ;;
  *) exit 2 ;;
esac

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
path="gno.land/r/$namespace/dispatch_audit"
staging="$root/.runtime/gno-$namespace"
mkdir -p "$staging"
cp "$root/gno/dispatch_audit/audit.gno" "$staging/"
sed "s|gno.land/r/gridflex/dispatch_audit|$path|" "$root/gno/dispatch_audit/gnomod.toml" > "$staging/gnomod.toml"
cmd=(gnokey maketx addpkg -pkgdir "$staging" -pkgpath "$path"
  -chainid "$chain" -remote "$rpc"
  -gas-wanted "${GRIDFLEX_GNO_GAS_WANTED:-8000000}"
  -gas-fee "${GRIDFLEX_GNO_GAS_FEE:-8001ugnot}"
  -max-deposit "${GRIDFLEX_GNO_MAX_DEPOSIT:-1000000ugnot}")

if [[ $action == plan ]]; then
  printf 'Simulation command:\n'
  printf '%q ' "${cmd[@]}" -simulate only "$wallet"
  printf '\nPost-deployment read:\n'
  printf '%q ' gnokey query vm/qrender -remote "$rpc" -data "$path:"
  printf '\n'
elif [[ $action == simulate ]]; then
  "${cmd[@]}" -simulate only "$wallet"
else
  if [[ -z ${GRIDFLEX_GNO_GAS_WANTED:-} || -z ${GRIDFLEX_GNO_GAS_FEE:-} || -z ${GRIDFLEX_GNO_MAX_DEPOSIT:-} ]]; then
    echo "Set gas and deposit caps from the dry run before applying." >&2
    exit 2
  fi
  "${cmd[@]}" -broadcast -simulate test "$wallet"
fi
