-- Run after the original three migrations or after adding the private workspace.
-- See verify_workspace.sql for the separate authenticated RPC surface. This checks
-- effective privileges (including inherited grants), not just policy names.
begin read only;
set local search_path = pg_catalog;

do $$
declare
  spec record;
  rel regclass;
  fn regprocedure;
  principal text;
  permission text;
  expected boolean;
  exposed boolean;
  permissions text[] := array['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER'];
begin
  if current_setting('server_version_num')::integer >= 170000 then
    permissions := array_append(permissions, 'MAINTAIN');
  end if;
  foreach principal in array array['anon','authenticated','service_role'] loop
    if not exists (select from pg_roles where rolname=principal and not rolsuper
                   and rolbypassrls=(principal='service_role'))
       or not has_schema_privilege(principal,'public','USAGE') then
      raise exception 'Missing or unsafe API role %', principal;
    end if;
  end loop;

  for spec in select * from (values
    ('organizations','organization_member'), ('memberships','members_self'),
    ('buildings','building_member'), ('energy_assets','asset_member'),
    ('energy_profiles','profile_member'), ('scenarios','scenario_self'),
    ('simulation_jobs','job_self'), ('simulation_results','result_self'),
    ('audit_logs',null), ('chain_snapshots',null), ('weight_submissions',null),
    ('challenges',null), ('miner_responses',null), ('validation_results',null),
    ('model_registry','models_public'), ('benchmarks','benchmarks_public'),
    ('forecasts','forecast_self'), ('economic_scenarios','economics_self'),
    ('validator_publications',null)
  ) as t(name, policy_name) loop
    rel := format('public.%I',spec.name)::regclass;
    if not exists (select from pg_class where oid=rel and relkind='r' and relrowsecurity)
       or (select count(*) from pg_policy where polrelid=rel) <> (spec.policy_name is not null)::int
       or (spec.policy_name is not null and not exists (
         select from pg_policy where polrelid=rel and polname=spec.policy_name and polcmd='r'
           and 'authenticated'::regrole::oid=any(polroles)
           and ('anon'::regrole::oid=any(polroles))=(spec.name in ('model_registry','benchmarks'))
           and cardinality(polroles)=case when spec.name in ('model_registry','benchmarks') then 2 else 1 end
       )) then
      raise exception 'Unexpected RLS or policy on %', rel;
    end if;

    foreach principal in array array['anon','authenticated','service_role'] loop
      foreach permission in array permissions loop
        expected := case
          when principal='anon' then permission='SELECT' and spec.name in ('model_registry','benchmarks')
          when principal='authenticated' then permission='SELECT' and spec.policy_name is not null
                                               and spec.name <> 'simulation_jobs'
          when spec.name='audit_logs' then permission='INSERT'
          when spec.name in ('validator_publications','scenarios','simulation_results')
            then permission in ('SELECT','INSERT')
          when spec.name='simulation_jobs' then permission in ('SELECT','INSERT','UPDATE')
          else permission in ('SELECT','INSERT','UPDATE','DELETE')
        end;
        exposed := has_table_privilege(principal,rel,permission);
        if exposed is distinct from expected then
          raise exception 'Unexpected % privilege on % for % (expected %)', permission, rel, principal, expected;
        end if;
        if not expected and permission in ('SELECT','INSERT','UPDATE','REFERENCES') then
          if exists (
            select from pg_attribute a where a.attrelid=rel and a.attnum>0 and not a.attisdropped
            and has_column_privilege(principal,rel,a.attnum,permission) is distinct from (
              principal='authenticated' and spec.name='simulation_jobs' and permission='SELECT'
              and a.attname in ('id','owner','kind','status','attempts','created_at')
            )
          ) then
            raise exception 'Unexpected column % on % for %', permission, rel, principal;
          end if;
        end if;
      end loop;
    end loop;
  end loop;

  if (select count(*) from pg_index i join pg_class c on c.oid=i.indexrelid
      where c.relnamespace='public'::regnamespace and i.indisvalid and i.indisready and c.relname in (
        'gf_member_user','gf_buildings_org','gf_assets_building','gf_scenarios_owner',
        'gf_jobs_queue','gf_jobs_owner','gf_audit_time','gf_job_history','gf_publication_recency'
      )) <> 9 then
    raise exception 'A GridFlex index is missing or unavailable';
  end if;

  foreach principal in array array['anon','authenticated','service_role'] loop
    if has_sequence_privilege(principal,'public.audit_logs_id_seq','USAGE') <> (principal='service_role')
       or has_sequence_privilege(principal,'public.audit_logs_id_seq','SELECT,UPDATE') then
      raise exception 'Unexpected audit sequence privileges for %', principal;
    end if;
  end loop;
  if (select count(*) from pg_proc where pronamespace='public'::regnamespace
      and left(proname,3)='gf_'
      and not (to_regclass('gridflex_workspace.entries') is not null and oid=any(array[
        to_regprocedure('public.gf_workspace_save(jsonb,jsonb)'),
        to_regprocedure('public.gf_workspace_list()'),
        to_regprocedure('public.gf_workspace_get(uuid)'),
        to_regprocedure('public.gf_workspace_delete(uuid)')
      ]))) <> 10 then
    raise exception 'Unexpected GridFlex function count. Review extra functions or overloads';
  end if;
  foreach fn in array array[
    'public.gf_list_scenarios(text)', 'public.gf_save_scenario(text,jsonb)',
    'public.gf_enqueue(text,text,jsonb,text)', 'public.gf_get_job(text,uuid)',
    'public.gf_claim(integer,uuid)', 'public.gf_finish(uuid,uuid,jsonb,boolean)',
    'public.gf_job_history(text,text,integer)', 'public.gf_publish_round(jsonb)',
    'public.gf_round_page(integer,integer,integer)', 'public.gf_round_detail(integer,text)'
  ]::regprocedure[] loop
    if not has_function_privilege('service_role',fn,'EXECUTE')
       or has_function_privilege('anon',fn,'EXECUTE')
       or has_function_privilege('authenticated',fn,'EXECUTE')
       or not exists (select from pg_proc where oid=fn and not prosecdef
                      and proconfig @> array['search_path=""']) then
      raise exception 'Unsafe function privileges on %', fn;
    end if;
  end loop;
end $$;

-- Exercise read paths under the actual gateway role with a disposable owner.
-- Suppress all tenant data and payloads in the result.
set local role service_role;
do $$
declare
  probe text := gen_random_uuid()::text;
begin
  if public.gf_list_scenarios(probe) is distinct from '[]'::jsonb
     or public.gf_job_history(probe,'simulation',1) is distinct from '[]'::jsonb
     or public.gf_get_job(probe,gen_random_uuid()) is not null
     or jsonb_typeof(public.gf_round_page(721,1,0)) is distinct from 'array'
     or public.gf_round_detail(721,probe) is not null then
    raise exception 'Unexpected GridFlex gateway read result';
  end if;
end $$;
select 'GridFlex access checks passed for 19 RLS tables, 12 read policies, 9 indexes, 10 service RPCs and the audit sequence' as result;
commit;
