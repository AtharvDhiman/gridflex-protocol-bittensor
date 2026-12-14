begin;

create index gf_job_history on public.simulation_jobs(owner,kind,created_at desc,id desc);

create function public.gf_job_history(p_owner text, p_kind text, p_limit integer)
returns jsonb language sql stable set search_path='' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'id',j.id,'kind',j.kind,'status',j.status,'attempts',j.attempts,
    'created_at',extract(epoch from j.created_at),'result',r.result
  ) order by j.created_at desc,j.id desc),'[]'::jsonb)
  from (
    select id,kind,status,attempts,created_at from public.simulation_jobs
    where owner=p_owner and kind=p_kind
    order by created_at desc,id desc limit least(greatest(p_limit,1),20)
  ) j left join public.simulation_results r on r.job_id=j.id
$$;
revoke all on function public.gf_job_history(text,text,integer) from public, anon, authenticated;
grant execute on function public.gf_job_history(text,text,integer) to service_role;

create table public.validator_publications (
  challenge_id text primary key,
  netuid integer not null check(netuid between 1 and 65535),
  hotkey text not null,
  block bigint not null check(block>0),
  observed_at double precision not null,
  payload jsonb not null,
  unique(netuid,hotkey,block)
);
create index gf_publication_recency on public.validator_publications(netuid,observed_at desc,block desc,challenge_id);
alter table public.validator_publications enable row level security;
revoke all on public.validator_publications from public,anon,authenticated;
grant select,insert on public.validator_publications to service_role;

create function public.gf_publish_round(p_report jsonb) returns text
language plpgsql set search_path='' as $$
declare rid text := p_report->'challenge'->>'challenge_id';
begin
  insert into public.validator_publications(challenge_id,netuid,hotkey,block,observed_at,payload)
  values(rid,(p_report->>'netuid')::int,p_report->>'hotkey',(p_report->>'block')::bigint,
    (p_report->>'observed_at')::double precision,p_report)
  on conflict do nothing;
  if found then return 'created'; end if;
  if exists(select 1 from public.validator_publications where challenge_id=rid and payload=p_report) then
    return 'duplicate';
  end if;
  return 'conflict';
end
$$;
create function public.gf_round_page(p_netuid integer,p_limit integer,p_offset integer) returns jsonb
language sql stable set search_path='' as $$
  select coalesce(jsonb_agg(payload order by observed_at desc,block desc,challenge_id),'[]'::jsonb)
  from (select payload,observed_at,block,challenge_id from public.validator_publications
    where netuid=p_netuid order by observed_at desc,block desc,challenge_id
    limit least(greatest(p_limit,1),21) offset greatest(p_offset,0)) rows
$$;
create function public.gf_round_detail(p_netuid integer,p_id text) returns jsonb
language sql stable set search_path='' as $$
  select payload from public.validator_publications where netuid=p_netuid and challenge_id=p_id
$$;
revoke all on function public.gf_publish_round(jsonb),public.gf_round_page(integer,integer,integer),
  public.gf_round_detail(integer,text) from public,anon,authenticated;
grant execute on function public.gf_publish_round(jsonb),public.gf_round_page(integer,integer,integer),
  public.gf_round_detail(integer,text) to service_role;

commit;
