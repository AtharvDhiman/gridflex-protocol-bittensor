"""Balanced AC checks for a documented four-bus example campus."""

from math import acos, hypot, isfinite, tan

from pydantic import Field

from gridflex.protocol import Record


class CampusStep(Record):
    commercial_kw: float = Field(ge=0, le=500, default=48)
    residential_kw: float = Field(ge=0, le=500, default=27)
    pv_kw: float = Field(ge=0, le=250, default=17)
    storage_kw: float = Field(ge=-100, le=100, default=0)
    upstream_kw: float = Field(ge=0, le=500, default=150)
    upstream_export_kw: float = Field(ge=0, le=500, default=60)
    islanded: bool = False
    island_source_kva: float = Field(ge=0, le=500, default=65)


def campus_flow(step: CampusStep):
    import pandapower as pp

    net = pp.create_empty_network(sn_mva=0.16)
    upstream = pp.create_bus(net, vn_kv=20, name="Utility", in_service=not step.islanded)
    hub = pp.create_bus(net, vn_kv=0.4, name="Energy hub")
    office = pp.create_bus(net, vn_kv=0.4, name="Commercial")
    homes = pp.create_bus(net, vn_kv=0.4, name="Residential")
    pp.create_transformer_from_parameters(
        net,
        upstream,
        hub,
        0.16,
        20,
        0.4,
        vkr_percent=1.4,
        vk_percent=4.5,
        pfe_kw=0.24,
        i0_percent=0.3,
        in_service=not step.islanded,
    )
    for bus, distance, rating in [(office, 0.20, 0.13), (homes, 0.28, 0.10)]:
        pp.create_line_from_parameters(
            net,
            hub,
            bus,
            distance,
            0.642,
            0.083,
            c_nf_per_km=210,
            max_i_ka=rating,
        )
    source = pp.create_ext_grid(net, hub if step.islanded else upstream)
    for bus, real, pf in [(office, step.commercial_kw, 0.96), (homes, step.residential_kw, 0.95)]:
        pp.create_load(net, bus, real / 1000, q_mvar=real * tan(acos(pf)) / 1000)
    pp.create_sgen(net, office, step.pv_kw / 1000)
    pp.create_storage(net, hub, p_mw=step.storage_kw / 1000, max_e_mwh=0.12)

    result = {
        "model": "balanced-ac-four-bus-campus",
        "solver": f"pandapower {pp.__version__}",
        "provenance": "synthetic-grid-example",
        "islanded": step.islanded,
    }
    try:
        pp.runpp(net, numba=False, max_iteration=20)
    except pp.LoadflowNotConverged:
        return {**result, "valid": False, "violations": ["ac-nonconvergence"]}
    voltages = {
        net.bus.at[index, "name"]: float(row.vm_pu)
        for index, row in net.res_bus.iterrows()
        if net.bus.at[index, "in_service"]
    }
    lines = [float(value) for value in net.res_line.loading_percent]
    transformer = None if step.islanded else float(net.res_trafo.loading_percent.iloc[0])
    source_kw = float(net.res_ext_grid.at[source, "p_mw"] * 1000)
    source_kvar = float(net.res_ext_grid.at[source, "q_mvar"] * 1000)
    loss_kw = (float(net.res_line.pl_mw.sum()) + float(net.res_trafo.pl_mw.sum())) * 1000
    values = [*voltages.values(), *lines, source_kw, source_kvar, loss_kw]
    if transformer is not None:
        values.append(transformer)
    if not all(isfinite(value) for value in values):
        return {**result, "valid": False, "violations": ["ac-nonfinite"]}
    violations = [f"voltage:{name}" for name, v in voltages.items() if not 0.95 <= v <= 1.05]
    violations.extend(f"line:{index}" for index, loading in enumerate(lines) if loading > 100)
    if transformer is not None and transformer > 100:
        violations.append("transformer")
    if step.islanded:
        if source_kw < -0.001 or hypot(source_kw, source_kvar) > step.island_source_kva:
            violations.append("island-source")
    elif not -step.upstream_export_kw <= source_kw <= step.upstream_kw:
        violations.append("utility-limit")
    return {
        **result,
        "valid": not violations,
        "violations": violations,
        "voltage_pu": voltages,
        "line_loading_percent": lines,
        "transformer_loading_percent": transformer,
        "source_kw": source_kw,
        "source_kvar": source_kvar,
        "loss_kw": loss_kw,
    }


def campus_demo():
    """Compare congested and emergency operation with a normal operating point."""
    cases = {
        "normal": CampusStep(),
        "congested": CampusStep(residential_kw=105),
        "islanded": CampusStep(islanded=True, commercial_kw=30, residential_kw=15),
        "island-insufficient": CampusStep(islanded=True, pv_kw=0, commercial_kw=60, residential_kw=27),
    }
    return {label: {"input": step.model_dump(), **campus_flow(step)} for label, step in cases.items()}


def verify_campus_dispatch(challenge, dispatch):
    """Check a loss-supplied feeder around the submitted single-bus schedule."""
    losses, violations = [], []
    for h, row in enumerate(dispatch.schedule):
        load = challenge.load_kw[h]
        effective_load = load - challenge.flex_kw[h] + row.flex - row.shed
        office_fraction = (
            (challenge.buildings["Commercial"][h] + challenge.buildings["Industrial"][h]) / load
            if load
            else 0.7
        )
        step = CampusStep(
            commercial_kw=effective_load * office_fraction + row.ev,
            residential_kw=effective_load * (1 - office_fraction),
            pv_kw=max(0, challenge.renewable_at(h) - row.curtail),
            storage_kw=row.charge - row.discharge,
            upstream_kw=challenge.grid_kw[h],
            upstream_export_kw=challenge.export_limit_kw,
        )
        result = campus_flow(step)
        losses.append(result.get("loss_kw"))
        violations.extend(f"{h}:ac:{name}" for name in result["violations"])
    return {"model": challenge.network_model, "loss_kw": losses, "violations": violations}
