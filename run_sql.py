"""Run the SQL pipeline: load, check, analyse, then save tables, charts and headline numbers.

    python run_sql.py              # from the files in data/raw/
    python run_sql.py --download   # fetch the TfL files first (about 60 MB a fortnight, saved as Parquet)

Every number comes from a .sql file in sql/. Python only runs the files, saves the results and draws charts.
"""
import argparse
import json

from cycles.map import build as build_map
from cycles import data, db, figures as G

OUT = db.ROOT / "outputs"
TABLES, FIGS = OUT / "tables", OUT / "figures"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true")
    args = ap.parse_args()
    if args.download:
        data.download()
    else:
        data.daily_to_csv()

    db.DB.unlink(missing_ok=True)
    con = db.connect()
    db.run_file(con, "01_load.sql")
    failed = db.run_file(con, "02_checks.sql")
    if len(failed):
        raise SystemExit("Checks failed:\n" + failed.to_string(index=False))

    TABLES.mkdir(parents=True, exist_ok=True)
    FIGS.mkdir(parents=True, exist_ok=True)
    res = {}
    for f in db.analysis_files():
        res[f[3:-4]] = db.run_file(con, f)
        res[f[3:-4]].to_csv(TABLES / f"{f[3:-4]}.csv", index=False)
    con.close()
    build_map(res["station_flows"])

    rec, clean, mon = res["reconciliation"], res["cleaning_log"].set_index("rule"), res["monthly"]
    yoy = res["year_on_year"].set_index("period")
    y1, y2 = yoy.index[0], yoy.index[1]
    wd = res["hourly_profile"].query("day_type == 'Weekday'").set_index("hour")["avg_hires_per_day"]
    official_tail = mon[mon["clean_hires"].isna()]
    headline = {
        "journeys_raw": int(rec["my_hires"].sum()), "journeys_clean": int(clean.loc["kept", "hires"]),
        "removed_pct": round(100 - float(clean.loc["kept", "pct_of_all"]), 2),
        "max_month_diff_pct": float(rec["difference_pct"].abs().max()),
        "months_within_005": int((rec["difference_pct"].abs() <= 0.05).sum()), "months": int(len(rec)),
        "hires_y1": int(yoy.loc[y1, "hires"]), "hires_y2": int(yoy.loc[y2, "hires"]),
        "hires_change_pct": round(100 * (yoy.loc[y2, "hires"] / yoy.loc[y1, "hires"] - 1), 1),
        "ebike_share_y1": float(yoy.loc[y1, "ebike_share_pct"]), "ebike_share_y2": float(yoy.loc[y2, "ebike_share_pct"]),
        "ebike_change_pct": round(100 * (yoy.loc[y2, "ebike_hires"] / yoy.loc[y1, "ebike_hires"] - 1), 1),
        "classic_change_pct": round(100 * (yoy.loc[y2, "classic_hires"] / yoy.loc[y1, "classic_hires"] - 1), 1),
        "ebike_median_min": float(yoy.loc[y2, "ebike_median_minutes"]), "classic_median_min": float(yoy.loc[y2, "classic_median_minutes"]),
        "ebike_share_first_month": float(mon["ebike_share_pct"].dropna().iloc[0]),
        "ebike_share_last_month": float(mon["ebike_share_pct"].dropna().iloc[-1]),
        "peak_8am": int(round(wd[8])), "peak_5pm": int(round(wd[17])),
        "official_to": str(official_tail["month"].max())[:10] if len(official_tail) else None,
    }
    (TABLES / "headline_numbers.json").write_text(json.dumps(headline, indent=2), encoding="utf-8")
    G.monthly(mon, FIGS / "1_monthly.png")
    G.hourly(res["hourly_profile"], FIGS / "2_hourly.png")
    G.trip_length(res["trip_length"], FIGS / "3_trip_length.png")
    print(json.dumps(headline, indent=2))


if __name__ == "__main__":
    main()
