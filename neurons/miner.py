import argparse
import os

import uvicorn

from gridflex.chain import wallet_for
from gridflex.transport import miner_service


def main():
    parser = argparse.ArgumentParser(description="Run an authenticated GridFlex miner")
    parser.add_argument("--wallet", default=os.getenv("BITTENSOR_WALLET_NAME"))
    parser.add_argument("--hotkey", default=os.getenv("BITTENSOR_WALLET_HOTKEY"))
    parser.add_argument("--wallet-path", default=os.getenv("BITTENSOR_WALLET_PATH") or None)
    parser.add_argument("--strategy", default="PowerX")
    parser.add_argument("--allow-validator", action="append", required=True)
    parser.add_argument("--port", type=int, default=os.getenv("BITTENSOR_AXON_PORT") or 9100)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    if not args.wallet or not args.hotkey:
        parser.error("Set the wallet name and hotkey")
    wallet = wallet_for(args.wallet, args.hotkey, args.wallet_path)
    app = miner_service(wallet, args.strategy, set(args.allow_validator))
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
