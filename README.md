# AtomicNonsense

Astrological chart data for every human-made nuclear fission event from 1945 to 2017, built to test whether any "astrological effect" exists.

## What's here

| Path | What it is |
|---|---|
| `data/events_clean.csv` | 2,663 cleaned events from Wm. Robert Johnston's nuclear test database (2009 snapshot) plus the North Korean tests of 2013–2017. See `data/CLEANING_REPORT.md`. |
| `data/charts.sqlite.gz` | The chart database (SQLite, 57 MB unzipped): events, charts, bodies, positions, cusps, Arabic Parts. See `data/CHARTS_REPORT.md`. |
| `data/csv/` | CSV copies of the calculated tables. `positions.csv.gz` is the large one (66 MB unzipped). |
| `code/clean_events.py`, `code/build_workbook.py` | Step 1: clean the source spreadsheet. |
| `code/compute_charts.py` | Step 2: compute the charts with the Swiss Ephemeris. |
| `plan/hypotheses.md`, `code/test_hypotheses.py` | Step 3b: David's three hypotheses, fixed before testing, and their test. |
| `code/test_effects.py`, `code/plot_effects.py` | Step 3: test for an astrological effect against time-shuffled control charts, and draw the figures. |
| `data/analysis/` | Step 3 results: `EFFECTS_REPORT.md` (start here), `results.sqlite` with CSV copies, and `figures/`. |
| `plan/asteroid-numbers.csv` | The 65 asteroids, their numbers and their ephemeris file names. |

Each event is linked to its chart by `events.chart_group = charts.chart_id`. Salvo detonations, where several devices fired at the same moment, share one chart. `charts.in_default = 1` marks the 1,852 charts in the proposed analysis set.

## Rebuilding the database

```
pip install -r requirements.txt
python code/compute_charts.py --ephe path/to/ephe --root .
```

The `ephe` folder needs `sepl_18.se1`, `semo_18.se1`, `seas_18.se1` and `sefstars.txt` from the [Swiss Ephemeris repository](https://github.com/aloistr/swisseph/tree/master/ephe), plus the 59 asteroid files listed in `plan/asteroid-numbers.csv`. Ephemeris files aren't included here.

## Testing for an effect

```
python code/test_effects.py --ephe path/to/ephe --db data/charts.sqlite
python code/plot_effects.py
```

Unzip `data/charts.sqlite.gz` first. The full run takes about two hours on 4 cores; add `--reps 100` for a quick look.

## Querying

```sql
-- Sun sign of every analysis-set chart
SELECT chart_id, sign_trop FROM default_positions WHERE body = 'Sun';

-- Mars by 10-degree sector, analysis set
SELECT sector10, COUNT(*) FROM default_positions WHERE body = 'Mars' GROUP BY sector10;
```
