-- Run in the intended Supabase project before a FIRST installation only.
-- Reads catalog metadata. Does not create roles, write rows or alter grants.
begin read only;
set local search_path = pg_catalog;

do $$
declare
  client text;
  conflicts text;
begin
  if to_regclass('auth.users') is null or to_regprocedure('auth.uid()') is null then
    raise exception 'Supabase Auth schema is missing';
  end if;
  if not has_schema_privilege(current_user, 'public', 'CREATE')
     or not has_column_privilege(current_user, 'auth.users', 'id', 'REFERENCES') then
    raise exception 'Migration role needs CREATE in public and REFERENCES on auth.users.id';
  end if;
  foreach client in array array['anon','authenticated','service_role'] loop
    if not exists (select from pg_roles where rolname=client and not rolsuper
                   and rolbypassrls=(client='service_role')) then
      raise exception 'Missing or unexpected privileges for %', client;
    end if;
    if not has_schema_privilege(client, 'public', 'USAGE') then
      raise exception 'Missing public schema usage for %', client;
    end if;
  end loop;
  if not has_schema_privilege('authenticated','auth','USAGE')
     or not has_function_privilege('authenticated','auth.uid()','EXECUTE') then
    raise exception 'Authenticated users need access to auth.uid() for RLS';
  end if;

  select string_agg(name, ', ' order by name) into conflicts from (
    select relname as name from pg_class where relnamespace='public'::regnamespace and (
      left(relname,3)='gf_' or relname in (
        'organizations','memberships','buildings','energy_assets','energy_profiles','scenarios',
        'simulation_jobs','simulation_results','audit_logs','audit_logs_id_seq','chain_snapshots',
        'weight_submissions','challenges','miner_responses','validation_results','model_registry',
        'benchmarks','forecasts','economic_scenarios','validator_publications'))
    union
    select proname from pg_proc where pronamespace='public'::regnamespace and left(proname,3)='gf_'
  ) occupied;
  if conflicts is not null then
    raise exception 'GridFlex object names already in use. Inspect migration history before continuing: %', conflicts;
  end if;
end $$;
select 'GridFlex first-install preflight passed' as result;
commit;
