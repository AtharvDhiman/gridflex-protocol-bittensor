\set ON_ERROR_STOP on
-- Disposable, empty PostgreSQL cluster only. Never run on a hosted project.
create role anon nologin;
create role authenticated nologin;
create role service_role nologin bypassrls;
create schema auth;
create table auth.users (id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$
  select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid
$$;
create function auth.jwt() returns jsonb language sql stable as $$
  select nullif(current_setting('request.jwt.claims',true),'')::jsonb
$$;
grant usage on schema public,auth to authenticated,anon,service_role;
\ir verify_supabase_preflight.sql
\ir ../supabase/migrations/202612130001_gridflex.sql
\ir ../supabase/migrations/202612140001_round_publications.sql
\ir ../supabase/migrations/202612150001_hosted_privileges.sql
\ir verify_supabase.sql

-- Emulate broad project grants and a column-level leak on disposable fixtures.
-- Reapplying the scoped grants must converge on the same effective permissions.
grant all on public.simulation_jobs, public.validator_publications, public.model_registry
  to anon,authenticated,service_role;
grant select(event) on public.audit_logs to authenticated;
grant update on public.scenarios to public;
grant all on sequence public.audit_logs_id_seq to anon,authenticated,service_role;
grant execute on function public.gf_publish_round(jsonb) to public;
\ir ../supabase/migrations/202612150001_hosted_privileges.sql
\ir verify_supabase.sql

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
set role service_role;
do $$
declare sample jsonb := '{"challenge":{"challenge_id":"test-round"},"netuid":2,"block":101,"hotkey":"fixture","observed_at":1797264000}';
begin
  if jsonb_array_length(public.gf_job_history('00000000-0000-0000-0000-000000000002','simulation',10)) <> 0 then
    raise exception 'Job history escaped owner scope';
  end if;
  if public.gf_publish_round(sample) <> 'created' or public.gf_publish_round(sample) <> 'duplicate' then
    raise exception 'Publication is not idempotent';
  end if;
  if public.gf_publish_round(sample || '{"extra":true}') <> 'conflict' then
    raise exception 'Modified publication overwrote evidence';
  end if;
  if jsonb_array_length(public.gf_round_page(2,10,0)) <> 1 or public.gf_round_detail(3,'test-round') is not null then
    raise exception 'Publication scope incorrect';
  end if;
end $$;
reset role;
set role authenticated;
do $$ begin
  if has_function_privilege(current_user,'public.gf_job_history(text,text,integer)','EXECUTE') or
    has_function_privilege(current_user,'public.gf_publish_round(jsonb)','EXECUTE') or
    has_table_privilege(current_user,'public.validator_publications','SELECT') then
    raise exception 'Publisher or history access leaked';
  end if;
end $$;
reset role;
\ir verify_supabase.sql
select 'GridFlex PostgreSQL migrations, worker leases, RLS and publications verified' as result;
\ir ../supabase/migrations/202612170001_private_workspace.sql
\ir ../supabase/migrations/202612170001_private_workspace.sql
\ir verify_supabase.sql
\ir verify_workspace.sql
\ir test_workspace.sql
