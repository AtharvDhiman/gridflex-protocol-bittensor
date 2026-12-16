\set ON_ERROR_STOP on
-- Empty disposable PostgreSQL cluster with TCP disabled only. No extensions,
-- secrets or network calls. Run with psql -X -f scripts/test_github_timer.sql.
do $$
begin
  if current_setting('listen_addresses') <> '' or inet_server_addr() is not null then
    raise exception 'Use a disposable socket-only PostgreSQL cluster';
  end if;
end $$;
set plpgsql.check_asserts = on;
create role anon nologin;
create role authenticated nologin;
create schema gridflex_health;
create schema cron;
create schema vault;
create table vault.decrypted_secrets (name text, decrypted_secret text);
create table cron.job (
  jobid bigint generated always as identity, jobname text unique,
  schedule text, command text, active boolean default true
);
insert into cron.job (jobname) values ('gridflex-721-health');
create function cron.schedule(text, text, text) returns bigint language sql as $$
  insert into cron.job (jobname, schedule, command) values ($1, $2, $3) returning jobid
$$;
create type gridflex_health.http_header as (field text, value text);
create function gridflex_health.http_header(text, text)
returns gridflex_health.http_header language sql as $$ select $1, $2 $$;
create type gridflex_health.http_request as (
  method text, uri text, headers gridflex_health.http_header[], content_type text, content text
);
create type gridflex_health.http_response as (
  status integer, content_type text, headers gridflex_health.http_header[], content text
);
create table gridflex_health.requests (method text, uri text, content text);
create function gridflex_health.http(req gridflex_health.http_request)
returns gridflex_health.http_response language plpgsql as $$
declare
  scenario text := current_setting('fixture.scenario');
  endpoint constant text := 'https://api.github.com/repos/AtharvDhiman/gridflex-protocol-bittensor/actions/workflows/energy-schedule.yml';
  payload text;
begin
  insert into gridflex_health.requests values (req.method, req.uri, req.content);
  if req.method = 'POST' then
    assert req.uri = endpoint || '/dispatches';
    assert req.content_type = 'application/json';
    assert (req.content::jsonb ->> 'ref') = 'main';
    assert exists (select from unnest(req.headers) h where lower(h.field) = 'authorization'
                   and h.value = 'Bearer github_pat_' || repeat('X',82));
    if scenario = 'bad_json' then
      return (200, 'text/plain', null, 'Private response detail')::gridflex_health.http_response;
    elsif scenario = 'timeout' then
      raise exception 'Private transport detail: %', req.headers;
    elsif scenario = 'denied' then
      return (403, 'application/json', null, '{"message":"Private response detail"}')::gridflex_health.http_response;
    elsif scenario = 'no_id' then
      return (200, 'application/json', null, '{}')::gridflex_health.http_response;
    end if;
    payload := '{"workflow_run_id":71234000002}';
  else
    raise exception 'Fixed slots must never depend on GitHub schedule history';
  end if;
  return (200, 'application/json', null, payload)::gridflex_health.http_response;
end $$;
\ir install_github_timer.sql

-- Replacing an existing installer preserves history, permissions, and paused jobs.
insert into gridflex_health.github_ticks (slot_utc, decision, run_id)
values (now() - interval '20 minutes', 'native', 71234000001);
update cron.job set active = false where jobname = 'gridflex-721-github';
\ir install_github_timer.sql
do $$
begin
  assert (select not active and jobid = 2 from cron.job where jobname = 'gridflex-721-github');
  assert (select decision = 'native' and run_id = 71234000001 from gridflex_health.github_ticks);
  assert (select relrowsecurity from pg_class where oid = 'gridflex_health.github_ticks'::regclass);
  assert not exists (select from gridflex_health.requests);
end $$;
truncate gridflex_health.github_ticks;
update cron.job set active = true where jobname = 'gridflex-721-github';

do $$
declare
  scenario text;
  detail text;
  hint text;
  context text;
begin
  assert exists (select from cron.job where jobname = 'gridflex-721-github' and active
                 and schedule = '4,14,24,34,44,54 * * * *'
                 and command like '%gridflex_health.check_github_timer()%');
  assert exists (select from cron.job where jobname = 'gridflex-721-health' and active);
  assert not has_function_privilege('anon', 'gridflex_health.check_github_timer()', 'execute');
  assert not has_function_privilege('authenticated', 'gridflex_health.check_github_timer()', 'execute');
  perform set_config('fixture.scenario', 'success', true);
  perform gridflex_health.check_github_timer();
  assert (select decision = 'waiting_for_vault' and run_id is null from gridflex_health.github_ticks);
  assert not exists (select from gridflex_health.requests);
  truncate gridflex_health.github_ticks, gridflex_health.requests;
  insert into vault.decrypted_secrets values ('gridflex_721_actions', 'github_pat_' || repeat('X',82));

  foreach scenario in array array['bad_json', 'timeout', 'denied', 'no_id'] loop
    perform set_config('fixture.scenario', scenario, true);
    begin
      perform gridflex_health.check_github_timer();
      assert false, 'Failed requests must raise';
    exception when others then
      get stacked diagnostics detail = pg_exception_detail, hint = pg_exception_hint,
                              context = pg_exception_context;
      assert sqlerrm like 'GitHub timer dispatch %';
      assert concat_ws(' ', sqlerrm, detail, hint, context) !~* 'private|github_pat_|xxxxxxxx';
    end;
    assert not exists (select from gridflex_health.github_ticks);
  end loop;

  perform set_config('fixture.scenario', 'success', true);
  -- A previous slot consumed by the legacy native check must not affect this one.
  insert into gridflex_health.github_ticks (slot_utc, decision, run_id)
    values (date_bin(interval '10 minutes', statement_timestamp(),
            timestamptz '2000-01-01 00:04:00+00') - interval '10 minutes', 'native', 71234000001);
  perform gridflex_health.check_github_timer();
  perform gridflex_health.check_github_timer();
  assert (select count(*) = 2 and max(slot_utc) - min(slot_utc) = interval '10 minutes'
          from gridflex_health.github_ticks);
  assert (select run_id = 71234000002 and extract(minute from slot_utc at time zone 'UTC') % 10 = 4
          from gridflex_health.github_ticks where decision = 'dispatched');
  assert (select count(*) = 1 from gridflex_health.requests where method = 'POST');
  assert (select content::jsonb #>> '{inputs,backup_slot}' =
          to_char(slot_utc at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI"Z"')
          from gridflex_health.requests cross join gridflex_health.github_ticks
          where method = 'POST' and decision = 'dispatched');
end $$;
-- Smoke-test the read-only dashboard query with the last two accepted slots.
insert into gridflex_health.github_ticks (slot_utc, decision, run_id)
  select slot_utc + interval '10 minutes', 'dispatched', 71234000003
  from gridflex_health.github_ticks where decision = 'dispatched';
create table cron.job_run_details as
select j.jobid, row_number() over(order by t.slot_utc) as runid,
       t.slot_utc + interval '1 second' as start_time, 'succeeded' as status
from gridflex_health.github_ticks t cross join cron.job j
where j.jobname = 'gridflex-721-github';
\ir verify_github_timer.sql
select 'Verified GitHub timer decisions, duplicate prevention and redacted failures' as result;
