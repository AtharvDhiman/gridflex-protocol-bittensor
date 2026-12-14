# Security

Report security issues privately to the repository maintainers. Provide the affected version, local verification evidence and the expected invariant. Keep credentials, tenant data and wallet material out of public reports.

The [threat model](docs/THREAT_MODEL.md) and [security operations notes](docs/SECURITY.md) document protections and residual exposure. The product is a simulator with no real equipment command path.

Before deploying a new operator environment, validate its network identity, separate the read-only API from node wallets, test tenant and job isolation, and verify that public responses clearly label their sources. Keep private API and worker credentials server-side. Use the opt-in hosted round publication credential separately from the blockchain wallet. Publish only reviewed evidence files. See the [deployment checklist](docs/NETWORK_OPERATIONS.md).
