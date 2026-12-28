"""Load the downloaded files into DuckDB, a small database that runs inside Python."""
from pathlib import Path

import duckdb

ROOT = Path(__file__).parent

# One row per train per station, with short column names and proper types.
LOAD_SERVICES = """
create table services as
select
    "Service:RDT-ID"                   as service_id,
    "Service:Date"::date               as service_date,
    "Service:Type"                     as train_type,
    "Service:Company"                  as company,
    "Service:Train number"             as train_number,
    "Stop:Station code"                as station,
    "Stop:Station name"                as station_name,
    "Stop:Arrival time"::timestamptz   as arrival_time,         -- planned
    "Stop:Arrival delay"::int          as arrival_delay,        -- minutes
    "Stop:Arrival cancelled"::bool     as arrival_cancelled,
    "Stop:Departure time"::timestamptz as departure_time,       -- planned
    "Stop:Departure delay"::int        as departure_delay,      -- minutes
    "Stop:Departure cancelled"::bool   as departure_cancelled,
    "Stop:Planned platform"            as planned_platform
from read_csv(?, all_varchar = true)
"""

# The data also lists replacement buses and metros. This project is about trains.
TRAINS_ONLY = """
create view trains as
select * from services
where train_type not ilike '%bus%' and train_type not ilike 'metro%'
"""


def new_database() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("set TimeZone = 'Europe/Amsterdam'")
    return con


def connect(months: list[str]) -> duckdb.DuckDBPyConnection:
    files = [ROOT / "data" / f"services-{month}.csv.gz" for month in months]
    missing = [file.name for file in files if not file.exists()]
    if missing:
        raise FileNotFoundError(f"Run download_data.py first. Missing: {missing}")
    con = new_database()
    con.execute(LOAD_SERVICES, [[file.as_posix() for file in files]])
    con.execute(TRAINS_ONLY)
    return con


def run_sql_file(con: duckdb.DuckDBPyConnection, name: str) -> None:
    con.execute((ROOT / name).read_text(encoding="utf-8"))


def build_tables(con: duckdb.DuckDBPyConnection) -> None:
    """Create the history tables and the table of transfers."""
    run_sql_file(con, "features.sql")
    run_sql_file(con, "transfers.sql")
