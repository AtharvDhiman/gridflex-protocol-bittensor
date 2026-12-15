-- Read-only. Inspect actual timer executions without triggering one.
select j.jobname, j.active, j.schedule, r.runid, r.status,
       case when r.status = 'failed' then left(split_part(r.return_message, chr(10), 1), 180) end as failure,
       r.start_time at time zone 'utc' as started_utc,
       r.end_time at time zone 'utc' as finished_utc,
       r.start_time - lag(r.start_time) over (partition by j.jobid order by r.start_time) as since_previous,
       now() - r.start_time as age
from cron.job j
left join cron.job_run_details r using (jobid)
where j.jobname = 'gridflex-721-health'
order by r.start_time desc
limit 10;
