# Supabase workspace storage

These instructions cover an owner-approved GridFlex project on the Free plan.
Use the SQL editor for the intended project and check its project reference
before applying grants. This database stores authenticated workspace records.
The public miner monitor reads the delegated worker independently.

The public web apps use a [private workspace](PRIVATE_WORKSPACE.md) with a separate schema and four account-scoped RPCs. Apply its migration after the three gateway migrations below. Guest simulations and signed testnet evidence have separate storage.

## External worker monitoring

The dedicated project runs `gridflex-721-health` every five minutes using [Supabase Cron](https://supabase.com/docs/guides/cron). It checks the public readiness URL and then inspects the latest local monitor sample over HTTPS. Both requests must succeed. The sample must report both miners, a ready validator and a passing status, with a timestamp no more than two minutes old. It reads no private wallet, pairing or workspace data. No email or chat delivery is configured.

Use the [read-only run history](../scripts/verify_worker_monitor.sql) in the project SQL editor. Look for an active job with a recent `succeeded` row. A missing run ID means there is no execution evidence. A failed run can indicate a public route problem even if the worker reports healthy local checks. Check the run timestamps for gaps if the database has been paused. The ten rows in the query are a display limit. The database retains its own run history.

The [one-time setup](../scripts/install_worker_monitor.sql) is separate from the workspace migrations. It is already installed on the hosted project. On a new dedicated project, verify that the `gridflex_health` schema and both extensions are absent before installing. The script sets up `http` in a dedicated schema, verifies that client roles have no access, enables `pg_cron` and runs one live check in the installation transaction. It stops on a conflict or failed probe. Do not move a shared extension to install this monitor. Use the project's Cron dashboard to pause or resume the named job.

## GitHub Actions backup

The `gridflex-721-github` job dispatches `energy-schedule.yml` on `main` at UTC minutes 04, 14, 24, 34, 44 and 54. The independent GitHub scheduler can send extra checks. A late GitHub event previously suppressed the next Supabase dispatch, leaving gaps of nearly 19 minutes. The fixed schedule reserves one dispatch per ten-minute slot regardless of GitHub's native events. The five-minute worker probe runs independently.

Run the [timer installer](../scripts/install_github_timer.sql) in the dedicated project's SQL editor to install or upgrade it. It requires the private worker monitoring schema, Vault and the existing five-minute job. An upgrade preserves the original job ID, active or paused state, history, row-level security and Vault entry. It sends no immediate dispatch. A conflicting configuration stops the transaction.

The owner can enable dispatch with a 90-day [fine-grained GitHub token](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens). Select only `AtharvDhiman/gridflex-protocol-bittensor`. Select **Actions → Read and write** plus GitHub's required read-only metadata permission. This grants Actions write access across that repository. Store it only in the project's **Integrations → Vault → Secrets** under `gridflex_721_actions`. Keep it out of SQL, logs, chat, source files and workflow inputs. Replace it in Vault before expiry. Revoke it on GitHub to withdraw access and pause the backup job in Cron if no longer needed.

Use the [timer history query](../scripts/verify_github_timer.sql) in the SQL editor. Look for consecutive successful cron runs with distinct GitHub IDs and `dispatch_gap_seconds` of 600. This measures the spacing of accepted slots. Compare actual creation times and outcomes on GitHub separately. The private table keeps 30 days of decisions. A unique slot key suppresses duplicate calls. An API error fails the job and rolls back its slot. Check GitHub for a run before retrying a timed-out dispatch.

| Decision | What it proves |
| --- | --- |
| `native` | Historical entry from the previous version. A recent native event suppressed that dispatch. |
| `waiting_for_vault` | The timer found no credential and made no HTTP request. |
| `dispatched` | GitHub accepted the [dispatch request](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event) and returned a run ID. Check the run's conclusion separately. |

Open the stored run URL or run `gh run view RUN_ID --json event,displayTitle,createdAt,conclusion,url`. A backup run uses `workflow_dispatch` and includes the UTC slot in its title. Use the run ID from the cron record for attribution. GitHub can still deliver a delayed native run after a backup. Neither service guarantees exact timing.

Run [the offline timer tests](../scripts/test_github_timer.sql) only on a fresh disposable PostgreSQL cluster with TCP disabled. They exercise installation, repeat upgrades, duplicate slot suppression and redacted HTTP errors using mock roles and services.

## Optional public evidence import

After installing the schema, run the command below in the subnet environment.
It checks all four archived signatures, replays the two schedules, cross-checks
the saved testnet receipt and checksums the registered ONNX artifacts. The SQL
contains only public repository data. Run it in the dedicated project's SQL
editor. Repeating the same import keeps existing rows. Conflicting records
abort the transaction. A separate read-only chain check is available through
`python -m scripts.verify_round_721`.

```sh
python -m scripts.export_721_archive --output gridflex-archive.sql
```

The historical record goes into the snapshot, receipt, challenge, response
and validation tables. Model records and the measured benchmark manifest
remain unpublished in this database. The import leaves live validator
publications and user workspaces untouched. No new chain transaction occurs.

## First installation

Run each file separately in the order below. Stop at the first error.

1. Run the [read-only preflight](../scripts/verify_supabase_preflight.sql).
   It checks Supabase Auth, database roles, required privileges and object name
   collisions. Investigate any collision before running migrations.
2. Apply [workspace tables and queue RPCs](../supabase/migrations/202612130001_gridflex.sql).
3. Apply [job history and recorded validator publications](../supabase/migrations/202612140001_round_publications.sql).
4. Apply [hosted privileges](../supabase/migrations/202612150001_hosted_privileges.sql).
5. Run [read-only access verification](../scripts/verify_supabase.sql). Expect
   19 tables with row-level security, 12 read policies, 9 indexes, 10 service
   RPCs and the audit sequence to pass. The check exercises five read RPCs as
   the gateway role without printing tenant records.

For a project already running the first two migrations, confirm their versions
and start at step 4. The first two migrations create objects and cannot be
replayed. The third resets grants for the three API roles and `PUBLIC` on
GridFlex objects. Review any custom grants there first. Project-wide default
privileges and other applications' tables stay unchanged.

**Keep [postgres_test.sql](../scripts/postgres_test.sql) on a disposable local
cluster.** It creates mock roles and users, introduces overbroad grants to
test their removal, and writes synthetic records.

## Check application access

Keep database credentials in the gateway's private configuration. Use only
an individual Supabase Auth access token for a workspace session. Leave
publisher and worker credentials unset unless those services are configured.

Verify that unauthenticated requests to `GET /api/v1/scenarios` return 401.
With a test account, save a synthetic scenario, confirm its ID appears on a
fresh authenticated read and check that another account cannot see it.
Check queue completion separately with a configured job worker. An API health
response alone cannot establish database connectivity or worker availability.

The service role bypasses row-level security. Its core RPCs can insert
scenarios, results, recorded publications and audit events, and claim or
finish jobs. The publication table allows this role to read and insert only.
Anonymous and authenticated clients cannot execute the gateway RPCs or read
publication payloads directly. The API verifies publication authorization
separately from workspace authentication.
