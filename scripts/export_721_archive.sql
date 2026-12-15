-- Generated from the public testnet archive. No live publications or user data.
begin;
do $import$
declare
  src jsonb := $archive$__ARCHIVE_JSON__$archive$::jsonb;
  r jsonb := src->'round';
  w jsonb := src->'receipt';
  c jsonb := r->'challenge';
  b jsonb := src->'benchmark';
  m jsonb;
  sid uuid;
  rid uuid;
begin
  insert into public.chain_snapshots(network,netuid,block,data)
    values ('test',721,(r->>'block')::bigint,r) on conflict do nothing;
  select id into strict sid from public.chain_snapshots
    where network='test' and netuid=721 and block=(r->>'block')::bigint and data=r;
  insert into public.weight_submissions(snapshot_id,validator_hotkey,tx_hash,status,data)
    values (sid,r->>'hotkey',w->>'extrinsic_hash','confirmed',w) on conflict do nothing;
  if not exists (select from public.weight_submissions where snapshot_id=sid
      and validator_hotkey=r->>'hotkey' and tx_hash=w->>'extrinsic_hash'
      and status='confirmed' and data=w) then raise exception 'Receipt mismatch'; end if;
  insert into public.challenges(id,commitment,public_data,expires_at)
    values (c->>'challenge_id',r->>'commitment',c,to_timestamp((c->>'expires_at')::float8))
    on conflict do nothing;
  if not exists (select from public.challenges where id=c->>'challenge_id'
      and commitment=r->>'commitment' and public_data=c) then
    raise exception 'Challenge mismatch';
  end if;
  for m in select value from jsonb_array_elements(r->'ranking') loop
    insert into public.miner_responses(challenge_id,miner_hotkey,digest,data)
      values (c->>'challenge_id',m->>'hotkey',m->>'behavior_digest',m->'dispatch')
      on conflict do nothing;
    select id into strict rid from public.miner_responses where challenge_id=c->>'challenge_id'
      and miner_hotkey=m->>'hotkey' and digest=m->>'behavior_digest' and data=m->'dispatch';
    insert into public.validation_results(response_id,validator_hotkey,valid,reward,data)
      values (rid,r->>'hotkey',(m->'report'->>'valid')::boolean,(m->>'reward')::float8,m-'dispatch')
      on conflict do nothing;
    if not exists (select from public.validation_results where response_id=rid
        and validator_hotkey=r->>'hotkey' and data=m-'dispatch'
        and valid=(m->'report'->>'valid')::boolean and reward=(m->>'reward')::float8) then
      raise exception 'Validation mismatch';
    end if;
  end loop;
  for m in select value from jsonb_array_elements(src->'models') loop
    insert into public.model_registry(model,version,sha256,data)
      values (m->>'id',m->>'version',m->>'sha256',m) on conflict do nothing;
    if not exists (select from public.model_registry where model=m->>'id' and version=m->>'version'
        and sha256=m->>'sha256' and data=m) then raise exception 'Model mismatch'; end if;
  end loop;
  insert into public.benchmarks(id,provenance,data)
    values ((b->>'id')::uuid,b->>'provenance',b) on conflict do nothing;
  if not exists (select from public.benchmarks where id=(b->>'id')::uuid and data=b
      and provenance=b->>'provenance') then raise exception 'Benchmark mismatch'; end if;
end $import$;
select 'Verified public archive imported' as result;
commit;
