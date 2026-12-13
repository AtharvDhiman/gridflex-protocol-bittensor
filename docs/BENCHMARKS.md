# Benchmark method

Run `uv run --locked python -m scripts.benchmark --count 105` at the repository root. The JSON artifacts contain scenario-level valid and rejected records, stress trajectories, response bytes, measured elapsed times, peak sampled RSS and the model comparisons. The browser summary covers the same run.

The benchmark alternates 15 scenario categories and three uncertainty levels using fixed seeds. Every selected dispatch faces the same physical verifier. Costs and validity compare with both immediate EV charging and HiGHS on the same scenario. The central optimizer has only the challenge forecasts. Hidden realized uncertainty is withheld from all strategies.

Timing, selected winner and reward can vary on another CPU because latency is a reward component. Economic comparisons use the intersection of paired runs where benchmarked strategies were scoreable. Results are synthetic and are unsuitable as estimates for a specific customer site.

Experiments include forecast guidance versus the forecast-only optimization baseline, persistence and seasonal baselines, INT8 feasibility, synthetic adversarial cases and the held-out PPO comparison. A full real-profile study, perfect-forecast oracle, network RTT with independent hosts and broad sensitivity tests remain pending.

The recorded artifacts include a 45-case counterfactual comparison in benchmarks/ablations.json, seven CityLearn input slices in benchmarks/citylearn-measured.json, and the API-only loopback run in benchmarks/api-measured.json. The CityLearn comparison uses a local electrical-load model with electrical storage, hourly PV, pricing and carbon, and omits thermal plant controls.
