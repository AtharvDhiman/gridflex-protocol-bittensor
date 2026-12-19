# What would a site actually save?

**The €5 subscription failed the household test.** A simulated selector reduced energy purchases by €36.94 across three historical billing months. Battery wear cost €15.67 and the three demand charges rose by €13.96. This left €7.31 before fees. Three €5 fees would leave the household **€7.69 worse off** than leaving the battery idle. The best single strategy across all months also beat the selector by €0.63 before fees.

The [generated results](../benchmarks/commercial/months.json) cover one household. Only the underlying demand was measured. Battery behavior, rates, service fees, and operating costs are hypothetical. No commercial pilot, customer revenue, live equipment test or Bittensor transaction is involved. This exploratory local comparison cannot isolate a benefit from decentralization.

## Monthly comparison

The 131,040 one-minute readings form 8,736 quarter-hour demand intervals across 91 days. Each month has a fresh peak. Costs below include energy, wear and the monthly demand charge. Positive savings favor the selector. The last column deducts the service fee only from the selector.

| Month | Idle peak kW | Portfolio peak kW | Idle € | Portfolio € | Savings after €5 vs idle |
| --- | ---: | ---: | ---: | ---: | ---: |
| May 2007 | 5.89 | 6.39 | 183.68 | 180.11 | −1.43 |
| April 2008 | 7.29 | 7.93 | 204.88 | 203.88 | −3.99 |
| September 2008 | 5.95 | 6.20 | 176.36 | 173.63 | −2.27 |

| Fixed comparison over the same months | Total € before fees | Portfolio savings € before fees |
| --- | ---: | ---: |
| Idle battery | 564.92 | 7.31 |
| Energy-only PowerX | 558.61 | 1.00 |
| Peak-penalized PowerX | 587.76 | 30.15 |
| Peak-penalized LinearDispatch | 587.73 | 30.11 |
| Spread | 556.98 | −0.63 |
| Previous-day selector | 559.92 | 2.30 |
| Portfolio selector | 557.61 | 0.00 |

The portfolio uses the same historical demand and battery limits as each standalone method. The price comparison assumes sites already own the battery. The subscription and per-plan charges are alternative hypotheses. With €0.20 per recommendation across 88 decisions, savings versus idle after fees fall to −€10.29. A recommendation to keep the battery idle counts as a decision.

### What changes with peak pricing?

Holding chosen schedules fixed, the sum of the three peak increases is 1.396 kW. After €15 of fees the net benefit versus idle is approximately €6.27 minus 1.396 times the demand rate in €/kW. It crosses zero near €4.49/kW. At €20/kW the loss would be €21.65. Changing the rate in the configuration also changes the dispatch decisions. Rerun the model before judging another tariff.

## Reproduce the historical study

Use the project's locked optimizer environment. Download the [original UCI archive](https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip) to the ignored local path below. The [script](../scripts/site_economics.py) checks the same archive hash as the [January replay](METER_REPLAY.md). It reads only local files and prints aggregates by default. The optional output path must be new.

```sh
python -m scripts.site_economics --archive .runtime/uci-commercial.zip
python -m pytest -q tests/test_site_economics.py
```

Hébrail and Bérard, [Individual Household Electric Power Consumption](https://doi.org/10.24432/C58K54), UCI, 2006, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This analysis averages Global_active_power into fixed 15-minute blocks using the source clock labels. The three periods were selected for complete calendar coverage. No missing intervals were filled. January 2007 has gaps and its 27 paired days remain a separate study.

### How selection and settlement work

1. Every strategy idles on day one, which sets an initial peak and supplies the first forecast. The remaining 88 days use the preceding day's hourly means to generate plans. Each day begins and ends with 2.5 kWh in a simulated 5 kWh, 2 kW battery. The minimum is 0.5 kWh and one-way efficiencies are 95%.
2. PowerX optimizes energy cost and wear. Both peak-penalized strategies add the full demand rate to the daily peak objective to stress peak avoidance. LinearDispatch uses its linear relaxation. Spread solves on a flat proxy at the preceding day's mean load, with the demand rate divided by the number of calendar days to spread charging across cheap hours. Its battery plan is rebalanced against the hourly forecast and validated. These are daily heuristics for a monthly problem.
3. The previous-day selector chooses among idle, energy-only PowerX and the two peak-penalized strategies using yesterday's profile. The portfolio adds Spread and averages simulated cost across all earlier days in that month. Each selector prices only peak increases over its own running peak. Ties at eight decimal places follow the listed candidate order. The second method was developed after inspecting the first comparison. Future evaluation needs unseen sites. Neither selector uses the realized target profile when choosing today's plan.
4. GridFlex checks forecast schedules. The replay freezes each hourly charge and discharge across all subintervals. Only grid exchange changes with observed load. Because the battery action is constant through the hour, state of charge moves monotonically between checked endpoints. Any import or export limit violation stops the comparison. Grid capacity is 12 kW with up to 2 kW of unpaid exports.
5. Import costs €0.34/kWh from 17:00 to 21:00 and €0.12/kWh otherwise. Wear costs €0.025/kWh of charge plus discharge. Add **one** €10/kW charge on the highest quarter-hour import in each month. A daily optimization penalty never enters the bill a second time. Results exclude fixed utility fees, tax, equipment acquisition and installation.

## Run an authorized site comparison

Use the [local capture workflow](METER_PILOT.md) with a pseudonymous stream and permission to analyze one complete calendar month. Retain all data locally. A fixture remains labeled synthetic. A site export is operator-declared and requires confirmation by the site before drawing conclusions.

1. Run `python -m scripts.site_economics --example-config` and copy its JSON into a private UTF-8 file such as `.runtime/site-config.json`. Review every field. Replace the illustrative EUR assumptions with the site's hourly tariff, monthly peak rate, equipment limits, cycling cost, and commercial assumptions. Set the demand interval to 15, 30 or 60 minutes. Original interval length must divide it exactly.
2. Check that the site has a fixed clock offset, an hourly price schedule repeated daily and one calendar-month fixed-block demand maximum. Exclude ratchets, rolling peaks, weekend or seasonal price changes within a month, paid exports, and sites requiring solar or EV modeling. Use demand before any existing battery action. Obtain the incumbent bill or schedule separately for side-by-side evaluation.
3. With permission to analyze the local export, run the following example with the correct alias and month.

```sh
python -m scripts.site_economics --stream trial-a --month 2025-02 --config .runtime/site-config.json --consent
```

The reporting path opens SQLite read-only. It rejects incomplete months and incompatible interval sizes. The site report contains aggregates and settings, omits the stream alias and dates and has no automatic publication step. Treat the output as private. No output is a command for equipment. If no consent or the billed method differs from this model, stop the pilot and record the gap.

For provider margins, see the [zero-token model](ECONOMIC_MODEL.md). For buyer interviews and decision criteria, see the [commercial trial plan](../hackathon/GO_TO_MARKET.md).
