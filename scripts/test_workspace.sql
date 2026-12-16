-- Only as part of postgres_test.sql on a disposable local PostgreSQL instance.
begin;
set local role authenticated;
do $$
declare
  alice uuid := '00000000-0000-0000-0000-000000000001';
  bob uuid := '00000000-0000-0000-0000-000000000002';
  settings jsonb := '{"name":"Riverbank","kind":"campus","seed":21,"battery_kwh":120,"ev_kwh":94,
    "solar_scale":1,"peak_price":0.42,"uncertainty":0.12,"outage_start":17,
    "outage_hours":2,"building":"campus"}';
  sample jsonb := jsonb_build_object('scenario',settings) ||
    '{"provenance":"simulation","status":"complete","challenge":{},"miners":[],"baseline":{}}'::jsonb;
  saved uuid;
  other uuid;
  bad jsonb;
begin
  perform set_config('request.jwt.claim.sub',alice::text,true);
  perform set_config('request.jwt.claims','{"is_anonymous":false}',true);
  saved := public.gf_workspace_save(settings,sample);
  if public.gf_workspace_get(saved)->'result' is distinct from sample
     or public.gf_workspace_get(saved)->>'provenance' is distinct from 'user-simulation'
     or public.gf_workspace_list()->0->>'id' is distinct from saved::text
     or public.gf_workspace_list()->0->'has_result' is distinct from 'true'::jsonb
     or public.gf_workspace_list()->0 ? 'result' then
    raise exception 'Unexpected workspace record';
  end if;
  foreach bad in array array[
    settings-'seed',settings||'{"peak_price":10}',settings||'{"outage_start":1.1}',
    settings||'{"kind":"invalid"}',settings||'{"netuid":721}',settings||'{"ev_kwh":null}'
  ] loop
    begin
      perform public.gf_workspace_save(bad);
      raise exception 'Unexpected settings accepted';
    exception when check_violation then null;
    end;
  end loop;
  foreach bad in array array[
    sample-'scenario',sample||'{"provenance":"public-testnet"}',sample||'{"scenario":{}}',
    sample||'{"netuid":721}',sample||jsonb_build_object('winner',repeat('x',262145))
  ] loop
    begin
      perform public.gf_workspace_save(settings,bad);
      raise exception 'Unexpected result accepted';
    exception when check_violation then null;
    end;
  end loop;
  perform set_config('request.jwt.claims','{"is_anonymous":true}',true);
  if public.gf_workspace_list()<>'[]' or public.gf_workspace_get(saved) is not null
     or public.gf_workspace_delete(saved) then
    raise exception 'Anonymous session had workspace access';
  end if;
  begin
    perform public.gf_workspace_save(settings);
    raise exception 'Anonymous session saved a record';
  exception when insufficient_privilege then null;
  end;
  perform set_config('request.jwt.claims','{"is_anonymous":false}',true);
  perform set_config('request.jwt.claim.sub',bob::text,true);
  if public.gf_workspace_list()<>'[]' or public.gf_workspace_get(saved) is not null
     or public.gf_workspace_delete(saved) or exists(select from gridflex_workspace.entries) then
    raise exception 'Cross-account access to workspace';
  end if;
  other := public.gf_workspace_save(settings);
  if public.gf_workspace_get(other)->'has_result' is distinct from 'false'::jsonb then
    raise exception 'Missing scenario-only save';
  end if;
  perform set_config('request.jwt.claim.sub',alice::text,true);
  if public.gf_workspace_get(other) is not null or public.gf_workspace_delete(other) then
    raise exception 'Another account was able to reach a private record';
  end if;
  for n in 2..50 loop
    perform public.gf_workspace_save(settings);
  end loop;
  begin
    perform public.gf_workspace_save(settings);
    raise exception 'Unexpected save over quota';
  exception when raise_exception then
    if sqlerrm not like 'Workspace full.%' then raise; end if;
  end;
  if jsonb_array_length(public.gf_workspace_list())<>50 or not public.gf_workspace_delete(saved) then
    raise exception 'Quota or deletion did not work';
  end if;
  perform public.gf_workspace_save(settings);
  if jsonb_array_length(public.gf_workspace_list())<>50 or public.gf_workspace_get(saved) is not null then
    raise exception 'A deleted slot could not be reused';
  end if;
end $$;
rollback;
select 'Private workspace verified with two account fixtures, anonymous denial, quota and provenance' as result;
