# Anti-cheating evaluation

The validator ignores miner-supplied cost and emissions, checks raw interval dispatch, recomputes power and service limits and audits hidden realizations after the round. It stores a SHA-256 commitment to the private seed, then reveals that seed with the scoring report. A deployment can distribute the commitment to an independent observer before dispatch to make the order externally verifiable.

`gridflex.adversarial.suite` runs deterministic input-domain checks for balance, capacity, battery exclusivity/terminal state, EV service, flexible shifts, curtailment, shedding, malicious numeric claims and replay/timeout policy. The test suite exercises job and auth boundaries independently. Duplicate dispatches share weight within each detected group.

A fingerprint is an exact rounded behavior check. It misses near-copying and cannot establish common ownership. Controlled synthetic failures do not quantify mainnet collusion.
