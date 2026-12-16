# A household meter replay with day-ahead battery scheduling

On 17 December 2026, GridFlex replayed historical electricity demand from one household. The meter readings are observations. The battery, tariff, grid limits and resulting costs are simulations. This experiment did not control equipment, settle bills or interact with a blockchain. It does not establish customer savings or replace a field pilot.

## Results

The [generated report](../benchmarks/meter-replay.json) covers **27 paired days** in January 2007. Each target day required complete readings for both that day and the preceding calendar day. Of 31 target days, 29 had complete readings. The paired comparison excluded January 14, 15, 28 and 29. The retained days contain 38,880 one-minute observations totaling 979.71 kWh. The previous-day forecast had a mean absolute error of 1.007 kW across 648 hours.

| Simulated result over the 27 days | Time of use | Flat-rate control |
| --- | ---: | ---: |
| Valid forecast schedules | 27/27 | 27/27 |
| Valid baseline and replay pairs | 27/27 | 27/27 |
| Cost with battery idle | €175.11 | €195.94 |
| Scheduled cost including cycling wear | €161.92 | €195.94 |
| Scheduled cost minus idle cost | −€13.19 | €0.00 |
| Days with lower scheduled cost | 25 | 0 |
| Mean daily peak with battery idle | 3.71 kW | 3.71 kW |
| Mean daily peak with scheduled battery | 4.31 kW | 3.71 kW |
| Unserved energy | 0 kWh | 0 kWh |

The cheaper time-of-use schedule **increased mean daily peak demand**. The model prices energy by hour without charging for the daily peak. It imported 1,004.06 kWh and exported 12.21 kWh at zero credit. The flat-rate control kept the battery idle. The result depends on the rates and equipment assumptions. The cost model omits purchase and installation costs, and hourly averaging can hide short demand spikes.

## Method

1. Read the source calendar labels from 31 December 2006 through 31 January 2007. Reject unordered or duplicate minute labels. Drop any day without all 1,440 valid readings. Never fill gaps or substitute an earlier day.
2. Average each hour's 60 minute-average active power values in kW. For one-hour intervals the same numerical value gives energy in kWh. Use yesterday's 24 hourly means as today's forecast. No model training or tuning uses the target day.
3. Run [PowerX](../gridflex/optimization.py) on the forecast. Verify the schedule, then fix its hourly battery actions. Recompute grid import and export against the observed load using [GridFlex energy balance and validation](../gridflex/energy.py). Compare with the same observed load and an idle battery. Any failed validation aborts the run.
4. Repeat for each illustrative tariff. Time-of-use imports cost €0.34/kWh from 17:00 until 21:00 and €0.12/kWh otherwise. The flat-rate control uses €0.20/kWh all day. Grid limits are 12 kW import and 2 kW export. The only controllable asset is a 5 kWh, 2 kW battery with a 0.5 kWh minimum, 2.5 kWh initial and terminal charge, 95% efficiency each way and €0.025/kWh wear on both charge and discharge. All measured load must be served. No generation or other flexible demand is added.

## Reproduce

From the repository root, use the locked Python environment. The replay downloads the public ZIP into memory, checks its SHA-256 against the pinned digest and reads a single member. It prints aggregate JSON and keeps no raw readings. Use `--archive PATH` for an existing copy of the same ZIP and `--output PATH` to create a new record. The tests use synthetic fixtures and run offline.

```sh
uv run --locked python -m scripts.meter_replay
uv run --locked pytest -q tests/test_meter_replay.py
```

The [replay script](../scripts/meter_replay.py) uses a mixed-integer solver. Ties between hours of equal price can yield different charge timings and peaks across solver builds. Keep this single-site experiment separate from the [105-scenario synthetic benchmark](FINAL_BENCHMARK_REPORT.md).

## Source and attribution

G. Hebrail and A. Berard (2006), [Individual Household Electric Power Consumption](https://doi.org/10.24432/C58K54), [UCI Machine Learning Repository, dataset 235](https://archive.ics.uci.edu/dataset/235/individual+household+electric+power+consumption), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). GridFlex selected and aggregated the `Global_active_power` measurements and computed the modeled comparisons above.
