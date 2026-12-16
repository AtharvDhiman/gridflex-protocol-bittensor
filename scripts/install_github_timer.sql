-- Install or upgrade the fixed ten-minute timer on the dedicated Free project.
-- Never paste a credential into SQL. Only the Vault UI receives the owner's token.
begin;
do $$
declare
  ticks regclass := to_regclass('gridflex_health.github_ticks');
  timer regprocedure := to_regprocedure('gridflex_health.check_github_timer()');
begin
  if has_schema_privilege('anon', 'gridflex_health', 'usage')
     or has_schema_privilege('authenticated', 'gridflex_health', 'usage')
     or to_regclass('vault.decrypted_secrets') is null
     or not exists (select 1 from cron.job where jobname = 'gridflex-721-health' and active) then
    raise exception 'Check the private monitoring schema, Vault and existing jobs';
  end if;
  if ticks is null and timer is null
     and not exists (select from cron.job where jobname = 'gridflex-721-github') then
    create table gridflex_health.github_ticks (
      slot_utc timestamptz primary key,
      checked_at timestamptz not null default clock_timestamp(),
      decision text not null check (decision in ('waiting_for_vault', 'native', 'dispatched')),
      run_id bigint check (run_id > 0),
      check ((decision = 'waiting_for_vault') = (run_id is null))
    );
    alter table gridflex_health.github_ticks enable row level security;
    revoke all on gridflex_health.github_ticks from public, anon, authenticated;
  elsif ticks is null or timer is null
     or not exists (select from pg_class where oid = ticks and relrowsecurity)
     or not exists (select from cron.job where jobname = 'gridflex-721-github'
                    and schedule = '4,14,24,34,44,54 * * * *'
                    and command = 'select gridflex_health.check_github_timer()') then
    raise exception 'Unexpected GridFlex timer configuration. Check the existing job and table';
  end if;
end $$;

-- Replace only the dispatcher on upgrade. Keep the existing history and job ID.
create or replace function gridflex_health.check_github_timer() returns void
language plpgsql security invoker
set search_path = pg_catalog, gridflex_health, pg_temp
as $$
declare
  endpoint constant text := 'https://api.github.com/repos/AtharvDhiman/gridflex-protocol-bittensor/actions/workflows/energy-schedule.yml';
  tick constant timestamptz := date_bin(interval '10 minutes', statement_timestamp(), timestamptz '2000-01-01 00:04:00+00');
  headers gridflex_health.http_header[] := array[
    gridflex_health.http_header('User-Agent', 'GridFlex-721-Health'),
    gridflex_health.http_header('Accept', 'application/vnd.github+json'),
    gridflex_health.http_header('X-GitHub-Api-Version', '2026-03-10')
  ];
  reply gridflex_health.http_response;
  recorded bigint;
  credential text;
begin
  -- Claim once per slot before contacting GitHub. Keep only 30 days of decisions.
  insert into gridflex_health.github_ticks(slot_utc, decision) values (tick, 'waiting_for_vault')
    on conflict do nothing;
  if not found then return; end if;
  delete from gridflex_health.github_ticks where slot_utc < tick - interval '30 days';

  select decrypted_secret into credential from vault.decrypted_secrets
    where name = 'gridflex_721_actions';
  if credential is null then return; end if;
  if credential !~ '^github_pat_[a-zA-Z0-9_]+$' then
    raise exception 'Expected a fine-grained GitHub token in Vault';
  end if;
  headers := array_append(headers, gridflex_health.http_header('Authorization', 'Bearer ' || credential));

  -- Native events can arrive late. They never consume a fixed dispatch slot.
  -- Only send the credential to the fixed workflow endpoint above.
  begin
    reply := gridflex_health.http(('POST', endpoint || '/dispatches', headers, 'application/json',
      jsonb_build_object('ref', 'main', 'inputs', jsonb_build_object('backup_slot',
        to_char(tick at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI"Z"')))::text
    )::gridflex_health.http_request);
    recorded := (reply.content::jsonb ->> 'workflow_run_id')::bigint;
  exception when others then
    raise exception 'GitHub timer dispatch failed';
  end;
  if reply.status is distinct from 200 or recorded is null or recorded <= 0 then
    raise exception 'GitHub timer dispatch returned HTTP % without a confirmed run', reply.status;
  end if;
  update gridflex_health.github_ticks set decision = 'dispatched', run_id = recorded where slot_utc = tick;
end $$;
revoke all on function gridflex_health.check_github_timer() from public, anon, authenticated;

-- Do not reset the job or unpause a paused timer during an upgrade.
select cron.schedule('gridflex-721-github', '4,14,24,34,44,54 * * * *',
  'select gridflex_health.check_github_timer()') as github_job
where not exists (select from cron.job where jobname = 'gridflex-721-github');
commit;
