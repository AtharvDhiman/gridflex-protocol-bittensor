# Blockers and external requirements

## Public publication and deployment

The public demo is deployed on [Render Free](https://gridflex-protocol.onrender.com/). The [GitHub repository](https://github.com/AtharvDhiman/gridflex-protocol-bittensor) is public. [Supabase Free](docs/SUPABASE.md) stores the historical archive and [private workspace saves](docs/PRIVATE_WORKSPACE.md). Private calculations run on the user's device. A separate gateway and worker would be needed to run private calculations in a hosted server queue.

## Official testnet

Funding and registration are complete. GridFlex received 2 free test TAO and [registered NetUID 721](benchmarks/testnet/registration-721.json) at `8660749-0006` on 15 December 2026 IST. Personal spend was ₹0. The [verified public round](hackathon/TESTNET_EVIDENCE.md) used two temporary HTTPS origins and one operator. Those endpoints are closed. The [Altare worker](docs/NETWORK_OPERATIONS.md#altare-always-free) now reaches both solvers over stable public HTTPS and publishes the [live leaderboard and validator monitor](https://atharvdhiman-gridflex-protocol.static.hf.space/console/live/index.html). Independent operators and long-term availability remain unverified. Keep signing keys and recovery material private.

## Competition eligibility

The Federation was contacted on December 15 about eligibility after the missed proposal checkpoint. Await organizer confirmation before submitting the working prototype. The official January 19, 2027 deadline is 23:59 UTC+8, or 21:29 IST. The official listing requires a live public testnet subnet and its NetUID. [Official schedule and requirements](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon)

## Validation environment

The Docker CLI and daemon were absent. Native local and lightweight API setups were exercised. GitHub Actions built and exercised the Docker preview. Hosted schema access checks and historical import passed. End-to-end authenticated hosted jobs remain untested. The landing shader ran in Chromium software-backed WebGL2 after the adaptive quality change. Canvas fallback, responsive layouts and the Three.js twin were also inspected. Hardware-backed performance outside this environment remains unmeasured.
