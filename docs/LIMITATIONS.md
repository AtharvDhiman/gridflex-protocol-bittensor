# Limitations

- Energy and business outcomes are measured on synthetic scenarios. GridFlex does not model power-flow constraints, detailed battery aging, phase balancing or actual utility settlements.
- Sampling current uncertainty is a causal recourse replay, with limited topology and a single modeled EV charging pool. It does not implement a complete CityLearn simulator.
- Ridge and PPO are experimental synthetic-data baselines. INT8 was unsupported for the selected model graph. PPO was slower economically than the baselines.
- Four-dimensional authoring detail in the Energy Fibres brief was adapted to a real GridFlex console. The procedural shader and Canvas fallback approximate the original fan, wall, brush, ring and fly-through motion profiles.
- Public hosting, actual testnet registration, independent validators and production-grade uptime remain separate from local evidence. Read [blockers](../BLOCKERS.md).

- The hosted account lifecycle uses a Supabase session token supplied by the operator. Enterprise role administration, richer site topology, independently hosted validator diversity and end-to-end cloud testing remain open.
The optional campus verifier uses balanced AC and defined site topology. Other scenarios use a single-bus energy balance. The published causal forecast study is synthetic and its simple forecast update increased error on the measured day even though the final dispatch passed feasibility. Hosted Supabase publication and reachability across independent operators need an authorized real deployment.
