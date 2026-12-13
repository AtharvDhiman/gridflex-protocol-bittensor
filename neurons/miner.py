import argparse

import uvicorn

from gridflex.chain import wallet_for
from gridflex.transport import miner_service


def main():
    parser = argparse.ArgumentParser(description="Run an authenticated GridFlex miner")
    parser.add_argument("--wallet", required=True)
    parser.add_argument("--hotkey", required=True)
    parser.add_argument("--wallet-path")
    parser.add_argument("--strategy", default="PowerX")
    parser.add_argument("--allow-validator", action="append", required=True)
    parser.add_argument("--port", type=int, default=9100)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    wallet = wallet_for(args.wallet, args.hotkey, args.wallet_path)
    app = miner_service(wallet, args.strategy, set(args.allow_validator))
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
