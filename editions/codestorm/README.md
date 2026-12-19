# GridFlex dispatch explorer

The Serverpod web application compares 180 [held-out simulated days](../../docs/HELDOUT_DISPATCH.md) recorded by one operator. Filter by building and scenario. Remove one or two leading solvers to see how the mix of winning plans changes. A pair contributes to the cost, peak and emissions differences only when both plans are feasible. The comparison returns no average for an empty set.

The web route `GET /study` computes each selection on demand. For example, try `/study?site=industrial&condition=outage&reference=BusinessAsUsual` to see why an infeasible reference cannot support a savings claim. The UI exposes the corresponding JSON and paired cases. There is no wallet, chain connection, equipment control or database. The full package also serves the browser simulator, which executes in WebAssembly. Public network records in that simulator are archived observations.

## Reproduce locally

Use Python 3, Dart (tested with 3.14.4), Node and the project's Playwright Chromium installation. Start at the repository root. For the full edition, first build the existing standalone site with `npm run build:browser` under `apps/web`. For just the explorer, add `--compact` to the staging command. Compact mode links out to the public browser simulator.

```powershell
python editions/codestorm/prepare.py --name codestorm-check
Set-Location .runtime/codestorm-check
dart pub get --enforce-lockfile
dart analyze
dart run bin/main.dart
```

Open [the local explorer](http://127.0.0.1:48132/). In a second terminal at the repository root run `node editions/codestorm/test.mjs`. Add `--simulator` for the full package to run both solver modes with external requests blocked. The tests compare six aggregates against the published validation data and cover invalid inputs, empty comparisons, mobile and desktop controls, and reset behavior.

## Package separately

Use a fresh staging name for each build. The script verifies the recorded data digest and copies an allowlist of runtime files into a new directory within `.runtime`. The SHA-256 manifest stays beside the directory. The compact edition needs only checked-in assets. The full edition requires a clean public browser export. Browser account services are disabled here.

Only the fresh staged directory is suitable for upload. Keep the repository root, SDK, test scripts, caches, account configuration and manifests outside the package. The local development port configuration is excluded by `.scloudignore`. Serverpod Cloud supplies its own runtime configuration.

## Event and deployment checks

Use the [CodeStorm event console](https://serverpod.dev/to/codestorm-console) and [event quickstart](https://serverpod.dev/to/codestorm-quickstart). Check the [billing terms](https://docs.serverpod.dev/cloud/concepts/plans-and-billing) and event eligibility first. The standard trial has a time limit. Proceed only with confirmed zero cost, no payment method and no paid renewal. Leave the database off.

For an authorized existing cloud project, the [official Cloud CLI](https://docs.serverpod.dev/cloud/getting-started/installation) can target its project ID directly. From the fresh staged directory, use `scloud deploy <project-id> --wet-run --show-files` to [inspect the package](https://docs.serverpod.dev/cloud/concepts/deployments). Verify that `assets/cases.jsonl`, `web/lab` and any bundled simulation files including `python_stdlib.zip` are present. No Flutter build or generated client is needed for these HTTP routes.

An authorized deployment uses `scloud deploy <project-id>` from that directory. Confirm rollout, load the returned **Web** URL, verify `/study` and exercise the simulator before sharing a link. Local tests establish neither cloud deployment nor hackathon submission.
