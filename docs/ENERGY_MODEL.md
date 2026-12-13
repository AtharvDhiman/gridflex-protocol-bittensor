# Energy model

For each interval of duration Δt hours, demand is the fixed/critical and noncritical base plus the scheduled flexible contribution. Power is kW. Every accepted interval satisfies:

```
import + PV + discharge + unserved = demand + EV + charge + export + curtailment
SOC_next = SOC + Δt × (charge × eff_charge − discharge / eff_discharge)
```

The verifier enforces nonnegative power, exclusive grid and battery directions, rated power, minimum and maximum SOC, terminal SOC, critical service, EV availability and completion, and conservation of flexible load. Curtailment cannot exceed generation. Tolerance is 2e-5 in the respective kW or kWh units. Export is unavailable during an outage. Site profiles can aggregate several building loads behind a shared grid connection. The internal model assumes a lossless bus with no phase, voltage, feeder or thermal dynamics.

Cost is imported electricity at the per-interval tariff less export credit, plus peak demand charge and a throughput-based cycling cost. Emissions use imported kWh times the supplied carbon intensity. The forecast optimization uses price/emissions as scenario inputs. Negative energy prices remain signed.

In outage scenarios, the optimizer must prove a valid physical reference before competitive scoring. Its feasible unserved noncritical energy bounds allowed shedding in that comparison. If even the reference cannot satisfy required critical or terminal service, a run reports reference unavailable. Large penalties prioritize shed energy, while a lexicographic exhaustive proof for all configurable extreme combinations remains future work.

A causal replay realizes demand and PV one interval at a time. It limits state of charge, sheds only after attempting same-interval recourse and records service/terminal discrepancies in the robustness component.
