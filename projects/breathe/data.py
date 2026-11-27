"""Hourly PM2.5 at the US Embassy monitor, New Delhi (OpenAQ location 8118), from the public OpenAQ
data archive on AWS (no key): s3://openaq-data-archive/records/csv.gz/locationid=8118/year=YYYY/month=MM/."""
import gzip
import io
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from shared import sources as S

BUCKET = "https://openaq-data-archive.s3.amazonaws.com"
LOCATION = 8118


def _list(prefix):
    keys, token = [], None
    while True:
        url = f"{BUCKET}/?list-type=2&prefix={prefix}" + (f"&continuation-token={urllib.parse.quote(token)}" if token else "")
        with urllib.request.urlopen(urllib.request.Request(url, headers=S.UA), timeout=60) as r:
            body = r.read().decode()
        keys += re.findall(r"<Key>([^<]+)</Key>", body)
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", body)
        if not m:
            return keys
        token = m.group(1)


def _fetch(key):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{BUCKET}/{key}", headers=S.UA), timeout=60) as r:
                return gzip.decompress(r.read()).decode()
        except Exception:
            time.sleep(1 + 2 * attempt)
    return ""


def year(y, current=False):
    """One year of hourly readings, cached as data/openaq_8118_YYYY.csv (current year refreshed daily)."""
    path = S.path(f"openaq_{LOCATION}_{y}.csv")
    max_age = 1 * S.DAY if current else 3650 * S.DAY
    if path.exists() and not S.REFRESH and time.time() - path.stat().st_mtime < max_age:
        return pd.read_csv(path)
    keys = _list(f"records/csv.gz/locationid={LOCATION}/year={y}/")
    with ThreadPoolExecutor(8) as ex:
        texts = list(ex.map(_fetch, keys))
    frames = [pd.read_csv(io.StringIO(t)) for t in texts if t.strip()]
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["datetime", "parameter", "value"])
    df = df[df["parameter"] == "pm25"][["datetime", "value"]]
    df.to_csv(path, index=False)
    return df


def load(first=2016):
    now = pd.Timestamp.utcnow()
    parts = [year(y, current=(y == now.year)) for y in range(first, now.year + 1)]
    df = pd.concat(parts, ignore_index=True)
    t = pd.to_datetime(df["datetime"].str.slice(0, 19))          # local time (IST) as written
    s = pd.Series(df["value"].astype(float).values, index=t).sort_index()
    s = s[~s.index.duplicated()]
    s = s[(s >= 0) & (s < 1500)]                                    # drop error codes and impossible values
    S.log("OpenAQ archive: US Embassy New Delhi PM2.5 (hourly)", s.index.max())
    return s
