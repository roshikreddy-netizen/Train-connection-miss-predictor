-- One row per train, station and weekday, based on the last 28 days of data.
-- It holds the usual planned times and how the train behaved in that period.
create or replace table timetable as
with recent as (
    select * from trains
    where service_date > (select max(service_date) from trains) - 28
),
route as (   -- where each train starts and ends
    select
        service_id,
        arg_min(station_name, coalesce(departure_time, arrival_time)) as origin,
        arg_max(station_name, coalesce(arrival_time, departure_time)) as destination
    from recent
    group by service_id
),
stops as (
    select
        recent.*, route.origin, route.destination,
        isodow(service_date)             as weekday,
        strftime(arrival_time, '%H:%M')   as arrives,
        strftime(departure_time, '%H:%M') as departs
    from recent join route using (service_id)
    where station in ('UT', 'ASD', 'RTD', 'ZL', 'EHV', 'AH')
)
,
usual as (   -- the planned times on each weekday
    select
        station, weekday, train_number,
        mode(train_type)        as train_type,
        mode(company)           as company,
        mode(origin)            as origin,
        mode(destination)       as destination,
        mode(arrives)           as arrives,
        mode(departs)           as departs,
        mode(planned_platform)  as platform
    from stops
    group by station, weekday, train_number
    having count(*) >= 2   -- skip one-off trains
),
behaviour as (   -- the same measures as features.sql, over all weekdays together
    select
        station, train_number,
        avg(arrival_delay) filter (arrives is not null and not arrival_cancelled)             as a_mean_delay,
        avg((arrival_delay >= 3)::int) filter (arrives is not null and not arrival_cancelled)  as a_late_share,
        count(*) filter (arrives is not null and not arrival_cancelled)                       as a_runs,
        avg(departure_delay) filter (departs is not null)                                     as b_mean_delay,
        avg(departure_cancelled::int) filter (departs is not null)                            as b_cancel_share,
        count(*) filter (departs is not null)                                                 as b_runs
    from stops
    group by station, train_number
)
select * from usual join behaviour using (station, train_number)
