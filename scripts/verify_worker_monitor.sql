-- Read-only. Inspect actual timer executions without triggering one.
select j.jobname, j.active, j.schedule, r.runid, r.status,
       r.start_time at time zone 'utc' as started_utc,
       r.end_time at time zone 'utc' as finished_utc,
       now() - r.start_time as age
from cron.job j
left join cron.job_run_details r using (jobid)
where j.jobname = 'gridflex-721-health'
order by r.start_time desc
limit 10;
