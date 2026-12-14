# Dataset sources

The generated benchmark uses GridFlex synthetic profiles and deterministic scenario partitions. No paid, private or customer data was used. Training draws observations from the synthetic training partition and records the split and artifact identifiers in the model registry. The public benchmark uses seed 10000 and above with a different namespace.

CityLearn supplies external benchmark conventions and datasets with building demand, PV, tariffs and carbon records. The physical GridFlex simulator uses a shared dispatch bus and does not model the full CityLearn environment. Consult the dataset's individual license before redistribution.

Potential field datasets include NREL End-Use Load Profiles and Open Power System Data time series. Use a chronological split for performance evidence and new held-out sites before inferring commercial savings. [CityLearn datasets](https://www.citylearn.net/dev/overview/dataset.html) · [NREL End-Use Load Profiles](https://www.nrel.gov/buildings/end-use-load-profiles.html) · [Open Power System Data](https://open-power-system-data.org/)

The CityLearn comparison adapts Building_1 from 2022 phase-all at revision 8b438c36faf55784d0d90c70d07d741e5d7238fe. Dry-run data stays outside tracked files. The benchmark records input hashes and seven 24-hour slices. Apply the upstream unit contract when converting W/kW PV data and kWh per step.

`python -m scripts.weather_study --latitude 28.6139 --longitude 77.2090` fetches a 24-hour Open-Meteo forecast. The adapter records UTC times, source URL, retrieval timestamp and a content digest. A cache younger than six hours may be used during a provider failure and is labeled cached forecast. Missing or misaligned hours fail validation. Add `--energy-csv FILE --energy-source SOURCE --energy-kind forecast` to solve aligned data with dated load, import and export price, and carbon intensity inputs. The normalized header is timestamp,load,import_price,export_price,carbon_kg_per_kwh. The tested provider supplies weather. Tariffs, demand and carbon come from the attributed CSV. [Open-Meteo API](https://open-meteo.com/en/docs)
