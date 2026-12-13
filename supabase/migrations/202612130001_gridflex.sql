begin;
create table public.organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(name) between 2 and 120),
  created_at timestamptz not null default now()
);
create table public.memberships (
  organization_id uuid references public.organizations on delete cascade,
  user_id uuid references auth.users on delete cascade,
  role text not null check (role in ('owner','operator','viewer')),
  created_at timestamptz not null default now(),
  primary key (organization_id,user_id)
);
create index gf_member_user on public.memberships (user_id, organization_id);

create table public.buildings (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations on delete cascade,
  name text not null,
  configuration jsonb not null default '{}',
  created_at timestamptz not null default now()
);
create index gf_buildings_org on public.buildings (organization_id);
create table public.energy_assets (
  id uuid primary key default gen_random_uuid(),
  building_id uuid not null references public.buildings on delete cascade,
  kind text not null,
  specification jsonb not null,
  created_at timestamptz not null default now()
);
create index gf_assets_building on public.energy_assets (building_id);

create table public.energy_profiles (
  id uuid primary key default gen_random_uuid(),
  building_id uuid not null references public.buildings on delete cascade,
  kind text not null check (kind in ('load','generation','tariff','carbon','weather')),
  object_path text not null,
  sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  created_at timestamptz not null default now(),
  unique(building_id,kind,sha256)
);
create table public.scenarios (
  id uuid primary key default gen_random_uuid(),
  owner text not null,
  data jsonb not null,
  created_at timestamptz not null default now()
);
create index gf_scenarios_owner on public.scenarios(owner,created_at desc);
create table public.simulation_jobs (
  id uuid primary key default gen_random_uuid(),
  owner text not null,
  kind text not null check (kind in ('simulation','benchmark','adversarial')),
  key text,
  data jsonb not null,
  status text not null default 'queued' check (status in ('queued','running','complete','failed')),
  lease timestamptz,
  token uuid,
  attempts integer not null default 0 check (attempts between 0 and 3),
  created_at timestamptz not null default now(),
  unique(owner,kind,key)
);
create index gf_jobs_queue on public.simulation_jobs(status,lease,created_at);
create index gf_jobs_owner on public.simulation_jobs(owner,created_at desc);
create table public.simulation_results (
  job_id uuid primary key references public.simulation_jobs on delete cascade,
  result jsonb not null,
  created_at timestamptz not null default now()
);
create table public.audit_logs (
  id bigint generated always as identity primary key,
  job_id uuid references public.simulation_jobs on delete set null,
  event text not null,
  created_at timestamptz not null default now()
);
create index gf_audit_time on public.audit_logs(created_at);

create table public.chain_snapshots (
  id uuid primary key default gen_random_uuid(),
  network text not null check (network in ('local','test')),
  netuid integer not null check(netuid between 0 and 65535),
  block bigint not null check(block >= 0),
  data jsonb not null,
  created_at timestamptz not null default now(),
  unique(network,netuid,block)
);
create table public.weight_submissions (
  id uuid primary key default gen_random_uuid(),
  snapshot_id uuid not null references public.chain_snapshots,
  validator_hotkey text not null,
  tx_hash text not null unique,
  status text not null check(status in ('submitted','confirmed','failed')),
  data jsonb not null,
  created_at timestamptz not null default now()
);
create table public.challenges (
  id text primary key,
  commitment text not null check (commitment ~ '^[0-9a-f]{64}$'),
  public_data jsonb not null,
  expires_at timestamptz not null,
  created_at timestamptz not null default now()
);
create table public.miner_responses (
  id uuid primary key default gen_random_uuid(),
  challenge_id text not null references public.challenges on delete cascade,
  miner_hotkey text not null,
  digest text not null check (digest ~ '^[0-9a-f]{64}$'),
  data jsonb not null,
  created_at timestamptz not null default now(),
  unique(challenge_id,miner_hotkey)
);
create table public.validation_results (
  response_id uuid references public.miner_responses on delete cascade,
  validator_hotkey text,
  valid boolean not null,
  reward double precision not null check (reward between 0 and 1),
  data jsonb not null,
  created_at timestamptz not null default now(),
  primary key(response_id,validator_hotkey)
);
create table public.model_registry (
  model text,
  version text,
  sha256 text not null check(sha256 ~ '^[0-9a-f]{64}$'),
  data jsonb not null,
  published boolean not null default false,
  created_at timestamptz not null default now(),
  primary key(model,version)
);
create table public.benchmarks (
  id uuid primary key default gen_random_uuid(),
  provenance text not null,
  data jsonb not null,
  published boolean not null default false,
  created_at timestamptz not null default now()
);
create table public.forecasts (
  id uuid primary key default gen_random_uuid(),
  owner text not null,
  model text not null,
  version text not null,
  data jsonb not null,
  created_at timestamptz not null default now(),
  foreign key(model,version) references public.model_registry
);
create table public.economic_scenarios (
  id uuid primary key default gen_random_uuid(),
  owner text not null,
  data jsonb not null,
  created_at timestamptz not null default now()
);

do $$
declare t text;
begin
  foreach t in array array[
    'organizations','memberships','buildings','energy_assets','energy_profiles','scenarios',
    'simulation_jobs','simulation_results','audit_logs','chain_snapshots','weight_submissions',
    'challenges','miner_responses','validation_results','model_registry','benchmarks','forecasts','economic_scenarios'
  ] loop
    execute format('alter table public.%I enable row level security',t);
    execute format('revoke all on public.%I from anon, authenticated',t);
    execute format('grant select, insert, update, delete on public.%I to service_role',t);
  end loop;
