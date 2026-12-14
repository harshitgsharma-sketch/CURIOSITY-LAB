"""Cached downloads shared by every dashboard. Everything lands in data/ (not committed).

- get(url, name)       raw bytes, cached for max_age; falls back to a stale copy if the source fails
- cached(name, deps, fn)  memoise an expensive derived table (e.g. parsed zips) as a pickle,
                          rebuilt whenever any dependency file is newer than the pickle
- log(label, end)      record the last date a dataset covers; run.py snapshots LOG per project
                       for the freshness badges and the data-dates table
"""
import pickle
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
UA = {"User-Agent": "Mozilla/5.0 (curiosity-lab research script)"}
DAY = 86400
REFRESH = False  # set by run.py --refresh
LOG = {}  # dataset label -> last date covered (YYYY-MM-DD)


def log(label, end):
    """end: a date, or a year number (annual data, logged as 31 Dec of that year)."""
    if isinstance(end, (int, np.integer, float, np.floating)):
        end = pd.Timestamp(int(end), 12, 31)
    LOG[label] = pd.Timestamp(end).strftime("%Y-%m-%d")


def path(name: str) -> Path:
    DATA_DIR.mkdir(exist_ok=True)
    return DATA_DIR / name


def get(url: str, name: str, max_age: float = 7 * DAY, timeout: int = 120, retries: int = 3, pause: float = 0.0) -> bytes:
    """Download url into data/name unless a fresh copy exists. Retries with backoff (rate limits,
    flaky servers); a stale copy beats nothing. 404s are not retried."""
    p = path(name)
    if p.exists() and not REFRESH and time.time() - p.stat().st_mtime < max_age:
        return p.read_bytes()
    err = None
    for attempt in range(retries):
        try:
            if pause:
                time.sleep(pause)
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                body = r.read()
            if not body:
                raise ValueError("empty response")
            tmp = p.with_suffix(p.suffix + ".part")
            tmp.write_bytes(body)
            tmp.replace(p)
            return body
        except urllib.error.HTTPError as e:
            err = e
            if e.code == 404:
                break
            # 429 = rate limit (Open-Meteo counts per minute): wait the minute out instead of hammering.
            time.sleep(65 if e.code == 429 else 2 * (attempt + 1))
        except Exception as e:
            err = e
            time.sleep(2 * (attempt + 1))
    if p.exists():
        return p.read_bytes()
    raise err


def cached(name: str, deps, fn, version: int = 1):
    """Return fn(), memoised in data/name.pkl. Rebuilt when a dependency file changes or version bumps."""
    p = path(name + ".pkl")
    deps = [Path(d) for d in deps]
    if p.exists() and all(d.exists() and d.stat().st_mtime <= p.stat().st_mtime for d in deps):
        try:
            with p.open("rb") as f:
                v, obj = pickle.load(f)
            if v == version:
                return obj
        except Exception:
            pass
    obj = fn()
    with p.open("wb") as f:
        pickle.dump((version, obj), f)
    return obj
