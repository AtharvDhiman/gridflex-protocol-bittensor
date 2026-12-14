"""Run local GridFlex checks without chain writes or a hosted account."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote

from scripts.start_demo import ROOT, WEB, api_command, local_env, npm, require_port, service, wait_for


def command(*args):
    subprocess.run(args, check=True, cwd=ROOT)


def check_docs():
    paths = [Path("README.md")]
    for directory in ("docs", "hackathon"):
        paths.extend(path.relative_to(ROOT) for path in sorted((ROOT / directory).rglob("*.md")))
    missing = []
    pattern = re.compile(r"(?<!!)\[[^\]\n]+\]\(<?([^\s)>]+)>?\)")
    for path in paths:
        for target in pattern.findall((ROOT / path).read_text(encoding="utf-8")):
            if ":" in target or target.startswith("#"):
                continue
            path_only = unquote(target.split("#", 1)[0])
            if not (ROOT / path.parent / path_only).exists():
                missing.append(f"{path} → {target}")
    if missing:
        raise RuntimeError("Invalid relative documentation links\n" + "\n".join(missing))
    print(f"Checked relative links in {len(paths)} documents.", flush=True)


def check_frontend(api_port, web_port):
    require_port(api_port)
    require_port(web_port)
    api_url, web_url = f"http://127.0.0.1:{api_port}", f"http://127.0.0.1:{web_port}"
    with TemporaryDirectory(prefix="gridflex-checks-") as temporary:
        env = local_env(Path(temporary) / "checks.db")
        env.update(
            {
                "GRIDFLEX_STATIC_EXPORT": "0",
                "GRIDFLEX_STATIC_DIR": "",
                "GRIDFLEX_ORIGINS": web_url,
                "GRIDFLEX_WEB_HOST": "127.0.0.1",
                "GRIDFLEX_TEST_URL": web_url,
                "NEXT_PUBLIC_GRIDFLEX_API": api_url,
                "NEXT_PUBLIC_GRIDFLEX_LIGHT_PREVIEW": "0",
                "PORT": str(web_port),
            }
        )
        for variable in ("GRIDFLEX_CHAIN_SNAPSHOT", "GRIDFLEX_ROUND_LEDGER", "GRIDFLEX_LOCAL_TOKEN"):
            env[variable] = ""
        npm("run", "lint", env=env)
        npm("run", "build", env=env)
        npm("run", "typecheck", env=env)
        with service(api_command(api_port), env=env) as api:
            wait_for(api_url + "/health/ready", api)
            with service(["node", "scripts/start.mjs"], cwd=WEB, env=env) as frontend:
                wait_for(web_url, frontend)
                npm("test", env=env)


def check_benchmark():
    with TemporaryDirectory(prefix="gridflex-benchmark-") as temporary:
        output = Path(temporary) / "benchmark.json"
        command(
            sys.executable,
            "-m",
            "scripts.benchmark",
            "--count",
            "3",
            "--extended",
            "--output",
            str(output),
        )
        result = json.loads(output.read_text(encoding="utf-8"))
        if (
            result["scenario_count"] != 3
            or result["aggregate"]["paired_runs"] != 3
            or not output.with_suffix(".csv").is_file()
        ):
            raise RuntimeError(
                "The benchmark smoke run did not produce three paired cases and both exports"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-only", action="store_true", help="Run Python lint and tests")
    parser.add_argument(
        "--frontend-only", action="store_true", help="Build and test the browser with a temporary API"
    )
    parser.add_argument(
        "--benchmark-only",
        action="store_true",
        help="Run a three-scenario benchmark to temporary storage",
    )
    parser.add_argument(
        "--docs-only", action="store_true", help="Check local links in project and hackathon docs"
    )
    parser.add_argument("--api-port", type=int, default=38000)
    parser.add_argument("--web-port", type=int, default=33000)
    args = parser.parse_args()
    selected = [args.backend_only, args.frontend_only, args.benchmark_only, args.docs_only]
    if sum(selected) > 1:
        parser.error("Choose a single --*-only option or run without one")
    if args.api_port == args.web_port:
        parser.error("API and web ports must differ")
    if not any(selected) or args.backend_only:
        command(
            sys.executable,
            "-m",
            "ruff",
            "check",
            "gridflex",
            "apps/api",
            "neurons",
            "workers",
            "scripts",
            "tests",
            "packages",
        )
        command(sys.executable, "-m", "pytest", "-q")
    if not any(selected) or args.benchmark_only:
        check_benchmark()
    if not any(selected) or args.docs_only:
        check_docs()
    if not any(selected) or args.frontend_only:
        check_frontend(args.api_port, args.web_port)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc)) from exc