end $$;
grant usage, select on sequence public.audit_logs_id_seq to service_role;
grant select on public.scenarios, public.simulation_jobs, public.simulation_results, public.memberships,
  public.organizations, public.buildings, public.energy_assets, public.energy_profiles,
  public.forecasts, public.economic_scenarios to authenticated;
grant select on public.model_registry, public.benchmarks to anon, authenticated;
create policy members_self on public.memberships for select to authenticated using (user_id = (select auth.uid()));
create policy building_member on public.buildings for select to authenticated using (
  exists(select 1 from public.memberships m where m.organization_id=buildings.organization_id and m.user_id=(select auth.uid()))
);
create policy organization_member on public.organizations for select to authenticated using (
  exists(select 1 from public.memberships m where m.organization_id=organizations.id and m.user_id=(select auth.uid()))
);
create policy asset_member on public.energy_assets for select to authenticated using (
  exists(select 1 from public.buildings b where b.id=energy_assets.building_id)
);
create policy profile_member on public.energy_profiles for select to authenticated using (
  exists(select 1 from public.buildings b where b.id=energy_profiles.building_id)
);
create policy scenario_self on public.scenarios for select to authenticated using (owner=(select auth.uid())::text);
create policy job_self on public.simulation_jobs for select to authenticated using (owner=(select auth.uid())::text);
revoke select on public.simulation_jobs from authenticated;
grant select(id,owner,kind,status,attempts,created_at) on public.simulation_jobs to authenticated;
create policy result_self on public.simulation_results for select to authenticated using (
  exists(select 1 from public.simulation_jobs j where j.id=simulation_results.job_id and j.owner=(select auth.uid())::text)
);
create policy forecast_self on public.forecasts for select to authenticated using (owner=(select auth.uid())::text);
create policy economics_self on public.economic_scenarios for select to authenticated using (owner=(select auth.uid())::text);
create policy models_public on public.model_registry for select to anon,authenticated using (published);
create policy benchmarks_public on public.benchmarks for select to anon,authenticated using (published);

create function public.gf_list_scenarios(p_owner text) returns jsonb
language sql stable set search_path='' as $$
  select coalesce(jsonb_agg(data || jsonb_build_object('id',id) order by created_at desc),'[]'::jsonb)
  from (select id,data,created_at from public.scenarios where owner=p_owner order by created_at desc limit 100) rows
$$;
create function public.gf_save_scenario(p_owner text,p_data jsonb) returns uuid
language sql set search_path='' as $$
  insert into public.scenarios(owner,data) values(p_owner,p_data) returning id
$$;
create function public.gf_enqueue(p_owner text,p_kind text,p_data jsonb,p_key text) returns uuid
language plpgsql set search_path='' as $$
declare record public.simulation_jobs;
begin
  insert into public.simulation_jobs(owner,kind,data,key) values(p_owner,p_kind,p_data,p_key)
  on conflict(owner,kind,key) do nothing returning * into record;
  if record.id is null then
    select * into record from public.simulation_jobs where owner=p_owner and kind=p_kind and key=p_key;
    if record.data <> p_data then raise unique_violation using message='Idempotency key conflict'; end if;
  else
    insert into public.audit_logs(job_id,event) values(record.id,'queued');
  end if;
  return record.id;
end $$;
create function public.gf_get_job(p_owner text,p_job uuid) returns jsonb
language sql stable set search_path='' as $$
  select jsonb_build_object('id',j.id,'status',j.status,'kind',j.kind,'result',r.result,'attempts',j.attempts)
  from public.simulation_jobs j left join public.simulation_results r on r.job_id=j.id
  where j.id=p_job and j.owner=p_owner
$$;
create function public.gf_claim(p_lease integer,p_job uuid) returns jsonb
language plpgsql set search_path='' as $$
declare record public.simulation_jobs;
begin
  update public.simulation_jobs set status='failed',token=null,lease=null
    where status='running' and lease<now() and attempts>=3;
  update public.simulation_jobs set status='running',attempts=attempts+1,
    lease=now()+make_interval(secs=>least(900,greatest(5,p_lease))),token=gen_random_uuid()
  where id=(select id from public.simulation_jobs where (p_job is null or id=p_job)
    and (status='queued' or (status='running' and lease<now())) and attempts<3
    order by created_at limit 1 for update skip locked) returning * into record;
  if record.id is null then return null; end if;
  insert into public.audit_logs(job_id,event) values(record.id,'claimed');
  return jsonb_build_object('id',record.id,'kind',record.kind,'data',record.data,'token',record.token);
end $$;
create function public.gf_finish(p_job uuid,p_token uuid,p_result jsonb,p_ok boolean) returns boolean
language plpgsql set search_path='' as $$
declare result_status text := case when p_ok then 'complete' else 'failed' end;
begin
  update public.simulation_jobs set status=result_status,lease=null,token=null
    where id=p_job and token=p_token and lease>now() and status='running';
  if not found then return false; end if;
  insert into public.simulation_results(job_id,result) values(p_job,p_result);
  insert into public.audit_logs(job_id,event) values(p_job,result_status);
  return true;
end $$;
revoke all on function public.gf_list_scenarios(text),public.gf_save_scenario(text,jsonb),
  public.gf_enqueue(text,text,jsonb,text),public.gf_get_job(text,uuid),public.gf_claim(integer,uuid),
  public.gf_finish(uuid,uuid,jsonb,boolean) from public,anon,authenticated;
grant execute on function public.gf_list_scenarios(text),public.gf_save_scenario(text,jsonb),
  public.gf_enqueue(text,text,jsonb,text),public.gf_get_job(text,uuid),public.gf_claim(integer,uuid),
  public.gf_finish(uuid,uuid,jsonb,boolean) to service_role;
commit;
