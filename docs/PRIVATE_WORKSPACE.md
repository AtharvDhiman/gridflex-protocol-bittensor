# Private cloud workspace

Open [Workspace on Render](https://gridflex-protocol.onrender.com/console/workspace/)
or the [static workspace](https://atharvdhiman-gridflex-protocol.static.hf.space/console/workspace/index.html).
When **Continue with GitHub** is available, use it to create an account or sign
in. Approve the profile and email request on GitHub and return to GridFlex in
the same tab. Existing confirmed email accounts can also sign in with a password.
Create a scenario, run it on the device and choose
**Save with result**. Use **Save to cloud** to store settings before running. A
save creates a copy, so an earlier result stays available after a tariff change.
Sign in on another device to reopen the copy. Deleting a save removes that
copy from the account.

Each account can keep 50 copies. Each copy has up to 4 KiB of settings and an
optional result of up to 256 KiB, measured as PostgreSQL JSON text. When all
slots are full, the owner can remove an old save to free one. Data survives
browser restarts and Render redeploys while the Supabase project is retained.
Free-plan availability and capacity still apply.

## Storage and provenance

The browser runs the private solver in a WebAssembly worker. Selecting Save sends
the current settings and optional simulation result directly to Supabase. The
database checks the input ranges, result size, simulation label and matching
scenario. Results remain user-provided simulations. The database does not
recompute them or certify their accuracy.

Four RPCs run with the signed-in user's privileges. Row-level security uses
`auth.uid()` and requires a non-anonymous account. The database supplies the
owner, timestamp and ID. An account cannot nominate a different owner.

| RPC | Result |
| --- | --- |
| `gf_workspace_save(p_scenario,p_result)` | A new UUID. The result argument is optional. |
| `gf_workspace_list()` | The account's summaries, most recent first, with a `has_result` flag. |
| `gf_workspace_get(p_id)` | One saved copy, or null if unavailable. |
| `gf_workspace_delete(p_id)` | True when the account removed a copy. |

Each returned record carries `user-simulation` provenance. These RPCs do
not publish validator evidence, change the leaderboard, submit chain writes
or enqueue jobs. The guest demo's temporary job store and the separate
[gateway and worker](SUPABASE.md#check-application-access) have independent
lifecycles. Render's `/health/ready` describes the gateway store only.

## Configure a dedicated deployment

1. Complete the [first three migrations](SUPABASE.md#first-installation) on
   the dedicated project. Run the [workspace migration](../supabase/migrations/202612170001_private_workspace.sql)
   in the same project. Keep `gridflex_workspace` outside the Data API's exposed
   schemas. The four callable functions live in `public`.
2. Run [workspace checks](../scripts/verify_workspace.sql) and
   [existing gateway checks](../scripts/verify_supabase.sql). Both are read-only.
   They verify database grants and isolated reads. They do not register users,
   send email or test a hosted sign-in.
3. Set `apps/web/public/cloud.json` with just `url` (the project's HTTPS origin)
   and `publishableKey` (its `sb_publishable_` key). The file is public.
   Follow [Supabase's key guidance](https://supabase.com/docs/guides/getting-started/api-keys).
   Never include elevated keys, passwords or session tokens.
4. In Supabase Auth, check email/password sign-in, the site URL and the exact
   workspace redirect URL of each deployed frontend before testing confirmation
   or password recovery. Open the link in the same browser that requested it.
   [Default Supabase email delivery](https://supabase.com/docs/guides/auth/auth-smtp)
   is restricted to project team addresses. Existing confirmed users can sign
   in. General registration with email confirmation or password recovery needs
   a configured mail provider. Keep email verification enabled.
5. For an end-to-end test, use two authorized accounts and synthetic data.
   Save under the first account, sign out and confirm the second account
   cannot see the save. Sign back in from a second browser, load the copy,
   compare the settings and result and remove the test copy.

For local database tests, run [postgres_test.sql](../scripts/postgres_test.sql)
only in a disposable empty PostgreSQL cluster. It sets up mock Auth users,
reapplies the workspace migration and runs [workspace fixtures](../scripts/test_workspace.sql)
for ownership, anonymous access, input validation, deletion and capacity.

## Public GitHub sign-in

1. In the dedicated Supabase project, open Authentication and select the
   [GitHub provider](https://supabase.com/docs/guides/auth/social-login/auth-github).
   Copy the displayed HTTPS callback URL ending in `/auth/v1/callback`.
2. Use that URL for the GitHub OAuth app's authorization callback. Put the
   client ID and secret only in the Supabase provider settings and enable
   GitHub. Keep email verification on. No repository permission is needed.
3. Under [Auth redirect URLs](https://supabase.com/docs/guides/auth/redirect-urls),
   allow exactly the two workspace URLs linked above and use the Render workspace
   as the default. The frontend uses the current site's canonical workspace
   path. It ignores arbitrary return destinations.
4. Verify `Continue with GitHub` in a fresh browser session. If it is missing,
   check the connection, provider configuration, browser storage and HTTPS.
   The signed-out page displays the button when Supabase's public settings
   report that GitHub is enabled. Guest use and email sign-in remain independent.
5. Verify a real account using the save and reopen test above before claiming
   a successful end-to-end login. Provider and callback fixtures in browser
   tests exercise the real SDK without contacting GitHub or creating accounts.

The client uses [PKCE](https://supabase.com/docs/guides/auth/sessions/pkce-flow).
It keeps the sign-in flow identifier in the initiating tab and removes the
callback query on return. The workspace stores the Supabase session for the
tab, discards the provider's access and refresh tokens before persistence, and
does not request extra GitHub scopes. It uses Supabase's standard GitHub
[email scope](https://github.com/supabase/auth/blob/master/internal/api/provider/github.go).
The owner can disable public GitHub sign-in from the provider dashboard.

To verify that a release offers the GitHub button without signing in or
creating a record, run these checks from the repository root. Each checks
320 px and 1366 px widths, guest access and demo playback as well.

```sh
node apps/web/scripts/check-public-release.mjs https://gridflex-protocol.onrender.com --require-github
node apps/web/scripts/check-public-release.mjs https://atharvdhiman-gridflex-protocol.static.hf.space --require-github
```
