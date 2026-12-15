-- Read-only. Compare the exact run IDs with GitHub's event and conclusion.
select j.active, j.schedule, r.runid as cron_run, r.start_time at time zone 'UTC' as started_utc,
       r.status as cron_status, t.decision, t.run_id as github_run,
       case when t.run_id is not null then
         'https://github.com/AtharvDhiman/gridflex-protocol-bittensor/actions/runs/' || t.run_id
       end as github_url
from cron.job j
left join cron.job_run_details r using (jobid)
left join gridflex_health.github_ticks t on t.slot_utc =
  date_bin(interval '10 minutes', r.start_time, timestamptz '2000-01-01 00:04:00+00')
where j.jobname = 'gridflex-721-github'
order by r.start_time desc
limit 12;
