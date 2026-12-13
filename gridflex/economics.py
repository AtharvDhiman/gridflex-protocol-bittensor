from pydantic import Field

from gridflex.protocol import Record


class Assumptions(Record):
    miners: int = Field(default=8, ge=1, le=5000)
    validators: int = Field(default=3, ge=1, le=1000)
    jobs_per_month: int = Field(default=5000, ge=0, le=10_000_000)
    miner_watts: float = Field(default=60, ge=0, le=5000)
    validator_watts: float = Field(default=45, ge=0, le=5000)
    miner_hardware_usd: float = Field(default=300, ge=0, le=100_000)
    amortization_months: int = Field(default=36, ge=1, le=120)
    kwh_usd: float = Field(default=0.18, ge=0, le=5)
    api_price_usd: float = Field(default=0.07, ge=0, le=5000)
    buildings: int = Field(default=6, ge=0, le=50_000)
    subscription_usd: float = Field(default=25, ge=0, le=50_000)
    infrastructure_usd: float = Field(default=0, ge=0, le=100_000)
    centralized_fixed_usd: float = Field(default=70, ge=0, le=100_000)
    centralized_job_usd: float = Field(default=0.018, ge=0, le=5000)


def simulate(a: Assumptions):
    electricity = (a.miners * a.miner_watts + a.validators * a.validator_watts) * 0.72 * a.kwh_usd
    hardware = a.miners * a.miner_hardware_usd / a.amortization_months
    revenue = a.jobs_per_month * a.api_price_usd + a.buildings * a.subscription_usd
    distributed = electricity + hardware + a.infrastructure_usd
    centralized = a.centralized_fixed_usd + a.jobs_per_month * a.centralized_job_usd
    return {
        "provenance": "economic-assumptions",
        "assumptions": a.model_dump(),
        "revenue": revenue,
        "electricity": electricity,
        "hardware_amortization": hardware,
        "distributed_cost": distributed,
        "centralized_cost": centralized,
        "distributed_margin": revenue - distributed,
        "centralized_margin": revenue - centralized,
    }
