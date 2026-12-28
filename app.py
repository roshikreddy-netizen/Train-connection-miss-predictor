"""The web app: pick a transfer and see the chance of missing it.

Run with: streamlit run app.py
"""
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

from model import FEATURES, prepare

ROOT = Path(__file__).parent
STATIONS = {
    "Utrecht Centraal": "UT", "Amsterdam Centraal": "ASD", "Rotterdam Centraal": "RTD",
    "Zwolle": "ZL", "Eindhoven Centraal": "EHV", "Arnhem Centraal": "AH",
}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@st.cache_resource
def load_model():
    return joblib.load(ROOT / "app_data" / "model.joblib")


@st.cache_data
def load_timetable():
    return pd.read_csv(ROOT / "app_data" / "timetable.csv.gz",
                       dtype={"train_number": str, "platform": str})


def minutes(clock: str) -> int:
    hours, mins = clock.split(":")
    return int(hours) * 60 + int(mins)


def connections(trains: pd.DataFrame, arriving: pd.Series) -> pd.DataFrame:
    """Departures 2 to 15 minutes after the arriving train, the same rule as transfers.sql."""
    departing = trains.dropna(subset=["departs"]).copy()
    departing["planned_gap"] = departing["departs"].map(minutes) - minutes(arriving["arrives"])
    same_train = departing["train_number"] == arriving["train_number"]
    return departing[departing["planned_gap"].between(2, 15) & ~same_train].sort_values("departs")


def predict(bundle, arriving: pd.Series, departing: pd.DataFrame, weekday: int) -> list[float]:
    rows = departing.rename(columns={"train_type": "departure_type", "company": "departure_company"})
    rows = rows.assign(
        hour=int(arriving["arrives"][:2]),
        weekday=weekday,
        arrival_type=arriving["train_type"],
        arrival_company=arriving["company"],
        same_platform=departing["platform"] == arriving["platform"],
        a_mean_delay=arriving["a_mean_delay"],
        a_late_share=arriving["a_late_share"],
        a_runs=arriving["a_runs"],
    )
    x = prepare(rows[FEATURES], bundle["categories"])
    return list(bundle["model"].predict_proba(x)[:, 1])


def main():
    st.title("Will I miss my train?")
    st.write("The chance that a transfer fails, learned from real Dutch train data.")

    timetable = load_timetable()
    station = st.selectbox("Where do you change trains?", list(STATIONS))
    day = st.selectbox("Which day?", DAYS)
    weekday = DAYS.index(day) + 1
    trains = timetable[(timetable["station"] == STATIONS[station])
                       & (timetable["weekday"] == weekday)]

    arrivals = trains.dropna(subset=["arrives"]).sort_values("arrives")
    morning = int((arrivals["arrives"] < "08:00").sum())  # start the list at 08:00
    first = st.selectbox(
        "The train you arrive on", arrivals.index, index=min(morning, len(arrivals) - 1),
        format_func=lambda i: f"{arrivals.at[i, 'arrives']}  {arrivals.at[i, 'train_type']} "
                              f"{arrivals.at[i, 'train_number']} from {arrivals.at[i, 'origin']}",
    )
    arriving = arrivals.loc[first]
    options = connections(trains, arriving)
    if options.empty:
        st.info("No train leaves 2 to 15 minutes after this one arrives.")
        return

    options = options.assign(chance=predict(load_model(), arriving, options, weekday))
    chosen = st.selectbox(
        "The train you want to catch", options.index,
        format_func=lambda i: f"{options.at[i, 'departs']}  {options.at[i, 'train_type']} "
                              f"to {options.at[i, 'destination']} "
                              f"({options.at[i, 'planned_gap']} min)",
    )
    chance = options.at[chosen, "chance"]
    st.metric("Chance you miss it", f"{chance:.0%}")
    if chance < 0.08:
        st.success("This transfer is usually fine.")
    elif chance < 0.20:
        st.warning("Some risk. Know what your next option is.")
    else:
        st.error("Risky. If you can't be late, take an earlier train.")

    st.subheader("All your options after this arrival")
    st.dataframe(
        pd.DataFrame({
            "Leaves": options["departs"],
            "To": options["destination"],
            "Minutes to change": options["planned_gap"],
            "Chance of missing": options["chance"].map("{:.0%}".format),
        }),
        hide_index=True,
    )
    st.caption(
        "An estimate from past behaviour, not live information. It doesn't know about today's "
        "disruptions. In testing it was often a few points too optimistic. The usual times come from November 2026, so check the current timetable. "
        "Data: Rijden de Treinen (CC BY 4.0)."
    )


main()
