"""The list of model inputs, shared by training and by the app so they can't differ."""
import pandas as pd

TIMETABLE = [
    "planned_gap", "hour", "weekday", "station", "arrival_type", "departure_type",
    "arrival_company", "departure_company", "same_platform",
]
HISTORY = [
    "a_mean_delay", "a_late_share", "a_runs",
    "b_mean_delay", "b_cancel_share", "b_runs",
]
FEATURES = TIMETABLE + HISTORY
# Inputs that are names, not numbers.
CATEGORIES = [
    "station", "arrival_type", "departure_type",
    "arrival_company", "departure_company",
]


def prepare(table: pd.DataFrame, categories: dict[str, list[str]]) -> pd.DataFrame:
    """Turn a table of transfers into the exact columns and types the model expects."""
    x = table[FEATURES].copy()
    for column in CATEGORIES:
        known = x[column].where(x[column].isin(categories[column]))  # unknown -> empty
        x[column] = pd.Categorical(known, categories=categories[column])
    for column in HISTORY:
        x[column] = x[column].astype("float64")
    return x
