# Quick start

Install Python 3.12, Node.js 22 and [uv](https://docs.astral.sh/uv/getting-started/installation/). Run from the repository. Setup installs the locked Python and JavaScript dependencies. Add the browser option if you plan to run Playwright locally.

| Action | Linux or WSL | Windows PowerShell |
| --- | --- | --- |
| Install dependencies | `sh scripts/setup.sh` | `./scripts/setup.ps1` |
| Install dependencies and Chromium | `sh scripts/setup.sh --with-browser` | `./scripts/setup.ps1 -WithBrowser` |
| Run the demo | `sh scripts/start_demo.sh` | `./scripts/start_demo.ps1` |
| Run the same-origin demo | `sh scripts/start_demo.sh --offline` | `./scripts/start_demo.ps1 --offline` |
| Run all quality and browser checks | `uv run --locked python -m scripts.run_all_checks` | `uv run --locked python -m scripts.run_all_checks` |

Visit the [local console](http://127.0.0.1:3000/console). Open Scenario Studio, run the campus scenario, and view the selected dispatch and validator report. Compare dispatch in the Digital Twin or run an available check in Attack Lab. The browser, energy optimization and SQLite run locally. The first installation requires network access. The same-origin demo can be reused with `--offline --reuse-build` after its first build.

For a reduced research run with CSV and JSON output, use `uv run --locked python -m scripts.benchmark --count 3 --extended --output .runtime/benchmark.json`. Avoid omitting `--output` unless intentionally regenerating bundled evidence.

The workspace uses loopback addresses and needs no wallet. See [deployment profiles](DEPLOYMENT.md), [miner setup](MINER_GUIDE.md), [validator setup](VALIDATOR_GUIDE.md) and [troubleshooting](TROUBLESHOOTING.md).
