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
  stamp timestamptz := now() - case when scenario in ('fresh', 'failed') then interval '1 minute'
                                     else interval '30 minutes' end;
  endpoint constant text := 'https://api.github.com/repos/AtharvDhiman/gridflex-protocol-bittensor/actions/workflows/energy-schedule.yml';
  payload text;
begin
  insert into gridflex_health.requests values (req.method, req.uri, req.content);
  if req.method = 'GET' then
    assert req.uri like endpoint || '/runs?%event=schedule%';
    if scenario = 'bad_json' then
      return (200, 'text/plain', null, 'Private response detail')::gridflex_health.http_response;
    end if;
    payload := jsonb_build_object('workflow_runs', jsonb_build_array(jsonb_build_object(
      'id', 71234000001, 'event', 'schedule', 'head_branch', 'main', 'created_at', stamp,
      'status', 'completed', 'conclusion', case when scenario = 'failed' then 'failure' else 'success' end),
      jsonb_build_object('id', 71, 'event', 'workflow_dispatch', 'head_branch', 'main', 'created_at', now()),
      jsonb_build_object('id', 72, 'event', 'schedule', 'head_branch', 'other', 'created_at', now())
    ))::text;
    if scenario = 'bad_date' then
      payload := jsonb_set(payload::jsonb, '{workflow_runs,0,created_at}', '"Private invalid date"')::text;
    end if;
  elsif req.method = 'POST' then
    assert req.uri = endpoint || '/dispatches';
    assert req.content_type = 'application/json';
    assert (req.content::jsonb ->> 'ref') = 'main';
    assert exists (select from unnest(req.headers) h where lower(h.field) = 'authorization'
                   and h.value = 'Bearer github_pat_' || repeat('X',82));
    if scenario = 'timeout' then
      raise exception 'Private transport detail: %', req.headers;
    elsif scenario = 'denied' then
      return (403, 'application/json', null, '{"message":"Private response detail"}')::gridflex_health.http_response;
    elsif scenario = 'no_id' then
      return (200, 'application/json', null, '{}')::gridflex_health.http_response;
    end if;
    payload := '{"workflow_run_id":71234000002}';
  else
    raise exception 'Unexpected mock request';
  end if;
  return (200, 'application/json', null, payload)::gridflex_health.http_response;
end $$;
\ir install_github_timer.sql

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
  perform set_config('fixture.scenario', 'stale', true);
  perform gridflex_health.check_github_timer();
  assert (select decision = 'waiting_for_vault' and run_id is null from gridflex_health.github_ticks);
  assert not exists (select from gridflex_health.requests where method = 'POST');
  truncate gridflex_health.github_ticks, gridflex_health.requests;
  insert into vault.decrypted_secrets values ('gridflex_721_actions', 'github_pat_' || repeat('X',82));

  -- A failed native check still proves GitHub delivered the scheduled event.
  foreach scenario in array array['fresh', 'failed'] loop
    perform set_config('fixture.scenario', scenario, true);
    perform gridflex_health.check_github_timer();
    assert (select decision = 'native' and run_id = 71234000001 from gridflex_health.github_ticks);
    assert not exists (select from gridflex_health.requests where method = 'POST');
    truncate gridflex_health.github_ticks, gridflex_health.requests;
  end loop;

  foreach scenario in array array['bad_json', 'bad_date', 'timeout', 'denied', 'no_id'] loop
    perform set_config('fixture.scenario', scenario, true);
    begin
      perform gridflex_health.check_github_timer();
      assert false, 'Failed requests must raise';
    exception when others then
      get stacked diagnostics detail = pg_exception_detail, hint = pg_exception_hint,
                              context = pg_exception_context;
      assert sqlerrm like case scenario
        when 'bad_date' then 'Invalid GitHub timer history'
        when 'bad_json' then 'GitHub timer lookup failed'
        else 'GitHub timer dispatch %' end;
      assert concat_ws(' ', sqlerrm, detail, hint, context) !~* 'private|github_pat_|xxxxxxxx';
    end;
    assert not exists (select from gridflex_health.github_ticks);
  end loop;

  perform set_config('fixture.scenario', 'stale', true);
  perform gridflex_health.check_github_timer();
  perform gridflex_health.check_github_timer();
  assert (select decision = 'dispatched' and run_id = 71234000002 from gridflex_health.github_ticks);
  assert (select count(*) = 1 from gridflex_health.requests where method = 'POST');
  assert (select content::jsonb #>> '{inputs,backup_slot}' =
          to_char(slot_utc at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI"Z"')
          from gridflex_health.requests cross join gridflex_health.github_ticks where method = 'POST');
end $$;
select 'Verified GitHub timer decisions, duplicate prevention and redacted failures' as result;
