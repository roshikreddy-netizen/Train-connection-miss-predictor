"""Train the model, test it, draw the charts and save what the app needs.

Usage: python train.py
"""
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")  # draw charts into files, without opening windows
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import brier_score_loss, roc_auc_score

from database import build_tables, connect, run_sql_file
from download_data import download
from model import CATEGORIES, FEATURES, TIMETABLE, prepare

ROOT = Path(__file__).parent
# July only warms up the 28-day history. Then: learn, choose, and finally test.
MONTHS = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
TRAIN = ("2026-08-01", "2026-09-30")
VALIDATE = ("2026-10-01", "2026-10-31")
TEST = ("2026-11-01", "2026-11-30")
BLUE, GREY = "#2a78d6", "#8a8a85"


def sample(con, period, rows):
    """A repeatable random sample of the transfers in a period."""
    return con.execute(
        """select * from (
               select * from transfers where service_date between ? and ?
               order by hash(arrival_id || departure_id || station)
               limit ?
           )""",
        [*period, rows],
    ).df()


def fit(table, columns, categories):
    model = HistGradientBoostingClassifier(
        categorical_features="from_dtype",
        learning_rate=0.08,
        max_iter=200,
        min_samples_leaf=200,
        early_stopping=False,
        random_state=0,
    )
    model.fit(prepare(table, categories)[columns], table["missed"])
    return model


def score(name, truth, chance):
    print(f"  {name:28s} AUC {roc_auc_score(truth, chance):.3f}"
          f"   Brier {brier_score_loss(truth, chance):.4f}")


def evaluate(train, test, categories):
    """Compare three guesses, from the simplest to the full model."""
    print(f"  share of transfers missed: {test['missed'].mean():.1%}")
    everyone = train["missed"].mean()
    score("same chance for everyone", test["missed"], [everyone] * len(test))
    by_gap = train.groupby("planned_gap")["missed"].mean()
    score("planned gap only", test["missed"], test["planned_gap"].map(by_gap))
    models = {}
    for name, columns in [("timetable only", TIMETABLE), ("timetable and history", FEATURES)]:
        models[name] = fit(train, columns, categories)
        chance = models[name].predict_proba(prepare(test, categories)[columns])[:, 1]
        score(name, test["missed"], chance)
    return models["timetable and history"]


def style(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)


def save(figure, name):
    (ROOT / "figures").mkdir(exist_ok=True)
    figure.tight_layout()
    figure.savefig(ROOT / "figures" / name, dpi=150)
    plt.close(figure)


def draw_charts(model, test, categories):
    by_gap = test.groupby("planned_gap")["missed"].mean() * 100
    figure, ax = plt.subplots(figsize=(7, 4))
    ax.bar(by_gap.index, by_gap.values, color=BLUE, width=0.7)
    style(ax, "Shorter transfers fail more often", "Planned minutes between trains",
          "Transfers missed (%)")
    save(figure, "miss_rate_by_gap.png")

    x = prepare(test, categories)
    result = pd.DataFrame({"predicted": model.predict_proba(x)[:, 1], "real": test["missed"]})
    groups = result.groupby(pd.qcut(result["predicted"], 10), observed=True).mean() * 100
    figure, ax = plt.subplots(figsize=(5.5, 5))
    top = groups.max().max() * 1.1
    ax.plot([0, top], [0, top], "--", color=GREY, label="perfect")
    ax.plot(groups["predicted"], groups["real"], "o-", color=BLUE, label="model")
    style(ax, "Predicted against real", "Predicted chance of missing (%)",
          "Really missed (%)")
    ax.legend(frameon=False)
    save(figure, "calibration.png")
    print("\nTen groups, from safest to riskiest (percent):")
    print(groups.round(1).to_string(index=False))

    part = x.sample(min(40_000, len(x)), random_state=0)
    importance = permutation_importance(
        model, part, result.loc[part.index, "real"],
        scoring="neg_brier_score", n_repeats=3, random_state=0,
    )
    ranked = pd.Series(importance.importances_mean, index=FEATURES).sort_values()
    figure, ax = plt.subplots(figsize=(7, 5))
    ax.barh(ranked.index, ranked.values, color=BLUE)
    style(ax, "What the model relies on", "Brier score gets worse by this much if shuffled", "")
    ax.grid(axis="x", alpha=0.25)
    ax.grid(axis="y", visible=False)
    save(figure, "importance.png")


def save_for_app(con, model, categories):
    """The app can't hold millions of rows, so keep a small summary of recent trains."""
    run_sql_file(con, "timetable.sql")
    timetable = con.execute("select * from timetable").df()
    folder = ROOT / "app_data"
    folder.mkdir(exist_ok=True)
    timetable.to_csv(folder / "timetable.csv.gz", index=False)
    joblib.dump({"model": model, "categories": categories}, folder / "model.joblib",
                compress=3)
    print(f"\nSaved the model and {len(timetable):,} timetable rows in app_data/")


def main():
    for month in MONTHS:
        download(month)
    print("Loading the data...")
    con = connect(MONTHS)
    print("Building every possible transfer...")
    build_tables(con)
    train = sample(con, TRAIN, 600_000)
    validate = sample(con, VALIDATE, 300_000)
    test = sample(con, TEST, 300_000)
    categories = {c: sorted(train[c].dropna().unique().tolist()) for c in CATEGORIES}

    print("\nOctober (used to make choices):")
    evaluate(train, validate, categories)
    print("\nNovember (the final test):")
    model = evaluate(train, test, categories)

    draw_charts(model, test, categories)
    save_for_app(con, model, categories)


if __name__ == "__main__":
    main()
