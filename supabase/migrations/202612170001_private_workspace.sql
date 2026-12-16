-- Existing dedicated GridFlex project. Apply after 202612150001.
-- Save user simulations independently of service jobs and validator evidence.
-- Keep gridflex_workspace out of the Data API's exposed schema list.
begin;
set local search_path = pg_catalog;

do $$
begin
  if to_regprocedure('public.gf_claim(integer,uuid)') is null
     or to_regclass('public.validator_publications') is null then
    raise exception 'Install the GridFlex project migrations first';
  end if;
  if to_regnamespace('gridflex_workspace') is not null then
    if obj_description(to_regclass('gridflex_workspace.entries'), 'pg_class')
         is distinct from 'GridFlex private simulation workspace v1'
       or not exists (select from pg_namespace where nspname='gridflex_workspace'
                      and nspowner=current_user::regrole) then
      raise exception 'Existing workspace schema is not managed by this migration';
    end if;
  elsif exists (select from pg_proc where pronamespace='public'::regnamespace
                and left(proname,13)='gf_workspace_') then
    raise exception 'GridFlex workspace RPC names already in use';
  end if;
end $$;

create schema if not exists gridflex_workspace;
revoke all on schema gridflex_workspace from public, anon, authenticated, service_role;
grant usage on schema gridflex_workspace to authenticated;

create table if not exists gridflex_workspace.entries (
  id uuid primary key default gen_random_uuid(),
  owner uuid not null default auth.uid() references auth.users(id) on delete cascade,
  -- A unique bounded slot makes the account quota hold under simultaneous saves.
  slot smallint not null check (slot between 1 and 50),
  scenario jsonb not null,
  result jsonb,
  created_at timestamptz not null default statement_timestamp(),
  unique(owner,slot),
  constraint workspace_settings check ((
    jsonb_typeof(scenario)='object' and octet_length(scenario::text)<=4096
    and scenario-array['name','kind','seed','battery_kwh','ev_kwh','solar_scale',
                       'peak_price','uncertainty','outage_start','outage_hours','building']='{}'::jsonb
    and jsonb_typeof(scenario->'name')='string'
    and length(btrim(scenario->>'name')) between 2 and 72
    and scenario->>'kind' in ('normal','peak','heatwave','solar-drop','cloudy','industrial',
        'ev-surge','aging','constrained','outage','carbon-spike','uncertain','negative-prices',
        'campus','displaced-ev')
    and scenario->>'building' in ('campus','commercial','industrial','residential')
    and jsonb_typeof(scenario->'seed')='number'
    and (scenario->>'seed')::numeric between 0 and 4294967295
    and trunc((scenario->>'seed')::numeric)=(scenario->>'seed')::numeric
    and jsonb_typeof(scenario->'outage_start')='number'
    and (scenario->>'outage_start')::numeric between 0 and 23
    and trunc((scenario->>'outage_start')::numeric)=(scenario->>'outage_start')::numeric
    and jsonb_typeof(scenario->'outage_hours')='number'
    and (scenario->>'outage_hours')::numeric between 0 and 8
    and trunc((scenario->>'outage_hours')::numeric)=(scenario->>'outage_hours')::numeric
    and jsonb_typeof(scenario->'battery_kwh')='number'
    and (scenario->>'battery_kwh')::numeric between 1 and 2000
    and jsonb_typeof(scenario->'ev_kwh')='number'
    and (scenario->>'ev_kwh')::numeric between 0 and 250
    and jsonb_typeof(scenario->'solar_scale')='number'
    and (scenario->>'solar_scale')::numeric between 0 and 4
    and jsonb_typeof(scenario->'peak_price')='number'
    and (scenario->>'peak_price')::numeric between 0 and 4
    and jsonb_typeof(scenario->'uncertainty')='number'
    and (scenario->>'uncertainty')::numeric between 0 and 0.5
  ) is true),
  constraint workspace_simulation check (result is null or (
    jsonb_typeof(result)='object' and octet_length(result::text)<=262144
    and result-array['provenance','status','scenario','challenge','commitment','revealed_seed',
                     'baseline','baseline_dispatch','allowed_unserved_kwh','winner','miners','execution']='{}'::jsonb
    and result->>'provenance'='simulation' and result->'scenario'=scenario
    and result->>'status' in ('complete','no-feasible-dispatch','reference-unavailable')
    and (not result?'execution' or result->>'execution'='browser-wasm')
    and jsonb_typeof(result->'challenge')='object'
    and jsonb_typeof(result->'baseline')='object'
    and jsonb_typeof(result->'miners')='array'
    and jsonb_array_length(result->'miners')<=7
  ) is true)
);
comment on table gridflex_workspace.entries is 'GridFlex private simulation workspace v1';
alter table gridflex_workspace.entries enable row level security;
revoke all on gridflex_workspace.entries from public, anon, authenticated, service_role;
grant select, delete, insert(slot,scenario,result) on gridflex_workspace.entries to authenticated;
drop policy if exists own_simulations on gridflex_workspace.entries;
create policy own_simulations on gridflex_workspace.entries to authenticated
  using (owner=(select auth.uid()) and (select auth.jwt()->>'is_anonymous')='false')
  with check (owner=(select auth.uid()) and (select auth.jwt()->>'is_anonymous')='false');

