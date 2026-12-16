-- Hosted read-only check. No auth users, tenant records or credentials needed.
begin read only;
set local search_path = pg_catalog;
do $$
declare
  rel regclass := 'gridflex_workspace.entries'::regclass;
  fn regprocedure;
  principal text;
begin
  if not exists (select from pg_class where oid=rel and relkind='r' and relrowsecurity)
     or (select count(*) from pg_policy where polrelid=rel)<>1
     or not exists (select from pg_policy where polrelid=rel and polname='own_simulations'
                    and polcmd='*' and polroles=array['authenticated'::regrole::oid]
                    and polqual is not null and polwithcheck is not null) then
    raise exception 'Expected a single authenticated owner policy';
  end if;
  foreach principal in array array['anon','authenticated','service_role'] loop
    if has_schema_privilege(principal,'gridflex_workspace','USAGE')<>(principal='authenticated')
       or has_schema_privilege(principal,'gridflex_workspace','CREATE')
       or has_table_privilege(principal,rel,'SELECT')<>(principal='authenticated')
       or has_table_privilege(principal,rel,'DELETE')<>(principal='authenticated')
       or has_table_privilege(principal,rel,'INSERT,UPDATE,TRUNCATE,REFERENCES,TRIGGER')
       or has_any_column_privilege(principal,rel,'UPDATE,REFERENCES')
       or exists (
         select from pg_attribute a where a.attrelid=rel and a.attnum>0 and not a.attisdropped
           and has_column_privilege(principal,rel,a.attnum,'INSERT') is distinct from (
             principal='authenticated' and attname in ('slot','scenario','result')
           )
       ) then
      raise exception 'Unexpected workspace grants for %',principal;
    end if;
    foreach fn in array array[
      'public.gf_workspace_save(jsonb,jsonb)', 'public.gf_workspace_list()',
      'public.gf_workspace_get(uuid)', 'public.gf_workspace_delete(uuid)'
    ]::regprocedure[] loop
      if has_function_privilege(principal,fn,'EXECUTE')<>(principal='authenticated')
         or not exists (select from pg_proc where oid=fn and not prosecdef
                        and proconfig @> array['search_path=""']) then
        raise exception 'Unexpected access to % for %',fn,principal;
      end if;
    end loop;
  end loop;
end $$;
set local role authenticated;
do $$
declare
  probe uuid := gen_random_uuid();
begin
  perform set_config('request.jwt.claim.sub',probe::text,true);
  perform set_config('request.jwt.claims',jsonb_build_object('sub',probe,'is_anonymous',false)::text,true);
  if auth.uid() is distinct from probe or auth.jwt()->>'is_anonymous' is distinct from 'false'
     or public.gf_workspace_list() is distinct from '[]'::jsonb
     or public.gf_workspace_get(gen_random_uuid()) is not null then
    raise exception 'Unexpected workspace read result';
  end if;
end $$;
select 'Workspace checks passed: private RLS table, four restricted RPCs and isolated reads' as result;
rollback;
