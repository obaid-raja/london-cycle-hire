"""Download TfL cycle hire data.

* Journey extracts: one row per hire (start and end station and time, bike, bike model, duration), published
  by TfL in fortnightly CSVs of about 60 MB. Each is converted to Parquet on arrival (about 5 MB).
* Official daily hire counts (London Datastore), used to reconcile the journey files and to extend the trend.
All analysis is done in SQL (sql/).
"""
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
BUCKET = "https://s3-eu-west-1.amazonaws.com/cycling.data.tfl.gov.uk/?list-type=2&prefix=usage-stats/"
FILES = "https://cycling.data.tfl.gov.uk/"
DAILY = ("https://data.london.gov.uk/download/2r84d/ac29363e-e0cb-47cc-a97a-e216d900a6b0/"
         "tfl-daily-cycle-hires-nov26-update.xlsx")
FIRST, LAST = (2024, 6), (2026, 5)          # two full years of journey files
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}   # TfL refuses Python's default user agent


def _get(url, path=None, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r:
                if path is None:
                    return r.read()
                with open(path, "wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
                return path
        except Exception as e:
            if i == tries - 1:
                raise
            print(f"  retry {i + 1}: {e}")
            time.sleep(15 * (i + 1))


def journey_files():
    """Every journey extract in TfL's bucket, with the start date in its name."""
    keys, token = [], None
    while True:
        url = BUCKET + (f"&continuation-token={urllib.parse.quote(token)}" if token else "")
        x = _get(url).decode()
        keys += re.findall(r"<Key>(usage-stats/\d+JourneyDataExtract[^<]+\.csv)</Key>", x)
        m = re.search(r"<NextContinuationToken>(.*?)</NextContinuationToken>", x)
        if not m:
            return keys
        token = m.group(1)


def _start(key):
    m = re.search(r"Extract(\d{2}[A-Za-z]{3}\d{4})", key)
    return time.strptime(m.group(1), "%d%b%Y")[:2] if m else None


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    for key in sorted((k for k in journey_files() if _start(k) and FIRST <= _start(k) <= LAST), key=_start):
        pq = RAW / f"{Path(key).stem}.parquet"
        if pq.exists():
            continue
        csv = _get(FILES + urllib.parse.quote(key), RAW / f"{Path(key).stem}.csv")
        con.execute(f"COPY (SELECT * FROM read_csv('{csv.as_posix()}', header = true, all_varchar = true)) "
                    f"TO '{pq.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
        csv.unlink()
        print("downloaded", pq.name)
    xlsx = RAW / "tfl-daily-cycle-hires.xlsx"
    xlsx.write_bytes(_get(DAILY))
    daily_to_csv(xlsx)


def daily_to_csv(xlsx=RAW / "tfl-daily-cycle-hires.xlsx"):
    """The official workbook has the daily series in columns B:C of the 'Data' sheet, under a header on row 6."""
    d = pd.read_excel(xlsx, "Data", header=5, usecols="B:C")
    d.columns = ["day", "hires"]
    d = d.dropna()
    d["day"] = pd.to_datetime(d["day"]).dt.date
    d["hires"] = d["hires"].astype(int)
    d.to_csv(RAW / "official_daily_hires.csv", index=False)
    return d
