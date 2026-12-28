-- How has each train behaved at each station in the 28 days BEFORE a given date?
-- "Before" matters: using the same day or later days would be cheating (leakage).

-- Arriving trains: how late are they usually?
create table arrival_history as
with per_day as (
    select
        train_number, station, service_date,
        sum(arrival_delay)                  as delay_total,
        count(*) filter (arrival_delay >= 3) as late_total,
        count(*)                            as runs
    from trains
    where arrival_time is not null and not arrival_cancelled
    group by train_number, station, service_date
)
select
    train_number, station, service_date,
    sum(delay_total) over last_28_days / sum(runs) over last_28_days as a_mean_delay,
    sum(late_total)  over last_28_days / sum(runs) over last_28_days as a_late_share,
    sum(runs)        over last_28_days                              as a_runs
from per_day
window last_28_days as (
    partition by train_number, station
    order by service_date
    range between interval 28 days preceding and interval 1 day preceding
);

-- Departing trains: how often are they cancelled, and how late do they leave?
create table departure_history as
with per_day as (
    select
        train_number, station, service_date,
        sum(departure_delay)                    as delay_total,
        count(*) filter (departure_cancelled)    as cancel_total,
        count(*)                                as runs
    from trains
    where departure_time is not null
    group by train_number, station, service_date
)
select
    train_number, station, service_date,
    sum(delay_total)  over last_28_days / sum(runs) over last_28_days as b_mean_delay,
    sum(cancel_total) over last_28_days / sum(runs) over last_28_days as b_cancel_share,
    sum(runs)         over last_28_days                              as b_runs
from per_day
window last_28_days as (
    partition by train_number, station
    order by service_date
    range between interval 28 days preceding and interval 1 day preceding
);
