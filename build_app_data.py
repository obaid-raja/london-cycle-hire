"""Build the small files the app reads (data/app/) from the journey database. Run after run_sql.py.

    python build_app_data.py             # uses the saved weather and dock files
    python build_app_data.py --refresh   # also downloads weather, bank holidays and station dock counts again
    python build_app_data.py --part forecast    # only the demand forecast, when TfL publishes new daily counts
"""
import argparse
import json

import numpy as np
import pandas as pd

from cycles import db, forecast, live, risk

APP = db.ROOT / "data" / "app"
TEST_MONTHS = pd.period_range("2025-06", "2026-11", freq="M")
OUTAGE = 1000        # days with fewer hires than this are service or recording outages, not demand


def refresh():
    end = official().index.max().date()
    forecast.archive_weather("2023-01-01", end).round(2).to_csv(APP / "weather_observed.csv")
    forecast.archive_weather("2024-04-01", end, ahead=True).round(2).to_csv(APP / "weather_day_ahead.csv")
    events = forecast._get("https://www.gov.uk/bank-holidays.json")["england-and-wales"]["events"]
    (APP / "bank_holidays.json").write_text(json.dumps([e["date"] for e in events]), encoding="utf-8")
    live.fetch().drop(columns=["bikes", "ebikes", "free"]).to_csv(APP / "docks.csv", index=False)


def official():
    return pd.read_csv(db.ROOT / "data/raw/official_daily_hires.csv", parse_dates=["day"]).set_index("day")["hires"]


def save_models(**parts):
    path = APP / "models.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    path.write_text(json.dumps(old | parts, indent=1), encoding="utf-8")
    print({k: {a: b for a, b in v.items() if a != "coef"} if isinstance(v, dict) else v for k, v in parts.items()})


def read_weather(name):
    return pd.read_csv(APP / f"{name}.csv", parse_dates=["day"]).set_index("day")


def build_forecast():
    hires, observed, ahead = official(), read_weather("weather_observed"), read_weather("weather_day_ahead")
    hires.loc["2019-01-01":].to_csv(APP / "daily.csv")
    outages = hires[(hires < OUTAGE) & (hires.index >= forecast.TRAIN_FROM)]
    hires = hires[hires >= OUTAGE]
    holidays = pd.to_datetime(json.loads((APP / "bank_holidays.json").read_text()))
    b = forecast.backtest(hires, observed, ahead, holidays, TEST_MONTHS)
    b.round(0).to_csv(APP / "backtest.csv")
    ratio = b["actual"] / b["model"]
    coef, level = forecast.fit(hires, observed, holidays)
    return {"coef": coef.tolist(), "level": level, "data_to": str(hires.index.max().date()), "test_days": len(b), "outages": [str(d.date()) for d in outages.index],
            "lo80": float(ratio.quantile(0.1)), "hi80": float(ratio.quantile(0.9)),
            "median_error": float(100 * (b["model"] / b["actual"] - 1).abs().median()),
            "mape": {c: forecast.mape(b, c) for c in ("model", "last_four_weeks", "year_ago")}}


def build_journeys():
    con = db.connect(":memory:")
    con.execute(f"ATTACH '{db.DB.as_posix()}' AS j (READ_ONLY); USE j;")

    def query(name):
        return con.sql((db.SQL / "app" / f"{name}.sql").read_text(encoding="utf-8")).df()

    days = query("replay_days")
    con.register("replay_days", days)
    tables = {"replay_days": days} | {n: query(n) for n in
              ("stations", "station_hourly", "station_monthly", "routes", "pulse", "replay_trips")}
    for name, t in tables.items():
        t.to_parquet(APP / f"{name}.parquet", compression="zstd", index=False)
        print(f"{name:16} {len(t):>8,} rows")

    ids = tables["stations"]["station_id"].tolist()
    net, active = risk.dense(query("quarter_hours"), ids)
    con.close()
    classes = np.array([risk.day_class(risk.START + pd.Timedelta(days=i)) for i in range(risk.DAYS)])
    np.savez_compressed(APP / "risk.npz", table=risk.fit(net, active, classes), ids=np.array(ids))
    v = risk.validate(net, active, classes)
    risk.calibration(v).round(4).to_csv(APP / "risk_calibration.csv", index=False)
    save_models(risk={k: round(risk.brier(v, c), 4) for k, c in
                      (("model", "p"), ("without_season", "p_no_season"), ("network_average", "p_average"))},
                risk_checks=int(v["n"].sum()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--part", choices=["journeys", "forecast"])
    args = ap.parse_args()
    APP.mkdir(parents=True, exist_ok=True)
    if args.refresh:
        refresh()
    if args.part != "forecast":
        build_journeys()
    if args.part != "journeys":
        save_models(forecast=build_forecast())


if __name__ == "__main__":
    main()
