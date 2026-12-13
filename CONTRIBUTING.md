# Contributing

Use Python 3.12 and Node 22. Run the setup script, Ruff, pytest, ESLint, TypeScript, the production build and the Playwright flows. Benchmark changes to a solver, scenario distribution, tolerance or reward configuration using `scripts.benchmark`. Include the seed, group, compute budget and failed runs in reports.

Add new strategies through the `Miner` callable in `gridflex.optimization`. Preserve protocol version semantics. Document migrations with application and isolation checks. Keep test signing keys and environment settings outside tracked paths.
