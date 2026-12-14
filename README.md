# London's Bike Share: Who Rides, When, and Where the Bikes Run Out

**Every Santander Cycles hire in London from June 2024 to May 2026, 18.1 million journeys, analysed in SQL. How is demand changing, are e-bikes replacing classic bikes, and which docking stations run empty at rush hour?**

[![tests](https://github.com/obaid-raja/london-cycle-hire/actions/workflows/tests.yml/badge.svg)](https://github.com/obaid-raja/london-cycle-hire/actions/workflows/tests.yml)
![SQL](https://img.shields.io/badge/SQL-DuckDB-FFF000?logo=duckdb&logoColor=black)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Data](https://img.shields.io/badge/Data-TfL_Open_Data-0f9d8a)
![Rows](https://img.shields.io/badge/Journeys-18.1_million-7c4dff)
![Status](https://img.shields.io/badge/Status-in_progress-E97627)

> **Work in progress.** Done so far: downloading and cleaning two years of journey files, reconciling them with TfL's official hire counts, and the demand and e-bike analysis. Next: which docking stations empty and fill at rush hour (the rebalancing problem), the effect of weather, and an interactive map.

## At a glance

| 18.1m | +0.8% | 15% → 19% | 0.29% |
|:---:|:---:|:---:|:---:|
| hires in two years, 17.96m after cleaning | change in hires from the first year to the second: demand is flat | e-bike share of hires, first year to second; e-bike hires up 25%, classic down 3.5% | largest gap in any month between my count and TfL's official figure |

## The question

Bike share only works if there is a bike at the station when someone wants one, and a free dock where they want to leave it. That depends on when and where people ride, and on what they ride. TfL publishes every hire: start and end station, time, bike, bike type and duration. Two years of it is 18 million rows.

## Findings so far

**1. Demand is flat, but the mix is changing fast.** Hires rose just **0.8%**, from 8.94 million (June 2024 to May 2025) to 9.02 million (June 2025 to May 2026). Within that, **e-bike hires rose 25% and classic hires fell 3.5%**. E-bikes went from 8% of hires in June 2024 to 18% by early 2025, and have edged up to 19% since. The extra 341,000 e-bike hires were largely offset by 266,000 fewer classic hires.

![Monthly hires by bike type](outputs/figures/1_monthly.png)

**2. Weekdays are for commuting, weekends for leisure.** On an average weekday, about **3,100 hires start between 8am and 9am** and 2,860 between 5pm and 6pm, with a dip at lunchtime. At weekends there is no rush hour: hires build to a plateau of about 1,700 an hour from midday to 4pm.

![Hires by hour, weekdays and weekends](outputs/figures/2_hourly.png)

**3. E-bike trips are longer.** The median e-bike hire lasts **15.4 minutes**, against 12.9 for a classic bike. Only 26% of e-bike hires are under 10 minutes, against 37% of classic hires, and 41% last 10 to 20 minutes. Because e-bikes are also faster, the longer hires suggest they are used for longer journeys, not just to save effort on the same ones.

![Trip length by bike type](outputs/figures/3_trip_length.png)

## The SQL

All analysis is in [`sql/`](sql/), run in order by [`run_sql.py`](run_sql.py) on a DuckDB database.

| File | Question | SQL used |
|---|---|---|
| [`01_load.sql`](sql/01_load.sql) | Load 48 files into one table and flag bad rows | `read_parquet` over a file pattern, `try_strptime` for two date formats, `CASE` cleaning rules |
| [`02_checks.sql`](sql/02_checks.sql) | Does my count match TfL's official count each month? | CTEs, `UNION ALL` of checks; the pipeline stops if any fails |
| [`03_reconciliation.sql`](sql/03_reconciliation.sql) | The monthly comparison in full | join of two monthly series |
| [`04_cleaning_log.sql`](sql/04_cleaning_log.sql) | How many rows each rule removed | window `sum() OVER ()` for shares |
| [`05_monthly.sql`](sql/05_monthly.sql) | Hires, e-bike share and change on a year earlier | `FILTER`, `median`, `LAG(..., 12)`, `LEFT JOIN` to official counts |
| [`06_year_on_year.sql`](sql/06_year_on_year.sql) | First year against second, by bike type | `CASE` periods, `FILTER` aggregates |
| [`07_hourly_profile.sql`](sql/07_hourly_profile.sql) | When do people ride? | count per day and hour, then average over days of each type |
| [`08_trip_length.sql`](sql/08_trip_length.sql) | How long are hires, by bike type? | `CASE` buckets, window `sum() OVER (PARTITION BY ...)` |

## How I built it

- **Data.** 48 fortnightly journey files from TfL's open data bucket (about 60 MB each as CSV), converted to Parquet on download (about 5 MB each), plus TfL's official daily hire counts from the London Datastore.
- **Two date formats.** Older files write `14/08/2024 23:59`, newer ones `2026-05-31 23:59`. Both are parsed explicitly, and the pipeline stops if any start date fails.
- **Reconciled with TfL.** My monthly counts match TfL's official published hire counts within **0.29%** in every month, and within 0.05% in 18 of 24 months.
- **Cleaning, counted.** 0.83% of hires are excluded, and each rule is logged ([`cleaning_log.csv`](outputs/tables/cleaning_log.csv)): bikes re-docked at the same station within a minute (138,421), hires longer than 24 hours (12,321) and hires with no end station (184).

**Tools:** SQL (DuckDB), Python, pandas, Matplotlib, pytest, GitHub Actions

<details>
<summary><b>Assumptions and limitations</b></summary>

- **Duration, not distance.** TfL publishes start and end stations and times, not routes, so trip length is measured in minutes.
- **Hires, not people.** A regular commuter makes hundreds of hires; the data has no rider identifiers.
- **Re-docks.** A hire under a minute that ends where it started is treated as a bike being re-docked, not a journey. Short hires between two different stations are kept.

</details>

<details>
<summary><b>Run it yourself</b></summary>

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python run_sql.py --download      # download two years of TfL files (about 3 GB of CSV, stored as 290 MB of Parquet)
python run_sql.py                 # re-run the SQL on files already downloaded
pip install pytest && pytest      # tests: date formats, cleaning rules, hourly averages, TfL reconciliation, every query runs
```

</details>

---

Data: Powered by TfL Open Data ([cycle hire usage statistics](https://cycling.data.tfl.gov.uk/)). Official daily hire counts: Transport for London via the [London Datastore](https://data.london.gov.uk/dataset/number-bicycle-hires), Open Government Licence.
Built by **Obaid Ullah Masood Raja** · [LinkedIn](https://www.linkedin.com/in/raja-obaid) · [More projects](https://github.com/obaid-raja)
