\set ON_ERROR_STOP on
create role anon nologin;
create role authenticated nologin;
create role service_role nologin bypassrls;
create schema auth;
create table auth.users (id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$
  select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid
$$;
grant usage on schema public,auth to authenticated,anon,service_role;
\ir ../supabase/migrations/202612130001_gridflex.sql

insert into auth.users values ('00000000-0000-0000-0000-000000000001'),('00000000-0000-0000-0000-000000000002');
set role service_role;
select public.gf_save_scenario('00000000-0000-0000-0000-000000000001','{"name":"mine"}');
select public.gf_save_scenario('00000000-0000-0000-0000-000000000002','{"name":"private"}');
select public.gf_enqueue('00000000-0000-0000-0000-000000000001','simulation','{}','idempotent');
do $$
declare claim jsonb;
begin
  claim := public.gf_claim(90,null);
  if claim is null then raise exception 'Job was not leased'; end if;
  if public.gf_finish((claim->>'id')::uuid,gen_random_uuid(),'{"bad":true}',true) then
    raise exception 'Invalid lease was accepted';
  end if;
  if not public.gf_finish((claim->>'id')::uuid,(claim->>'token')::uuid,'{"valid":true}',true) then
    raise exception 'Valid lease was rejected';
  end if;
end $$;
reset role;
set role authenticated;
select set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',false);
do $$
begin
  if (select count(*) from public.scenarios) <> 1 then raise exception 'Scenario RLS failed'; end if;
  if (select count(*) from public.simulation_results) <> 1 then raise exception 'Result RLS failed'; end if;
  if has_function_privilege(current_user,'public.gf_claim(integer,uuid)','EXECUTE') then
    raise exception 'Worker RPC leaked'; end if;
end $$;
reset role;
select 'GridFlex PostgreSQL migration, worker leases and RLS verified' as result;
