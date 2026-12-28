-- Every possible transfer: you arrive on train a and leave on train b.
create table transfers as
select
    a.station,
    a.service_date,
    a.service_id                                            as arrival_id,
    b.service_id                                            as departure_id,
    date_diff('minute', a.arrival_time, b.departure_time)   as planned_gap,

    -- The answer we want to predict. Changing trains takes 2 minutes.
    b.departure_cancelled
      or date_diff('minute', a.arrival_time, b.departure_time)
         + b.departure_delay - a.arrival_delay < 2          as missed,

    -- Things you already know before you travel.
    hour(a.arrival_time)                                    as hour,
    isodow(a.service_date)                                  as weekday,
    a.train_type                                            as arrival_type,
    b.train_type                                            as departure_type,
    a.company                                               as arrival_company,
    b.company                                               as departure_company,
    coalesce(a.planned_platform = b.planned_platform, false) as same_platform,

    -- What these two trains did in the past (empty for a brand new train).
    ah.a_mean_delay, ah.a_late_share, ah.a_runs,
    dh.b_mean_delay, dh.b_cancel_share, dh.b_runs
from trains a
join trains b
  on  b.station = a.station
  and b.service_date = a.service_date
  and b.service_id <> a.service_id
  and b.departure_time between a.arrival_time + interval 2 minute
                           and a.arrival_time + interval 15 minute
left join arrival_history ah
  on  ah.train_number = a.train_number
  and ah.station = a.station
  and ah.service_date = a.service_date
left join departure_history dh
  on  dh.train_number = b.train_number
  and dh.station = b.station
  and dh.service_date = b.service_date
where not a.arrival_cancelled
  and a.station in ('UT', 'ASD', 'RTD', 'ZL', 'EHV', 'AH')
