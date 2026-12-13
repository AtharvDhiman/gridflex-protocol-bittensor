# Operational security

Keep signing wallets local, restrict miner access by validator hotkey, rotate worker and workspace access tokens, set exact allowed origins and retain service-role credentials only in the API environment. Network mode selects loopback or official testnet. Public registration must be a deliberate owner action.

HTTP paths enforce bounded JSON and CSV sizes. RLS scopes worker data to the selected service role and tenant read policies. The solver and PPO accept numerical inputs, with no interface for executable files or uploads. Structured logs record request IDs, timestamps, statuses, job IDs and resource timings.

The worker endpoint uses authenticated TLS in public preview, and a lease token is needed for writes. SQLite is host-local. The PostgreSQL test reproduces roles and checks tenant and worker boundaries. Hosted authentication and service configuration still require an approved Supabase workspace.
