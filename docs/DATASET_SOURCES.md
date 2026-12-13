# Dataset sources

The generated benchmark uses GridFlex synthetic profiles and deterministic scenario partitions. No paid, private or customer data was used. Training draws observations from the synthetic training partition and records the split and artifact identifiers in the model registry. The public benchmark uses seed 10000 and above with a different namespace.

CityLearn supplies external benchmark conventions and datasets with building demand, PV, tariffs and carbon records. The physical GridFlex simulator uses a shared dispatch bus and does not model the full CityLearn environment. Consult the dataset's individual license before redistribution.

Potential field datasets include NREL End-Use Load Profiles and Open Power System Data time series. Use a chronological split for performance evidence and new held-out sites before inferring commercial savings. [CityLearn datasets](https://www.citylearn.net/dev/overview/dataset.html) · [NREL End-Use Load Profiles](https://www.nrel.gov/buildings/end-use-load-profiles.html) · [Open Power System Data](https://open-power-system-data.org/)

The CityLearn comparison adapts Building_1 from 2022 phase-all at revision 8b438c36faf55784d0d90c70d07d741e5d7238fe. Dry-run data stays outside tracked files. The benchmark records input hashes and seven 24-hour slices. Apply the upstream unit contract when converting W/kW PV data and kWh per step.
