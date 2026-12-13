# Deployment

Use the native setup on Windows or Linux. The app and API bind to loopback in development. The Compose stack publishes loopback ports, persists SQLite and requires a local workspace access token. Set that token in the browser Settings page for the Compose profile.

The default `render.yaml` deploys one Free Docker web service. The root Dockerfile builds a static Next.js frontend, then serves it and the lightweight FastAPI profile on the same origin. The public preview can run lightweight simulations and feasibility probes. The browser handles ONNX inference. Recorded benchmarks are available, and HiGHS runs, fresh benchmarks, and authenticated workspace persistence require the local or configured worker deployment. Preview jobs expire after an hour and can disappear when the free instance restarts. Render Free currently offers 512 MB and 0.1 CPU and spins down idle applications. [Render free plans](https://render.com/docs/compute-plans)

For a split workspace deployment, use the Vercel project root `apps/web`, set `NEXT_PUBLIC_GRIDFLEX_API` and deploy `infrastructure/api.Dockerfile` as its FastAPI backend. Set `GRIDFLEX_ORIGINS` to the frontend origin. Vercel Hobby is available for eligible personal, noncommercial projects. [Vercel Hobby](https://vercel.com/docs/plans/hobby)

For persistence, create an approved Free Supabase workspace and apply the SQL migration. Configure `GRIDFLEX_SUPABASE_URL`, anon key and backend-only service key. Public users can read bundled recorded data. To submit a job, send a valid Supabase access token, and run the authorized local worker with the matching API URL and worker token. The browser accepts a session token in Settings. The worker polls an outbound HTTPS service and returns a leased job result.

Use `/health/live`, `/health/ready` and `/health/resources` to measure deployment. Set `GRIDFLEX_CHAIN_SNAPSHOT` to a trusted, periodically replaced JSON snapshot when the host supports the refresh path. Take note of freshness separately from API availability.
