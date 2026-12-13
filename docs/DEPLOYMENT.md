# Deployment

Use the native setup on Windows or Linux. The app and API bind to loopback in development. The Compose stack publishes loopback ports, persists SQLite and requires a local workspace access token. Set that token in the browser Settings page for the Compose profile.

For an approved public preview, use Vercel project root `apps/web`, set `NEXT_PUBLIC_GRIDFLEX_API`, set matching Render CORS and deploy the free Render service from `render.yaml`. Render Free currently offers 512 MB and 0.1 CPU. Render sleeps idle applications and the project permits that behavior. Vercel Hobby is for personal, noncommercial use. It applies to eligible contest preview usage only. [Render free plans](https://render.com/docs/compute-plans) · [Vercel Hobby](https://vercel.com/docs/plans/hobby)

For persistence, create an approved Free Supabase workspace and apply the SQL migration. Configure `GRIDFLEX_SUPABASE_URL`, anon key and backend-only service key. Public users can read bundled recorded data. To submit a job, send a valid Supabase access token, and run the authorized local worker with the matching API URL and worker token. The browser accepts a session token in Settings. The worker polls an outbound HTTPS service and returns a leased job result.

Use `/health/live`, `/health/ready` and `/health/resources` to measure deployment. Set `GRIDFLEX_CHAIN_SNAPSHOT` to a trusted, periodically replaced JSON snapshot when the host supports the refresh path. Take note of freshness separately from API availability.
