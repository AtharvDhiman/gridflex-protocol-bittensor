-- One-time installation on the dedicated GridFlex Supabase Free project.
-- Only for an empty monitoring namespace with no existing http or pg_cron.
-- Requires the project owner's SQL editor. No service keys or wallet material.
begin;
create schema gridflex_health;
create extension http with schema gridflex_health;
create extension pg_cron with schema pg_catalog;

do $$
begin
  if has_schema_privilege('anon', 'gridflex_health', 'usage') or
     has_schema_privilege('authenticated', 'gridflex_health', 'usage') then
    raise exception 'Expected an owner-only monitoring schema';
  end if;
end $$;

create function gridflex_health.check_worker() returns void
language plpgsql security invoker
set search_path = pg_catalog, gridflex_health, pg_temp
as $$
declare
  base constant text := 'https://gridflex-energy.go.altare.global/health/';
  reply gridflex_health.http_response;
  data jsonb;
  latest jsonb;
begin
  reply := gridflex_health.http_get(base || 'ready');
  if reply.status is distinct from 200 or (reply.content::jsonb ->> 'status') is distinct from 'ready' then
    raise exception 'GridFlex worker unavailable';
  end if;
  reply := gridflex_health.http_get(base || 'monitor');
  if reply.status is distinct from 200 then
    raise exception 'GridFlex monitor unavailable';
  end if;
  data := reply.content::jsonb;
  latest := data -> 'samples' -> -1;
  if (data ->> 'source' = 'worker-local' and data ->> 'status' = 'pass'
    and latest @> '{"status":"pass","validator_ready":true,"ready_miners":[1,2]}'::jsonb
    and extract(epoch from clock_timestamp()) - (latest ->> 'checked_at')::numeric between -5 and 120) is not true then
    raise exception 'GridFlex timer stale or checks failed';
  end if;
end $$;

-- A failed live test aborts setup before installing the recurring job.
select gridflex_health.check_worker();
select cron.schedule('gridflex-721-health', '*/5 * * * *', 'select gridflex_health.check_worker()') as monitor_job;
commit;
