# London's Bike Share: Where Will the Next Bike Be?

**18.1 million Santander Cycles hires, analysed in SQL and joined to TfL's live feed. Which stations are about to run out of bikes or docks, which van trips would help most, and how many people will ride tomorrow?**

[![tests](https://github.com/obaid-raja/london-cycle-hire/actions/workflows/tests.yml/badge.svg)](https://github.com/obaid-raja/london-cycle-hire/actions/workflows/tests.yml)
![SQL](https://img.shields.io/badge/SQL-DuckDB-FFF000?logo=duckdb&logoColor=black)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Data](https://img.shields.io/badge/Data-TfL_Open_Data-0f9d8a)
![Rows](https://img.shields.io/badge/Journeys-18.1_million-7c4dff)

[![Every hire on London's busiest day, moving across the map through the morning peak](docs/replay.gif)](docs/app.png)

*Hires on 9 September 2025, the busiest day in the data (about 4% are not drawn because their station has since left TfL's list). Orange stations have lost bikes since midnight; blue stations have gained them.*

## At a glance

| 18.1m | 15% → 19% | 0.071 vs 0.110 | 9.0% vs 15.4% |
|:---:|:---:|:---:|:---:|
| hires in two years, within 0.29% of TfL's own count in every month | e-bike share of hires, first year to second, while total hires stayed flat (+0.8%) | error of the run-empty/run-full risk on a year it had not seen, against a network average (Brier score, lower is better) | average error of the daily demand forecast over 18 unseen months, against the same day last year |

## The app

| Page | What it does |
|---|---|
| **Replay a day** | Animates every hire on a typical weekday, a typical weekend day, the busiest day or the wettest weekday, and shows bikes piling up and draining away |
| **Live network** | Takes TfL's live stock and gives each station's chance of running empty or full in the next 1 to 3 hours, then plans the van trips that help most. Works as a what-if too |
| **Stations** | When bikes leave and arrive, how many the station needs to hold at each hour, and where its riders go |
| **Plan a ride** | Classic and e-bike times from real hires, and the chance of finding a bike and a free dock |
| **Demand** | A seven-day forecast, a weather what-if and the full backtest |
| **How it works** | Checks, calibration, limits and every SQL query |

Run it with `streamlit run app.py`. If TfL's feed is down, the live page switches to a scenario. A [standalone station map](outputs/map.html) of rush-hour flows also works offline: download it and open it in a browser.

## The question

Bike share only works if there is a bike at the station when someone wants one, and a free dock where they want to leave it. That depends on when and where people ride, and on what they ride. TfL publishes every hire: start and end station, time, bike, bike type and duration. Two years of it is 18 million rows.

## Findings

**1. Demand is flat, but the mix is changing fast.** Hires rose just **0.8%**, from 8.94 million (June 2024 to May 2025) to 9.02 million (June 2025 to May 2026). Within that, **e-bike hires rose 25% and classic hires fell 3.5%**. E-bikes went from 8% of hires in June 2024 to 18% by early 2025, and have edged up to 19% since. The extra 341,000 e-bike hires were largely offset by 266,000 fewer classic hires.

![Monthly hires by bike type](outputs/figures/1_monthly.png)

**2. Weekdays are for commuting, weekends for leisure.** On an average weekday, about **3,100 hires start between 8am and 9am** and 2,860 between 5pm and 6pm, with a dip at lunchtime. At weekends there is no rush hour: hires build to a plateau of about 1,700 an hour from midday to 4pm.

![Hires by hour, weekdays and weekends](outputs/figures/2_hourly.png)

**3. E-bike trips are longer.** The median e-bike hire lasts **15.4 minutes**, against 12.9 for a classic bike. Only 26% of e-bike hires are under 10 minutes, against 37% of classic hires, and 41% last 10 to 20 minutes. Because e-bikes are also faster, the longer hires suggest they are used for longer journeys, not just to save effort on the same ones.

![Trip length by bike type](outputs/figures/3_trip_length.png)

**4. Waterloo reverses direction at rush hour.** At Waterloo Station 3 an average of **149 more bikes left than arrived** from 07:00 to 10:00 on weekdays. From 16:00 to 19:00, **148 more arrived than left**. Queen Street 1 in Bank gained 68 bikes each morning. Prioritise bike supply at Waterloo and free docks in Bank before the morning peak. Check live inventory before moving bikes.

[Station flows](outputs/tables/station_flows.csv) count starts and ends independently across 520 weekdays, including holidays and zero-activity days. Terminal numbers are padded to six digits. The current TfL directory locates 788 of 829 historical IDs. Closures and station moves can affect comparisons. The data cannot tell us when a station was empty or full, how many hires were lost, or how operators redistributed bikes.

**5. Wet weekends showed a larger drop in hires.** On each day with at least 1 mm of precipitation, I compared hires with the mean for days below 1 mm in the same calendar month and year, separating weekdays and weekends.

| Wet days | Mean hires | Matched dry mean | Difference |
|---|---:|---:|---:|
| 168 weekdays | 24,020 | 27,188 | −11.7% |
| 71 weekend days | 17,119 | 20,198 | −15.2% |

Each wet day has equal weight. [Daily weather and hires](outputs/tables/weather.csv) cover all 730 days. Central London weather is a proxy for the network. Temperature, holidays and events may also explain differences, so this comparison cannot establish causation.

**6. History predicts which stations will run out.** For each station, hour and kind of day, I counted how often riders alone would have emptied it from a given number of bikes. Rates learned from the first year held in the second: when the model said about 45%, it happened 44% of the time, and no band was out by more than 2 points. Splitting by season added almost nothing; knowing the station cut the error by 35% against a network average.

**7. An e-bike saves about 3 minutes on a 3 to 4 km trip, and almost nothing under 1 km.** This compares median times on 35,531 routes ridden at least 15 times on each type of bike. Riders choose their bike, so some of the gap may reflect who rides what.

**8. Weather and the calendar predict demand well, if tested fairly.** The forecast's average error was 9.0% over June 2025 to November 2026, against 15.4% for the same day last year and 21.8% for the last four weeks' average. It used only the weather forecast issued the day before, and counts TfL would already have published. It missed the September 2025 Tube strike, which it had no way of knowing about.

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
| [09_station_flows.sql](sql/09_station_flows.sql) | Where do bikes accumulate? | UNION ALL of endpoints, peak aggregation, terminal join |
| [10_weather.sql](sql/10_weather.sql) | How do wet days compare? | Daily join and filtered window average |

The app's tables come from [`sql/app/`](sql/app/), run by [`build_app_data.py`](build_app_data.py): station and route profiles, the replay days (picked by rule, not by eye) and the net change in bikes per station and quarter hour that feeds the risk model.

## How I built it

```mermaid
flowchart LR
    A[48 TfL journey files<br>18.1m hires] --> B[SQL: load, clean,<br>reconcile with TfL]
    B --> C[Risk of running<br>empty or full]
    B --> D[Station and<br>route profiles]
    E[Official daily counts<br>+ weather] --> F[Daily demand<br>forecast]
    G[TfL live feed] --> H[App]
    C --> H
    D --> H
    F --> H
    H --> I[Van plan:<br>integer programme]
```


- **Data.** 48 fortnightly journey files from TfL's open data bucket (about 60 MB each as CSV), converted to Parquet on download (about 5 MB each), plus TfL's official daily hire counts from the London Datastore.
- **Two date formats.** Older files write `14/08/2024 23:59`, newer ones `2026-05-31 23:59`. Both are parsed explicitly, and the pipeline stops if any start date fails.
- **Reconciled with TfL.** My monthly counts match TfL's official published hire counts within **0.29%** in every month, and within 0.05% in 18 of 24 months.
- **Cleaning, counted.** 0.83% of hires are excluded, and each rule is logged ([`cleaning_log.csv`](outputs/tables/cleaning_log.csv)): bikes re-docked at the same station within a minute (138,421), hires longer than 24 hours (12,321) and hires with no end station (184).
- **Risk model** ([`risk.py`](cycles/risk.py)). The share of comparable past days on which arrivals minus departures would have emptied or filled the station. No distribution is assumed.
- **Van plan** ([`plan.py`](cycles/plan.py)). A mixed-integer programme in SciPy picks the trips that remove the most shortage and overcrowding, within van capacity, a 3 km limit and the number of trips available.
- **Demand forecast** ([`forecast.py`](cycles/forecast.py)). A regression on log hires, with strikes and closures down-weighted. I settled the design on June 2024 to May 2025, then scored it on later months. Days under 1,000 hires (5 August 2025 and 14 to 16 November 2026) are treated as outages and left out.

**Tools:** SQL (DuckDB), Python, pandas, NumPy, SciPy (HiGHS), Plotly, Streamlit, Canvas, pytest, GitHub Actions

<details>
<summary><b>Assumptions and limitations</b></summary>

- **Duration, not distance.** TfL publishes start and end stations and times, not routes, so trip length is measured in minutes.
- **Hires, not people.** A regular commuter makes hundreds of hires; the data has no rider identifiers.
- **Re-docks.** A hire under a minute that ends where it started is treated as a bike being re-docked, not a journey. Short hires between two different stations are kept.
- **Hidden demand.** Nobody can hire from an empty station, so the history understates how many people wanted a bike, and the true risk of running empty is probably higher.
- **No stock history.** TfL doesn't publish past stock levels, so the risk is tested against rider movements, not against stations recorded as empty.
- **Van plan.** It ignores traffic, van locations, crew shifts and moves TfL already has under way.
- **Unusual days.** The live risk uses ordinary weekdays and weekends. Christmas week, strikes and events will differ.

</details>

<details>
<summary><b>Run it yourself</b></summary>

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python run_sql.py --download      # download two years of TfL files (about 3 GB of CSV, stored as 290 MB of Parquet)
python -m cycles.context          # optional refresh of bundled station and weather snapshots before rerunning SQL
python run_sql.py                 # re-run the SQL on files already downloaded
python build_app_data.py          # rebuild the app's data and models (add --refresh for new weather and dock counts)
streamlit run app.py              # open the app: its data is in the repo, so this works without the steps above
pip install pytest && pytest      # tests: date formats, cleaning rules, hourly averages, TfL reconciliation, every query runs
```

</details>

---

Data: Powered by TfL Open Data ([cycle hire usage statistics](https://cycling.data.tfl.gov.uk/)). Official daily hire counts: Transport for London via the [London Datastore](https://data.london.gov.uk/dataset/number-bicycle-hires), Open Government Licence.
Station coordinates from [TfL BikePoint](https://api.tfl.gov.uk/BikePoint). Daily weather from [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), aggregated for London local days.

Offline map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The [London extract](data/london.json) is available under the [Open Database Licence 1.0](https://opendatacommons.org/licenses/odbl/1-0/). It includes major roads, parks, neighbourhood labels and the Thames centreline, drawn at a schematic width. To rebuild it, export the Overpass query in [cycles/basemap.py](cycles/basemap.py) as raw JSON and run `python -m cycles.basemap extract.json` before running the SQL pipeline.

Built by **Obaid Ullah Masood Raja** · [LinkedIn](https://www.linkedin.com/in/raja-obaid) · [More projects](https://github.com/obaid-raja)
