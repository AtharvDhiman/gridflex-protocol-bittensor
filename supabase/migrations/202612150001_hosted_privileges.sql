-- Hosted projects can automatically grant ALL on new objects. Rebuild only
-- GridFlex grants, leaving project defaults and unrelated objects untouched.
begin;

revoke all on table
  public.organizations, public.memberships, public.buildings, public.energy_assets,
  public.energy_profiles, public.scenarios, public.simulation_jobs, public.simulation_results,
  public.audit_logs, public.chain_snapshots, public.weight_submissions, public.challenges,
  public.miner_responses, public.validation_results, public.model_registry, public.benchmarks,
  public.forecasts, public.economic_scenarios, public.validator_publications
from public, anon, authenticated, service_role;
revoke all on sequence public.audit_logs_id_seq from public, anon, authenticated, service_role;

-- Preserve the original RLS-backed, read-only client surface.
grant select on public.model_registry, public.benchmarks to anon, authenticated;
grant select on public.memberships, public.organizations, public.buildings, public.energy_assets,
  public.energy_profiles, public.scenarios, public.simulation_results,
  public.forecasts, public.economic_scenarios to authenticated;
grant select(id,owner,kind,status,attempts,created_at) on public.simulation_jobs to authenticated;

-- Invoker RPCs need write access only for the actions they implement.
grant select, insert on public.scenarios, public.simulation_results,
  public.validator_publications to service_role;
grant select, insert, update on public.simulation_jobs to service_role;
grant insert on public.audit_logs to service_role;
grant usage on sequence public.audit_logs_id_seq to service_role;

-- Retain the explicit application grants from the first migration on
-- non-queue data, without hosted defaults such as TRUNCATE or TRIGGER.
grant select, insert, update, delete on
  public.organizations, public.memberships, public.buildings, public.energy_assets,
  public.energy_profiles, public.chain_snapshots, public.weight_submissions,
  public.challenges, public.miner_responses, public.validation_results, public.model_registry,
  public.benchmarks, public.forecasts, public.economic_scenarios
to service_role;

-- Existing migrations grant execution to service_role. Revoke any client
-- defaults again without changing signatures, implementations or policies.
revoke all on function public.gf_list_scenarios(text), public.gf_save_scenario(text,jsonb),
  public.gf_enqueue(text,text,jsonb,text), public.gf_get_job(text,uuid),
  public.gf_claim(integer,uuid), public.gf_finish(uuid,uuid,jsonb,boolean),
  public.gf_job_history(text,text,integer), public.gf_publish_round(jsonb),
  public.gf_round_page(integer,integer,integer), public.gf_round_detail(integer,text)
from public, anon, authenticated;

commit;