-- All four RPCs execute as the signed-in user. There is no owner parameter,
-- tenant-independent credential or connection to the public worker queue.
create or replace function public.gf_workspace_save(p_scenario jsonb, p_result jsonb default null)
returns uuid language plpgsql security invoker set search_path='' as $$
declare
  actor uuid := auth.uid();
  free_slot smallint;
  saved uuid;
begin
  if actor is null then raise insufficient_privilege using message='Sign in to save simulations'; end if;
  perform pg_advisory_xact_lock(hashtext('gridflex_workspace'),hashtext(actor::text));
  select n into free_slot from generate_series(1,50) n
  where not exists (select from gridflex_workspace.entries where owner=actor and slot=n)
  order by n limit 1;
  if free_slot is null then raise exception 'Workspace full. Remove a saved simulation before saving another.'; end if;
  insert into gridflex_workspace.entries(slot,scenario,result)
    values(free_slot,p_scenario,p_result) returning id into saved;
  return saved;
end $$;

create or replace function public.gf_workspace_list() returns jsonb
language sql stable security invoker set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'id',id,'created_at',created_at,'scenario',scenario,
    'provenance','user-simulation','has_result',result is not null
  ) order by created_at desc,id desc),'[]'::jsonb)
  from gridflex_workspace.entries where owner=(select auth.uid())
$$;

create or replace function public.gf_workspace_get(p_id uuid) returns jsonb
language sql stable security invoker set search_path='' as $$
  select jsonb_build_object(
    'id',id,'created_at',created_at,'scenario',scenario,'provenance','user-simulation',
    'has_result',result is not null,'result',result
  ) from gridflex_workspace.entries where owner=(select auth.uid()) and id=p_id
$$;

create or replace function public.gf_workspace_delete(p_id uuid) returns boolean
language sql security invoker set search_path='' as $$
  with removed as (
    delete from gridflex_workspace.entries where owner=(select auth.uid()) and id=p_id returning id
  ) select exists(select from removed)
$$;

revoke all on function public.gf_workspace_save(jsonb,jsonb), public.gf_workspace_list(),
  public.gf_workspace_get(uuid), public.gf_workspace_delete(uuid)
from public, anon, authenticated, service_role;
grant execute on function public.gf_workspace_save(jsonb,jsonb), public.gf_workspace_list(),
  public.gf_workspace_get(uuid), public.gf_workspace_delete(uuid) to authenticated;

do $$
begin
  if (select count(*) from pg_policy where polrelid='gridflex_workspace.entries'::regclass)<>1
     or (select count(*) from pg_proc where pronamespace='public'::regnamespace
         and left(proname,13)='gf_workspace_')<>4 then
    raise exception 'Unexpected policies or workspace RPCs';
  end if;
end $$;
notify pgrst, 'reload schema';
commit;
