# Will I miss my train?

Predicts the chance that a transfer between two Dutch trains fails, because the first train is late or the second one is cancelled. It covers Utrecht, Amsterdam, Rotterdam, Zwolle, Eindhoven and Arnhem.

## Result

Tested on November 2026, a month the model never saw (15.8% of transfers were missed).

| Method | AUC (0.5 is guessing) | Brier score (lower is better) |
|---|---|---|
| Same chance for everyone | 0.500 | 0.1345 |
| Planned minutes between trains only | 0.633 | 0.1295 |
| Model, timetable information only | 0.699 | 0.1214 |
| **Model, timetable and each train's last 28 days** | **0.781** | **0.1062** |

![Shorter transfers fail more often](figures/miss_rate_by_gap.png)

## Run it

You need Python 3.12 or newer. In a terminal in this folder (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
```

The app opens in your browser. It uses the model saved in `app_data`, so nothing needs training first.

To rebuild everything from the raw data (downloads about 170 MB):

```powershell
.venv\Scripts\python train.py
.venv\Scripts\python -m pytest
```

## How it works

| File | Job |
|---|---|
| `download_data.py` | Fetches one file per month |
| `database.py` | Loads the files into DuckDB and drops buses and metros |
| `features.sql` | Each train's record over the 28 days before a date |
| `transfers.sql` | Every possible transfer, and whether it was missed |
| `model.py` | The list of model inputs |
| `train.py` | Trains on August and September, checks on October, tests on November |
| `timetable.sql` | The small summary the app uses |
| `app.py` | The web app |
| `tests/` | Checks on made-up trains, including that history never looks ahead |

## Limits

- The model was a few points too optimistic in November. See `figures/calibration.png`.
- A transfer counts as missed if fewer than 2 minutes are left, or the second train is cancelled. Real walking times differ by platform.
- It lists every pair of trains, including ones nobody would take, such as going straight back.
- Much of its skill comes from knowing which trains were often cancelled lately, which partly reflects planned works.
- It doesn't use live delays, and the app's timetable is from November 2026. The Dutch timetable changed in December.

![Predicted against real](figures/calibration.png)

## Data

[Rijden de Treinen](https://www.rijdendetreinen.nl/en/open-data/train-archive), licensed CC BY 4.0.
