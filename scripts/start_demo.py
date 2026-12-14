"""Start the loopback GridFlex demo and stop its child services on exit."""

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "apps/web"
NEXT = WEB / "node_modules/next/dist/bin/next"


def npm(*args, env=None):
    command = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if command is None:
        raise RuntimeError("Install Node.js 22 and npm before starting GridFlex")
    subprocess.run([command, *args], check=True, cwd=WEB, env=env)


def require_port(port):
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535")
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError as error:
            raise RuntimeError(f"Loopback port {port} is already in use") from error


@contextmanager
def service(command, *, cwd=ROOT, env):
    platform = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if os.name == "nt"
        else {"start_new_session": True}
    )
    process = subprocess.Popen(command, cwd=cwd, env=env, **platform)
    try:
        yield process
    finally:
        try:
            if os.name == "nt":
                if process.poll() is None:
                    process.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=12)
        except (OSError, subprocess.TimeoutExpired):
            if os.name == "nt" and process.poll() is None:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    check=False,
                    stderr=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                )
            elif os.name != "nt":
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            process.wait(timeout=5)


def wait_for(url, process, timeout=60):
    with httpx.Client(timeout=2, trust_env=False) as client:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Service exited with status {process.returncode} before readiness")
            try:
                if client.get(url).is_success:
                    return
            except httpx.RequestError:
                pass
            time.sleep(0.25)
    raise RuntimeError(f"Service did not become ready at {url}")


def local_env(database):
    return {
        **os.environ,
        "GRIDFLEX_PROFILE": "local",
        "GRIDFLEX_HEAVY": "1",
        "GRIDFLEX_DB": str(database),
        "GRIDFLEX_SUPABASE_URL": "",
        "NEXT_TELEMETRY_DISABLED": "1",
    }


def api_command(port):
    return [
        sys.executable,
        "-m",
        "uvicorn",
        "apps.api.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]


def foreground(url, *processes):
    print(f"GridFlex is ready at {url}. Press Ctrl+C to stop.", flush=True)
    while all(p.poll() is None for p in processes):
        time.sleep(0.25)
    raise RuntimeError("A demo service stopped. Review the preceding output")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--port", type=int, default=3000)
    cli.add_argument("--api-port", type=int, default=8000)
    cli.add_argument("--database", type=Path, default=ROOT / ".runtime/gridflex.db")
    cli.add_argument("--offline", action="store_true", help="Build and serve a same-origin static demo")
    cli.add_argument("--reuse-build", action="store_true", help="Reuse an existing offline export")
    args = cli.parse_args()
    if args.reuse_build and not args.offline:
        cli.error("--reuse-build requires --offline")
    if not args.offline and args.port == args.api_port:
        cli.error("The web and API listener ports must differ")
    base = f"http://127.0.0.1:{args.port}"
    require_port(args.port)
    database = args.database if args.database.is_absolute() else ROOT / args.database
    env = local_env(database)
    env["NEXT_PUBLIC_GRIDFLEX_LIGHT_PREVIEW"] = "0"
    env["GRIDFLEX_ORIGINS"] = f"{base},http://localhost:{args.port}"
    if not NEXT.exists():
        raise RuntimeError("Run the GridFlex setup script to install the web dependencies")
    if args.offline:
        env.update(GRIDFLEX_STATIC_EXPORT="1", NEXT_PUBLIC_GRIDFLEX_API="")
        if not args.reuse_build:
            npm("run", "build", env=env)
        if not (WEB / "out/index.html").is_file():
            raise RuntimeError("No offline export exists. Run without --reuse-build once")
        env["GRIDFLEX_STATIC_DIR"] = str(WEB / "out")
        env["GRIDFLEX_CHAIN_SNAPSHOT"] = ""
        env["GRIDFLEX_ROUND_LEDGER"] = ""
        with service(api_command(args.port), env=env) as api:
            wait_for(f"{base}/health/ready", api)
            foreground(base, api)
    else:
        require_port(args.api_port)
        env["GRIDFLEX_STATIC_EXPORT"] = "0"
        env["GRIDFLEX_STATIC_DIR"] = ""
        api_url = f"http://127.0.0.1:{args.api_port}"
        env["NEXT_PUBLIC_GRIDFLEX_API"] = api_url
        with service(api_command(args.api_port), env=env) as api:
            wait_for(f"{api_url}/health/ready", api)
            with service(
                ["node", str(NEXT), "dev", "--hostname", "127.0.0.1", "--port", str(args.port)],
                cwd=WEB,
                env=env,
            ) as web:
                wait_for(base, web)
                foreground(base, api, web)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (RuntimeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc)) from exc
