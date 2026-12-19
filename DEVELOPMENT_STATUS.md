# Development status

## Separate event applications · 19 December 2026 IST

The event branch preserves the Bittensor baseline at `b5707ae`. Two new applications reuse its unchanged synthetic archive. [Dispatch Room](https://atharvdhiman-gridflex-dispatch.static.hf.space/) passed the [official Stage 1 checker](https://github.com/cognizant-ai-labs/agentic-web/tree/b33d11b22326668f030ab7496083980b0b6fc5db/conformance) locally and over public HTTPS with scripted model responses. Live model inference remains unverified. [Dispatch Explorer](editions/codestorm/README.md) passed Dart analysis and local browser comparisons. Registration and deployment are separate from contest submission. Neither application controls physical equipment or signs transactions.

Updated 2026-12-19 IST. GridFlex has a public Render demo, Bittensor testnet NetUID 721, signed miner and validator processes, an Energy Fibres landing page, scenario studio, independent dispatch verification, a FastAPI gateway and worker, SQLite storage, tested PostgreSQL migrations, an ONNX registry and an interactive digital twin. The notes below follow the order of development.

## Production verification and monitoring · 19 December 2026 IST

The [five-minute load test](docs/SCALABILITY_REPORT.md#five-minutes-with-100-simulated-miners) verified 23,900 of 23,900 replies from 100 simulated GridAlpha services on one machine. The Render leaderboard showed both actual hosted profiles and passed ten additional UI cases with controlled feeds.

[Render](https://gridflex-protocol.onrender.com/console/evidence/) deployed `ee71dc9` on its existing Free service. Eight HTTP deployment checks and the 320 and 1366 px interaction tests passed against production. The [browser edition](https://atharvdhiman-gridflex-protocol.static.hf.space/console/evidence/index.html) ran simulations at 360 and 1440 px with API access blocked. [CI](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/50464639881) passed all four jobs including 44 browser tests. [A second recovery run](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/50464640871) passed both Linux versions and signed replay.

The public worker [reported 120 valid replies](docs/CONTINUITY.md#what-the-public-worker-reported-during-the-release) across 60 stored off-chain rounds. The [external monitoring sample](docs/NETWORK_OPERATIONS.md#measured-ten-minute-coverage) covers 288 ten-minute slots. All were triggered and 285 succeeded. Two attempts stopped at checkout and one readiness request timed out. The workflow now allows a second checkout and the public checker retries a dropped connection once. Six offline workflow cases verified selection of the correct folder and failure propagation. Local tests passed 296 with four platform or SDK skips. The monitoring change does not affect the worker image, timers, credentials or web deployment.

## Evidence lab and worker rollout · 19 December 2026 IST

The [interactive evidence view](apps/web/components/evidence-lab.tsx) compares a signed process recovery, [180 held-out synthetic cases](docs/HELDOUT_DISPATCH.md), [equivalent-plan weights](docs/REWARD_POLICY.md) and [historical household load](docs/SITE_ECONOMICS.md). The household example fails the assumed €5 monthly fee. No field savings, paying customers or independent operators are claimed. The owner retained the two existing GitHub invitations.

[Cloud reproduction](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/50463099031) verified the five outage stages and 100 simulated peers on each of two hosted runners. A third job replayed both signed pairs per host and the original testnet messages. [Archived measurements and limitations](docs/CONTINUITY.md). The [worker release](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/50463188831) passed [CI](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/50463098428). Altare installed revision `5ab59eb` without changing the original volume or certificate. After a brief HTTP 503 during installation, the service started automatically. The monitor reported the new revision and two verified replies at observed testnet blocks 8,693,631 and 8,693,646. These were off-chain evaluations. No Discord link, paid upgrade or blockchain transaction occurred.

Local Python tests passed 288 with four platform or SDK skips. Linux ran 67 worker and monitoring tests successfully. The original signed round replay verified four signatures and two plans. The new evidence view passed 320 and 1366 px tests, including both-solver outage and fee sensitivity. The static export also passed the advisory and recovery UI test. Rebuild its compact data with `python -m scripts.build_evidence` after approved benchmark refreshes.

## HackQuest working prototype · 18 December 2026 IST

The [GridFlex Protocol project](https://www.hackquest.io/projects/GridFlex-Protocol) is saved on HackQuest. The portal shows **Meets Entry Standard**. The project includes the logo, three gallery images, public demo, repository, film, pitch and testnet evidence. It distinguishes the single-operator testnet round from the recurring synthetic off-chain rounds.

The [event](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon) still offers submission. No event receipt or organizer decision has been verified. The general form requires a wallet address and does not specify a network. Reuse the existing project and check for a receipt before submitting. The working prototype deadline is 22 December 2026 at 21:29 IST.

## Account access and pilot preparation · 17 December 2026 IST

GitHub sign-in is live on [Render](https://gridflex-protocol.onrender.com/console/workspace/) and the [static Space](https://atharvdhiman-gridflex-protocol.static.hf.space/console/workspace/index.html). The [workspace](docs/PRIVATE_WORKSPACE.md) checks provider availability, uses an exact redirect for each host, drops GitHub credentials before persisting the Supabase session and clears a pending GitHub flow before email signup or recovery. GitHub requested read-only email access. Email delivery remains limited to the project team.

One real account saved a synthetic campus simulation on the Space, signed out and reopened it on Render after a fresh login. Seed 721, baseline $237.03, plan $211.20 and peak 50.6 kW matched. Deleting the temporary copy and reloading returned the account to zero saves. Both sites were signed out. This was a cross-origin check in one browser. Separate accounts were tested with fixtures only.

[Release CI](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49980609776) passed all four jobs. The local production build passed 41 browser tests and the static export passed eight workspace tests. The [release check](apps/web/scripts/check-public-release.mjs) with `--require-github` passed on both hosts at widths of 320 and 1366 pixels, including the sign-in button, guest link and video playback. All eight Render HTTP probes passed.

The public [operator invitation](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/issues/1) and [read-only site invitation](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/issues/2) are open. The [local collector](docs/METER_PILOT.md) checks interval coverage and freshness before simulating a battery schedule. The Python suite passed 238 tests with four skips, including 21 new pilot tests using synthetic inputs. No volunteer, live site or additional operator has been verified.

The Federation inquiry remains unanswered. The [prototype checkpoint](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon) closes on 22 December 2026 at 21:29 IST. Submission awaits eligibility confirmation. A local reminder is scheduled for 1 March 2027 at 11:00 IST to review worker authorization and the Actions credential. No renewal, additional chain transaction or paid upgrade occurred.

## Independent trial preparation · 17 December 2026 IST

The [trial CLI](docs/INDEPENDENT_TRIAL.md) can limit a single evaluation to approved miners with `--only-peers`. It uses isolated scores and a separate evidence path, and blocks on-chain submission. Fifteen mocked tests covered these boundaries. No new independent miner, validator or field site participated. The [renewal calendar](docs/gridflex-renewals.ics) is an importable reminder for the owner. Signing keys remain on the original computer.

The local Python suite passed 217 checks with four skips. [Release CI](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49884877858) passed for the updated player. The [browser release check](apps/web/scripts/check-public-release.mjs) passed against both Render and Hugging Face at 320 and 1366 pixels. The film played in Full HD, sought to the closing sequence and stopped on close. The private sign-in form and guest navigation loaded on both hosts.

## Hosted verification and meter replay · 17 December 2026 IST

Supabase recorded a fixed dispatch at [00:44:01 IST](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49881754301) and another at [00:54:01 IST](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49883860329). The stored run IDs matched two successful GitHub `workflow_dispatch` events created 600 seconds apart. The ten most recent five-minute worker checks also passed. Future runner start times can vary.

Render and the static Space both serve the new workspace, configuration and browser solver. [All four CI jobs](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49883185486) and all eight Render HTTP probes passed. An early tap on the original server-rendered film button could precede React startup. The first paint now serves a direct link until the inline player is ready.

The [meter replay](docs/METER_REPLAY.md) uses 38,880 historical readings and two hypothetical rates. The time-of-use model cost €13.19 less over 27 days, while the mean daily peak rose from 3.71 to 4.31 kW. The flat-rate model showed no cost difference. These are simulated outcomes for one historical load.

## Cloud workspace and fixed monitoring slots · 17 December 2026 IST

The dedicated Supabase Free project now stores up to 50 [private simulations](docs/PRIVATE_WORKSPACE.md) per confirmed account. The hosted read-only SQL checks confirmed the single owner policy, four restricted functions and existing gateway grants. Real calculations ran on the device at 320 and 1400 pixels using simulated sign-in and storage in the UI tests. The 35 browser tests passed. Disposable PostgreSQL tests verified isolation between two users, anonymous denial and a 50-save limit under 64 simultaneous requests. Real user sign-in and cross-device recovery still require a confirmed account. The guest API remains separate.

The [ten-minute timer](docs/SUPABASE.md#github-actions-backup) now dispatches on every reserved slot. Previously a delayed native event could suppress a scheduled dispatch. The existing timer, history and independent five-minute worker checks remain in place. Local PostgreSQL tests covered fresh setup, upgrades, duplicate suppression and failed requests.

The [film deployment](https://gridflex-protocol.onrender.com/gridflex-testnet-721.mp4) at commit `78cdf49` passed [CI](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49880966092). The copy served by Render matched all 43,935,577 bytes of the local video and responded correctly to range requests at the start, middle and end.

## Showcase release · 17 December 2026 IST

The home page now has a mobile-friendly film player. It loads the 43.94 MB narrated copy on demand, pauses the background animation during playback and links to the [public MP4](apps/web/public/gridflex-testnet-721.mp4). The console walkthrough links to the same file. The recording includes captions, with an [English transcript](apps/web/public/gridflex.en.vtt) also available. The [HackQuest schedule](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon) lists 22 December at 21:29 IST for the prototype and 19 January 2027 at 21:29 IST for the final submission.

## Local narrated showcase · 16 December 2026 IST

The local `showcase/` folder contains a 2 minute 43 second Full HD master, a smaller sharing copy, a cover image and English SRT captions. The film uses original music, synthetic English narration and application footage. It distinguishes the Riverbank simulation and [105-scenario benchmark](docs/FINAL_BENCHMARK_REPORT.md) from recorded Bittensor testnet evidence and the single operator's off-chain leaderboard. The earlier video was still online at the time of local export.

Both MP4s decoded through all 4,876 frames at 30 fps. The master measured −15.74 LUFS and the sharing copy measured −15.77 LUFS. Neither audio track clipped. Both closing QR codes decoded to the [public demo](https://gridflex-protocol.onrender.com/).

## GitHub timer backup · 16 December 2026 IST

The [Supabase Free backup](docs/SUPABASE.md#github-actions-backup) triggered two successful GitHub Actions checks exactly 600 seconds apart. Supabase cron runs 43 and 46 recorded the same GitHub run IDs as the [00:44:01 IST check](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49624651125) and [00:54:01 IST check](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49626712631). Both reported two verified replies at observed testnet blocks 8,668,139 and 8,668,200 respectively. Neither wrote to the chain.

GitHub recorded both runs as `workflow_dispatch`. The native timer remained enabled with zero `schedule` events at 00:54 IST. The first four backup checks reported `waiting_for_vault` before setup completed at 00:38 IST. The independent five-minute worker probe remains active.

The [manual dispatch test](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49616360900) reported two verified replies at block 8,667,939. [All four CI jobs](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49616012997) passed. Disposable PostgreSQL 18 tests with mocked HTTP verified fresh and stale runs, duplicate suppression, missing credentials and redacted failures. These tests establish dispatch behavior separately from timer delivery.

## External timer verification · 15 December 2026 IST

The [documentation CI run](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49594720945) stopped during browser installation when an unrelated Microsoft apt feed returned HTTP 403. The frontend job now uses the Ubuntu 24.04 hosted runner's existing browser libraries and installs the Chromium version selected by the locked Playwright package.

The [recovery image](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49593448466) is deployed on Altare. The worker reported source revision `c4ed332`. The first verified pair at block 8,667,429 prompted a passing sample 15 seconds after its startup sample. Supabase ran every five minutes from 21:35 through 22:20 IST. Nine of the ten checks passed, including the two after the incident. The [GitHub push check](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49593448134), [manual workflow test](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49592940231) and [CI](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49593448296) passed. As of 22:20 IST GitHub had recorded no schedule events.

At 22:10 IST the [GitHub push check](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49592272115) and Supabase run 8 both detected a real worker readiness failure. Both individual miners remained ready. The validator logged a runtime error without enough detail to determine its cause. The next verified round was observed at testnet block 8,667,390. A manual check of the new timer workflow also succeeded. This manual run does not establish cron execution.

The worker now distinguishes temporary transport problems from unverified replies. It pauses on failure, logs the stage and uses one early retry after 12 seconds for selected transport errors. It rechecks authorization and the roster, restores the last persisted scores and issues a fresh challenge for the same scenario after a transient reply failure. The monitor probes when the worker pauses or returns online and invalidates obsolete passing samples immediately. Tests passed with warnings treated as errors on Linux (223) and Windows (198 with four platform or optional skips).

Supabase recorded seven consecutive successful executions of `gridflex-721-health` from 21:35 through 22:05 IST. The [verification query](scripts/verify_worker_monitor.sql) now includes the interval between runs and the first error line on failure. The GitHub workflow had only push and manual runs. A [dedicated scheduled workflow](.github/workflows/energy-schedule.yml) now invokes the existing read-only check on its own schedule. Only a GitHub run with the schedule event confirms that timer.

## Outage scheduling and health checks · 15 December 2026 IST

The dedicated Supabase Free project now probes the worker over public HTTPS every five minutes. The first [scheduled database check](docs/SUPABASE.md#external-worker-monitoring) succeeded at 16:05 UTC on 15 December. The [GitHub push check](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49583304513) and [all four CI jobs](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49583303991) also passed. GitHub had no recorded schedule-triggered runs at the time of this check. Both public dashboards showed the passing one-minute worker check and two verified replies at a 320-pixel width. All eight Render checks passed.

The Singapore worker now reports [source revision b3fdce0](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/commit/b3fdce0082b9313198ef147ff1cf16865ee04bee) from the [published image](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49581965189). The original session addresses and 60-entry history survived the update. The first local probe observed the validator starting. The next probe passed 60 seconds later with both miners ready and two verified replies at observed testnet block 8,667,179. The public leaderboard displays this worker check separately from the live scores. All 32 Chromium tests passed. The browser-only edition ran both solver modes without API calls, and 23 routes fit four test viewport sizes.

GridAlpha and EcoMind shift flexible demand away from a continuous outage and reserve battery energy for critical demand. Their tariff and carbon priorities remain distinct. RollingReserve retains the flexible schedule between optimization windows. A fresh run of the extended 105-case simulation passed all 735 proposals. The earlier 21 rejections remain part of the original review. The validator rules and recorded results are unchanged. Infeasible cases can still fail.

The worker now checks both local miner readiness routes and the validator once a minute. The external HTTPS monitor has a ten-minute cron configuration and checks main pushes. Its [first automatic push check](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49581079937) succeeded. A separate renewal warning begins 14 days before expiry. The test client uses a development-only dependency. With warnings treated as errors, Linux passed 213 tests and Windows passed 188 with four optional or Linux-specific skips.

## Reliability review · 15 December 2026 IST

Concurrent local simulations now wait for the inline worker. Polling can recover an expired job lease, and a remote worker discards a stale completion without exiting. The API rejects empty idempotency keys and accepts EV schedules that exactly fill their charging window within floating-point precision.

The digital twin assigns demand to the selected building. The outage editor reports the midnight cutoff, the cost form checks input bounds and changing inputs clears old results. Public simulations can run with browser storage disabled. The round viewer labels missing signature verdicts as unavailable. The live feed checks rewards and proposed weight totals, including zero credit for rejected schedules. Only the derived browser archive changed. The original captures are unchanged.

The full Linux suite passed 199 tests. Windows passed 174 tests and skipped four Linux or optional subnet checks covered on Linux. All 31 Chromium tests passed. A disposable PostgreSQL instance passed the migration, lease and publication checks. No new chain transactions were submitted.

In a separate 105-scenario simulation both hosted strategies, PowerX and LinearDispatch, produced valid schedules in all 105 cases. Across seven outage scenarios the validator rejected 21 of the 735 total proposals and awarded them zero reward. GridAlpha and EcoMind fell back to a baseline that missed critical demand. RollingReserve kept flexible demand in place and shed more load than allowed.

## Animation performance · 15 December 2026 IST

The globe rotates around a fixed centre. The Solar, Storage and EV links share the globe's rotation and stay 120° apart with upright symbols and captions. Hover or keyboard focus holds the rotation steady for selection. Horizontal pointer movement turns the surface, and vertical movement tilts the surface and orbit. On pointer exit, the globe eases back to its idle rotation. Touch scrolling does not steer the globe, and Pause and reduced motion stop the animation.

The globe follows the display refresh cycle. It caches the projected shell and particle background at the current resolution and interpolates moving glints between samples. Pointer position adjusts the tilt independently of the animation clock. The scroll sequence compiles and paints WebGL in a worker where supported. It keeps only the latest pending frame and has a separate 2D fallback. Hidden tabs, paused scenes and stationary scroll-only chapters stop requesting frames.

In a local Chromium test on AMD graphics at 1440 × 900, the median interval between globe paints fell from 33.3 ms to 16.7 ms. The 390 × 844 emulated viewport showed the same change. These are local results from a 60 Hz test loop. Software rendering still showed an occasional startup delay. The story tests check redraws against browser frames, pause behavior and navigation without worker or WebGL support.

After sustained slow frames, the animated bands use fewer samples and a lower backing resolution for the rest of the visit. In the emulated mobile viewport with hardware acceleration disabled and 4× CPU throttling, the globe settled at about 50 paints per second with this adjustment, up from about 17 in the same test without it.

## Energy globe and console refresh · 15 December 2026 IST

The landing page now projects animated fibres onto a sphere, with shortcuts to forecasting, battery and EV tools. The globe is illustrative. The four scroll chapters retain the WebGL sequence and a 2D fallback. A motion control follows the system preference by default, and the compact navigation includes keyboard controls.

The console projects the selected and baseline dispatch schedules onto a wireframe. Only the two boundary curves are schedules. The four metric traces use the scenario intervals, and the energy chart lets viewers hide individual series. The live page uses a common reward scale for up to 18 recent off-chain rounds, with a signature count, validator permit and selectable miner highlights. Proposed weights remain distinct from settled weights. No worker, chain settings or stored evidence changed.

Local Chromium checks covered the four chapters, keyboard and touch navigation, the fallback without WebGL, chart visibility and live feed handling. The 24 browser tests passed, including 320-pixel portrait and 844-pixel landscape layouts.

## Hosted dashboard and storage · 15 December 2026 IST

The worker now includes stored proposed weights in history. The latest signed pair can also include a challenge digest, six reward contributions and allowlisted rejection reasons. The worker omits private inputs and raw exception text. A 93-test Linux run covered the hosted path, signing and the availability monitor. A separate read-only chain check at finalized head 8,664,619 confirmed the original commitment and reveal. The new [archive import](docs/SUPABASE.md#optional-public-evidence-import) preserved one copy of the original records across repeated imports in a disposable database.

The [Hugging Face leaderboard](https://atharvdhiman-gridflex-protocol.static.hf.space/console/live/index.html) and [Render leaderboard](https://gridflex-protocol.onrender.com/console/live/) both displayed two verified replies over public HTTPS. The Render mobile check at 320 CSS pixels showed no horizontal overflow. Seven browser tests, [all four CI jobs](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49486101214), the [external read-only check](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49486101660) and eight Render smoke checks passed. The workflow is configured to check availability twice per hour. At review time, only manually triggered runs appeared in its history.

The [Mumbai Supabase Free installation](docs/SUPABASE.md) passed the hosted access audit for 19 RLS tables, 12 read policies, 9 indexes, 10 service RPCs and the audit sequence. A separate read returned one archived testnet round, one receipt, two miner responses, two validations, five model manifests, one measured benchmark manifest and zero new validator publications. No gateway service secret was copied into a public application. User scenarios and anonymous simulation results are outside this import. Workspace endpoints now accept bearer credentials through headers only. The local access token applies only to the local profile.

The new [Supabase installation and access checks](docs/SUPABASE.md) cover the dedicated Free project. The temporary PostgreSQL 18 suite tested fresh, overprivileged and populated schemas. The dashboard reads directly from the worker. Public Render simulation jobs use temporary storage.

## Project scope · 15 December 2026 IST

GridFlex targets Track 1, Build a Subnet, in the Bittensor Global Hackathon. The project code, architecture, deployment checklist and [submission materials](hackathon/FINAL_SUBMISSION_CHECKLIST.md) now cover the energy application and its Bittensor subnet. The [NetUID 721 evidence](hackathon/TESTNET_EVIDENCE.md) records the public testnet round. Recurring hosted evaluations use a separate off-chain profile.

## Public energy endpoints · 15 December 2026 IST

The compact worker now supports two opt-in HTTP solver paths and a read-only monitor for NetUID 721. The request gate checks signed validator challenges and a fresh observation of the expected testnet roster. The monitor retains up to 60 aggregate rounds. Tests with disposable keys exercised valid signed requests, rejected unauthenticated and repeated requests, paused operation and verified that the public response excludes private credentials. These deployment checks are separate from the recorded on-chain reveal.

The [live leaderboard and validator monitor](https://atharvdhiman-gridflex-protocol.static.hf.space/console/live/index.html) reads the [public feed](https://gridflex-energy.go.altare.global/v1/live). The Altare worker reached [LinearDispatch · UID 1](https://gridflex-energy.go.altare.global/miners/1) and [PowerX · UID 2](https://gridflex-energy.go.altare.global/miners/2) over public HTTPS and verified two replies in each of the rounds at observed testnet blocks 8,664,518 and 8,664,534. Both health checks returned HTTP 200 and both unsigned dispatch attempts returned HTTP 401. The first retained round at 8,664,504 used internal transport before switching to public HTTPS. The on-screen connection label describes the current configuration. The chart shows up to 60 rounds and refreshes every 30 seconds. Automated browser tests also cover outages, stale results and narrow screens.

## Compact energy worker · 15 December 2026 IST

The initial Singapore deployment on Altare Always Free ran LinearDispatch, PowerX and one validator in the same private worker. It has a 1 GiB memory limit, a 75% CPU limit and a 4 GiB disk with persistent storage at `/data`. After the configuration restart, two consecutive rounds observed testnet blocks 8,664,154 and 8,664,170. Both rounds verified two signed replies and found both schedules feasible. These are operator observations of off-chain work. This initial configuration did not expose ports. Public HTTPS is now enabled as described above. Chain access remains read-only.

All three Altare session addresses differ from the Railway sessions. The Altare certificate expires on 15 March 2027 at 11:20:13 IST. The registered private keys remain on the signing computer. [Operating instructions](docs/NETWORK_OPERATIONS.md#altare-always-free) cover recovery, renewal and the provider's availability limits.

The manual [container release workflow](.github/workflows/energy-image.yml) builds the off-chain worker without credentials, checks that restarting with the same volume retains the same three session addresses, then publishes the tested image by commit. Each new deployment needs a separate empty data volume and an operator-signed authorization for that host. The image includes no paired session or wallet.

The compact worker was deployed on Railway's verified trial on 15 December. The first hosted round observed testnet block 8,663,870 and verified both LinearDispatch and PowerX responses. Its records are private, single-operator off-chain evaluations. The server received a public certificate that expires on 15 March 2027 at 10:26 IST. No registered private key was uploaded. Runtime depends on remaining free allowances and the provider's [trial transition](https://docs.railway.com/pricing/free-plan).

The [delegated worker](docs/NETWORK_OPERATIONS.md#compact-worker-with-delegated-signing) fits two signed solver services and one evaluator into a single process. The registered keys stay with the operator. The host can use only new session identities for off-chain dispatch. Each cycle checks the registered public roster and permits. The default private configuration keeps just the most recent private checkpoint, outside the public evidence archive.

Linux tests exercised 12 rounds using simulated membership and disposable keys, with 24 verified replies. Sampled process RSS ranged from 141.8 to 145.4 MiB. These observations describe a local test, exclude live RPC overhead and do not predict cloud billing. The deployment guide explains renewal, usage limits and the separation between delegated evaluation and public testnet settlement.

## Private testnet services · 15 December 2026 IST

The [single-server configuration](docs/NETWORK_OPERATIONS.md#private-gridflex-721-services) separates both miners and the validator into three containers. It uses signed requests over private Unix sockets. Scoring has no transaction path. A read-only preflight observed the three expected identities and UID 0's validator permit on the official testnet at block 8,663,723. A separate Linux simulation verified four signed responses across two rounds, killed and restarted one miner, and checked that score history survived. The simulation uses disposable development keys.

The three-container profile remains undeployed. It would require a separately approved environment for registered signing keys. The active compact worker uses the delegated profile above. Neither profile advertises public miner endpoints or submits weights.

## Browser hosting · 15 December 2026 IST

The [Hugging Face Static Space](https://huggingface.co/spaces/AtharvDhiman/gridflex-protocol) serves an independent [browser edition](https://atharvdhiman-gridflex-protocol.static.hf.space/). A dedicated WebAssembly worker runs GridFlex's Python simulation, cost analysis and dispatch checks. The larger SciPy download is reserved for full optimization. The generated archive keeps the two recorded networks separate. The lightweight Render build has a link to the browser optimizer.

Hosted Chromium checks ran two strategies at 360 px and six at 1440 px with API access blocked. All 24 controlled probes passed, both round histories loaded and the latest simulation was recoverable in the same tab. At 390 px we checked refresh, history navigation, ONNX inference and a read-only testnet comparison. The block hashes, owner, three keys and weights matched at finalized block 8,663,609. Screen widths were emulated. No private keys or persistent miner services are present on the Space.

## Verified evidence

- Frontend production build and TypeScript checks succeeded. Python verification ran 13 tests. Playwright ran five browser flows covering the scroll story, saved scenarios, scoring, exports, adversarial cases, WASM inference, twin playback and mobile navigation. A separate production sweep returned HTTP 200 for all 21 console pages and rendered the landing in software-backed WebGL2.
- The synthetic benchmark covers 105 scenarios and five strategies with 24/24 controlled dispatch probes. Mean paired cost was $252.00 for business-as-usual, $208.27 for central HiGHS and $207.61 for the selected strategy. The marginal gap to central optimization does not isolate a decentralization benefit.
- Seven independent CityLearn profile slices passed the GridFlex energy verifier. The result uses a GridFlex-adapted electric bus and does not reproduce full CityLearn physics.
- Five FP32 models passed ONNX export validation and CPU parity. Browser WASM ran in Playwright. Experimental PPO passed feasibility in 30 held-out runs and averaged $290.23, above both cost baselines.
- PostgreSQL 18 applied the migration and verified tenant row isolation, exclusive leases and rejection of unauthorized worker RPC. The API-only preview served 288 loopback requests and finished at 16.02 MiB RSS. At eight concurrent requests, observed p95 latency was 24.07 ms on this host.
- Bittensor SDK and CLI 11.3.11 ran in WSL. Official testnet preflight returned 1 test TAO at block 8,649,679. The isolated Subtensor v501 chain produced blocks, created and activated local NetUID 2 and registered two miner hotkeys. Signed HTTP calls including nonce replay rejection passed. The local validator and two miner services completed a signed round. Weight extrinsic 104-0010 finalized and a separate chain read at block 108 verified the stored weights for UIDs 1 and 2. All local roles were run on one machine. See `benchmarks/localnet/`.
- The [48-second captioned walkthrough](artifacts/gridflex-walkthrough.webm) and the [three-minute script](hackathon/DEMO_VIDEO_SCRIPT.md) are available.

## External requirements

Check [current public testnet evidence](hackathon/TESTNET_EVIDENCE.md) and [remaining owner actions](REMAINING_OWNER_ACTIONS.md). Organizer confirmation of eligibility after the proposal checkpoint remains open.

## Next action

Review [blockers](BLOCKERS.md), the [judging matrix](hackathon/JUDGING_CRITERIA_MATRIX.md) and [final checklist](hackathon/FINAL_SUBMISSION_CHECKLIST.md).

## Mobile preview update

The temporary public preview now serves the responsive frontend. The phone layout includes bottom navigation, a keyboard-accessible workspace drawer, single-column narrow forms, touch-sized controls, responsive chart legends and twin playback. The landing accommodates short and landscape viewports and device safe areas.

Production build and all eight Playwright tests passed. Touch layouts were tested at 320×568, 390×844 and 844×390. A separate iPhone 13 emulation ran a new simulation from the public link, displayed the verified result and reported no horizontal document overflow or page errors. The preview uses the isolated simulation API and remains dependent on the local tunnel.

## Render Free deployment

The [GridFlex public demo](https://gridflex-protocol.onrender.com/) is hosted on a Render Free Docker web service in Singapore. The initial deploy `dep-dcf51bt6e07s73bjoel0` ran commit `f6a39ab` from the private GitHub source repository. Render health checks returned HTTP 200. A mobile browser loaded the live frontend, ran a fresh scenario, and displayed the verified EcoMind result. The network endpoint identified the deployment as `public-demo`.

The `render-preview` profile uses ephemeral, browser-isolated jobs. It serves recorded benchmarks and the model registry, with ONNX inference available in the browser. The full optimizer, saved workspaces and public testnet registration remain separate. No paid services were provisioned for this deployment.

Live desktop browser checks verified ONNX WebAssembly inference and passed 24 of 24 feasibility probes. The Render process reported 55.51 MiB RSS after the smoke tests.

## Interface refresh

Updated 2026-12-14. The Energy Fibres landing has larger typography, chapter navigation and a dispatch profile drawn from the recorded simulation. The console adds a baseline comparison for cost, peak import and emissions, a validator reward gauge and workspace search with Ctrl+K or Command+K. The mobile console keeps its bottom navigation and uses a compact header and search.

The production static export, lint and TypeScript checks passed. All nine Playwright flows passed locally, including keyboard search, verification, WASM inference, exports and the 320×568, 390×844 and 844×390 touch layouts.

Render deploy `dep-dcflqtlg1s2s73b2fth0` is live on commit `6633eef`. Browser checks confirmed the refreshed landing and console at desktop and phone widths, workspace search on both layouts, and a fresh 24-interval mobile simulation. Browser ONNX inference and all 24 feasibility probes also passed on this release.

## Bittensor subnet operations

The 14 December refresh introduced signed challenge digests, recurring validator rounds, hotkey-aware weights, a paginated audit ledger, individual Attack Lab cases, benchmark exports and the GridFlex logo. The dashboard reads sanitized round summaries from the separate validator ledger. The Render demo uses its lightweight simulation profile.

The extended synthetic benchmark compared seven strategies on 105 paired scenarios. Mean cost was $252.00 for business-as-usual, $208.27 for central HiGHS and $207.40 for verified competitive selection. All 24 feasibility probes passed. LinearDispatch verified on 105 scenarios and RollingReserve on 98. The separate CityLearn rerun verified seven slices. The one-host signed scale test verified all responses in samples of up to 100 simulated miners.

Bittensor localnet returned signed, verified schedules from two registered hotkeys at NetUID 2, block 605. The current official Bittensor testnet preflight read block 8,656,264 and a 1 test TAO creation quote. Three independent OS processes competed in a separate off-chain signed test. No new chain mutation was submitted.

Render deployment `dep-dcfmi329lscs739eu5j0` served commit `034630f`. The updated logo and favicon, mobile individual check, benchmark CSV, full 24-check suite, WASM inference and fresh mobile simulation were verified against the public URL. The local release checks passed 18 Python tests and nine browser tests. See [implementation status](IMPLEMENTATION_STATUS.md) and [blockers](BLOCKERS.md).

## Final engineering revision

The owner approved making the GitHub source public. Anonymous metadata verified public visibility. This revision adds replay of scoped historical rounds, stable hotkey scoring, settlement crash protection, signed publication authentication, optional AC validation, a causal forecast replay and reproducible final benchmarks. The strict receipt verifier reported unavailable historical state for the archived local extrinsic. The recorded receipt and original readback were preserved.

Verification recorded 36 Python tests, 10 Playwright tests, standalone and static production builds, and both migrations in an isolated PostgreSQL 18 instance. Localnet produced new signed results at NetUID 2, block 1321. The official read-only testnet check observed finalized block 8,660,109 before the registration of NetUID 721.

[Final test report](FINAL_TEST_REPORT.md) · [Deployment status](FINAL_DEPLOYMENT_STATUS.md) · [Remaining owner actions](REMAINING_OWNER_ACTIONS.md)

Render deploy `dep-dcg1i7o473hc73ac6cig` serves the final application revision `e8a9f52`. The public console verified historical replay and audit CSV on desktop and phone. Its live network status still identifies the public-demo profile.

## Public testnet funding check · 14 December 2026

An isolated test wallet outside the repository passed local signature checks for the owner, validator and two miner keys. These are local credentials. This step did not register any participant on the public network.

The SDK 11.3.11 public-key preview read a creation cost of 1,000,000,000 RAO and a zero balance at finalized testnet block 8,660,233. The contemporaneous fee estimate was 1,731,779 RAO. With a 500 RAO account reserve, the target balance was 1.001732279 test TAO. This estimate changes with chain conditions. The separate ownership lookup at finalized block 8,660,245 found no matching subnet. No registration or activation was submitted in these checks.

The testnet preflight reports the shortfall in integer RAO. The subnet inspection wrapper now passes the NetUID positionally to the pinned CLI. All 49 Python tests passed with the grid dependency group. See the [testnet guide](docs/TESTNET_GUIDE.md) for free funding options and the public-only quote command.

## Public testnet funding received · 14 December 2026

Two free community faucet transfers finalized at `8660261-0009` and `8660288-0008`. The testnet account received 2 test TAO in total. The initial registration returned a pre-inclusion rate limit with no receipt ID. A separate chain read confirmed nonce 0, full balance and no assigned subnet. The chain's global registration interval was 720 blocks following block 8,660,028. At finalized block 8,660,305 the next eligible block was 8,660,748. This observation is historical and does not reserve a slot.

Preflight now reports the global window separately from the funds check. The direct registration verifier checks finalized inclusion and matching ownership. The expanded Python suite passed 57 tests.

## NetUID 721 activated · 15 December 2026 IST

GridFlex registered on the official Bittensor testnet in block 8,660,749. The early read after inclusion did not confirm ownership. Independent RPC reads at the registration block and at finalized block 8,660,751 matched both public owner keys and the creation event. Activation finalized in block 8,660,779 and the first emission block was 8,660,780. The on-chain profile contains the project name, public GitHub repository and Render link.

After owner approval, the subnet enabled proof-of-work admission and registered two locally operated miner keys as UIDs 1 and 2. Both registrations cost zero. The owner used 1 test TAO for creation and 0.002067100 test TAO for fees. The balance at block 8,660,800 was 0.997932900 test TAO. Personal spending was ₹0.

The [deployment record](benchmarks/testnet/deployment-721.json) links all eight finalized transactions. The console separates these recorded facts from the live snapshot and simulation. At finalized block 8,660,804 UID 0 had no validator permit. The temporary localnet test nodes were stopped after the local runs. Their ledger and original receipts are preserved.

## Public HTTPS and historical verification · 15 December 2026 IST

Render Free deployment `dep-dcg3iudbedkc73b7sj7g` ran commit `c83acbb`. [All four CI jobs](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49364214129), 11 Playwright tests, eight hosted checks and two live viewport checks passed. Registration and deployment downloads matched the generated reports.

The [off-chain connectivity check](benchmarks/testnet/signed-https-721.json) used the registered hotkeys at testnet block 8,660,850. The two temporary HTTPS origins rejected unsigned requests and returned valid, signed synthetic schedules. Both processes and tunnels stopped. This was one operator running two solvers. The public preview can replay recorded testnet and localnet rounds separately.

The new historical verifier binds a timelocked commit to its ciphertext digest, pending queue entry, automatic reveal events and normalized row at the removal block. Signer, fee and proposal checks precede settlement. The signed-round audit checks original request and response bytes at the archived challenge time. Archived latency remains an operator measurement. The 78 Python tests passed, including mismatch and pending-reveal cases.

## First public weight reveal · 15 December 2026 IST

The chain granted UID 0 a permit. The validator checked both registered miners at block 8,661,145. All four signatures and both dispatch scores replayed successfully. Both temporary HTTPS tunnels closed after the signed round. The approved single commit `8661150-0006` cost 0 RAO. The first read encountered a separate System.NewAccount event. The verifier now requires exactly one successful execution outcome while allowing unrelated system events.

The [independent historical check](benchmarks/testnet/weights-721.json) confirmed automatic reveal at block 8,661,474. The maximum absolute weight difference was below 0.000001. The test suite passed 82 Python tests. The console now includes separate local and public round replays, the historical reveal and an optional direct check against a finalized testnet block. No continuing miner service or additional settlement was authorized.

## Render verification of the weight reveal

Release `cc6d19a` ran on Render Free as `dep-dcg5jn2vcj2c73d1qip0`. [All four CI jobs](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49392387356) and all 12 Playwright flows passed. Eight hosted probes returned HTTP 200. Fresh browser contexts at 320, 390, 768 and 1440 pixels verified the registration, activation and weight downloads, checked live finalized blocks 8,661,528 through 8,661,530, replayed both testnet strategies through hour 24 and exported 48 CSV rows. Owner, participants, receipt hashes and weights matched at every width. No page error or horizontal document overflow was observed.

## Captioned testnet walkthrough

Recorded the [three-minute demo](apps/web/public/gridflex-testnet-721.mp4) from the Render site in two browser sessions. It covers a fresh public simulation, scoring sensitivity, 24 validator checks, live RPC comparison at finalized block 8,661,563, a recorded round replay and CSV export. It includes English captions, no audio and 4,500 frames at 25 fps. The [timeline](hackathon/DEMO_VIDEO_SCRIPT.md) distinguishes the simulation from the public chain read. The original 48-second video is preserved.

The [release checks](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/49395374056) passed on `0d2d19c`. Render deployment `dep-dcg5qj2vcj2c73d2gk70` passed [eight HTTP probes](benchmarks/testnet/render-video-721.json) and the four-width readback checks again at finalized blocks 8,661,585 and 8,661,586. The [hosted MP4](https://gridflex-protocol.onrender.com/gridflex-testnet-721.mp4) matched the local SHA-256 digest and supported partial requests. Phone and desktop browsers loaded its 180-second timeline and sought to 02:15.
