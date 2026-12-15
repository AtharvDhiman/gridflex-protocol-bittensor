from time import perf_counter

from gridflex.energy import balance, check
from gridflex.optimization import baseline, outage_dispatch, submission


def carbon_descent(c):
    """Improve a dispatch by exchanging discrete service and battery blocks."""
    if 0 in c.grid_kw:
        return outage_dispatch(c, "EcoMind", lambda h: c.carbon[h] + 0.22 * c.tariff[h])
    started = perf_counter()
    b, e = c.battery, c.ev
    plan = baseline(c).schedule
    ev = [x.ev for x in plan]
    charge = [0.0] * c.n
    discharge = [0.0] * c.n
    flex = c.flex_kw.copy()

    def evaluate():
        return submission(
            c,
            "EcoMind",
            [balance(c, h, charge[h], discharge[h], ev[h], flex[h]) for h in range(c.n)],
            started,
            reserve=0.2,
        )

    def objective(d):
        report = check(c, d)
        if not report.valid:
            return float("inf")
        return report.emissions + 0.22 * report.cost + 0.8 * report.wear + 0.13 * report.peak

    best = objective(evaluate())
    high = sorted(
        range(c.n), key=lambda h: (c.carbon[h], c.load_kw[h] - c.renewable_at(h)), reverse=True
    )[:8]
    low = sorted(range(c.n), key=lambda h: (c.carbon[h], c.load_kw[h] - c.renewable_at(h)))[:8]
    efficiency = b.charge_efficiency * b.discharge_efficiency
    for _ in range(2):
        for source in high:
            for sink in low:
                if source == sink:
                    continue
                if e.arrival <= source < e.departure and e.arrival <= sink < e.departure:
                    step = min(ev[source], e.rate_kw - ev[sink], e.rate_kw * 0.3)
                    ev[source] -= step
                    ev[sink] += step
                    candidate = objective(evaluate())
                    if candidate < best - 1e-7:
                        best = candidate
                    else:
                        ev[source] += step
                        ev[sink] -= step
                step = min(flex[source], 2 * c.flex_kw[sink] - flex[sink], 3)
                flex[source] -= step
                flex[sink] += step
                candidate = objective(evaluate())
                if candidate < best - 1e-7:
                    best = candidate
                else:
                    flex[source] += step
                    flex[sink] -= step
                if discharge[sink] or charge[source]:
                    continue
                step = min(
                    b.rate_kw - charge[sink],
                    (b.rate_kw - discharge[source]) / efficiency,
                    b.rate_kw * 0.22,
                )
                charge[sink] += step
                discharge[source] += step * efficiency
                candidate = objective(evaluate())
                if candidate < best - 1e-7:
                    best = candidate
                else:
                    charge[sink] -= step
                    discharge[source] -= step * efficiency
    return evaluate()
