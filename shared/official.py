"""Official feeds that need a free personal key. Each key is read from an environment variable (in GitHub Actions,
from a repository secret of the same name). With no key, every function here returns None and the dashboards keep
their stand-in data; nothing fails and nothing is guessed.

    DATA_GOV_IN_KEY   data.gov.in (Open Government Data platform): IMD sub-division rainfall, Agmarknet mandi prices
    FIRMS_MAP_KEY     NASA FIRMS: active-fire detections (VIIRS)
    OPENAQ_API_KEY    OpenAQ v3: CPCB and other monitors

Keys never go into cache file names, logs or the site. Errors are reported by type only, so a URL carrying a key
is never printed. Sign-up steps are in README ("Free keys").

Parsers (parse_*) are pure functions, tested against sample responses in tests/test_official.py, because the
live calls can only run where a key is present.
"""
import io
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

from . import sources as S

KEYS = ("DATA_GOV_IN_KEY", "FIRMS_MAP_KEY", "OPENAQ_API_KEY")
STATUS = {}   # key name -> "missing" | "used" | "failed (ErrorType)"; shown in each dashboard's method note


def key(name):
    v = (os.environ.get(name) or "").strip()
    if not v:
        STATUS.setdefault(name, "missing")
        return None
    return v


def _fail(name, e):
    STATUS[name] = f"failed ({type(e).__name__})"
    print(f"[official] {name}: request failed ({type(e).__name__}); keeping the stand-in data")
    return None


def _fetch(url, cache, max_age, headers=None, timeout=120, retries=3):
    """Like sources.get, but with extra headers and a cache name chosen by the caller (never derived from the URL)."""
    p = S.path(cache)
    if p.exists() and not S.REFRESH and time.time() - p.stat().st_mtime < max_age:
        return p.read_bytes()
    err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={**S.UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
            tmp = p.with_suffix(p.suffix + ".part")
            tmp.write_bytes(body)
            tmp.replace(p)
            return body
        except urllib.error.HTTPError as e:
            err = e
            if e.code in (400, 401, 403, 404):
                break
            time.sleep(65 if e.code == 429 else 2 * (attempt + 1))
        except Exception as e:
            err = e
            time.sleep(2 * (attempt + 1))
    if p.exists():
        return p.read_bytes()
    raise RuntimeError(type(err).__name__)


def status_note():
    """One line for a method note: which official feeds were used in this build."""
    names = {"DATA_GOV_IN_KEY": "data.gov.in", "FIRMS_MAP_KEY": "NASA FIRMS", "OPENAQ_API_KEY": "OpenAQ v3"}
    parts = [f"{names[k]}: {STATUS.get(k, 'not needed here')}" for k in KEYS if k in STATUS]
    return "Official feeds this build — " + "; ".join(parts) + "." if parts else ""


# ------------------------------------------------------------------ data.gov.in

OGD = "https://api.data.gov.in"
# Resource ids on data.gov.in (shown on each resource page under "API"). Override with an environment variable if the
# portal re-issues them; the IMD one has no stable published id, so it is looked up by title when not set.
AGMARKNET_RESOURCE = os.environ.get("AGMARKNET_RESOURCE", "9ef84268-d588-465a-a308-a864a43d0070")
IMD_SUBDIV_TITLE = "Sub Divisional Monthly Rainfall from 1901 to 2017"


def parse_ogd_records(body):
    """data.gov.in JSON -> DataFrame of its 'records' (column names lower-cased). Raises on an error payload."""
    d = json.loads(body)
    if "records" not in d:
        raise ValueError("no records")
    df = pd.DataFrame(d["records"])
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df


def _ogd(resource, k, filters=None, limit=1000, cache=None, max_age=S.DAY):
    q = {"api-key": k, "format": "json", "limit": limit, "offset": 0}
    for f, v in (filters or {}).items():
        q[f"filters[{f}]"] = v
    frames = []
    while True:
        body = _fetch(f"{OGD}/resource/{resource}?{urllib.parse.urlencode(q)}", f"{cache}_{q['offset']}.json", max_age)
        df = parse_ogd_records(body)
        frames.append(df)
        if len(df) < limit or q["offset"] > 50 * limit:
            break
        q["offset"] += limit
    return pd.concat(frames, ignore_index=True)


def imd_resource(k):
    rid = os.environ.get("IMD_SUBDIV_RESOURCE")
    if rid:
        return rid
    body = _fetch(f"{OGD}/lists?{urllib.parse.urlencode({'api-key': k, 'format': 'json', 'filters[title]': IMD_SUBDIV_TITLE, 'limit': 5})}",
                  "ogd_imd_lookup.json", 30 * S.DAY)
    for r in json.loads(body).get("records", []):
        if str(r.get("title", "")).strip().lower() == IMD_SUBDIV_TITLE.lower():
            return r.get("index_name") or r.get("id")
    raise LookupError("IMD resource not found")


def parse_imd_subdivision(df):
    """IMD sub-division monthly rainfall table -> DataFrame (year x subdivision) of June–September totals in mm.
    Accepts either a 'jjas'/'jun-sep' column or the four monthly columns."""
    cols = {c.replace("_", "-"): c for c in df.columns}
    sub = cols.get("subdivision") or cols.get("sub-division") or next(c for c in df.columns if "subdiv" in c)
    yr = cols.get("year") or next(c for c in df.columns if c.startswith("yr") or c == "year")
    jjas = next((cols[c] for c in ("jjas", "jun-sep") if c in cols), None)
    out = df[[sub, yr]].copy()
    out.columns = ["subdivision", "year"]
    if jjas:
        out["mm"] = pd.to_numeric(df[jjas], errors="coerce")
    else:
        out["mm"] = sum(pd.to_numeric(df[cols[m]], errors="coerce") for m in ("jun", "jul", "aug", "sep"))
    out["year"] = pd.to_numeric(out["year"], errors="coerce")
    out["subdivision"] = out["subdivision"].astype(str).str.strip().str.title()
    return out.dropna().pivot_table(index="year", columns="subdivision", values="mm").sort_index()


def imd_monsoon():
    """June–September rain by IMD sub-division (1901 on), or None without a key."""
    k = key("DATA_GOV_IN_KEY")
    if not k:
        return None
    try:
        df = parse_imd_subdivision(_ogd(imd_resource(k), k, cache="ogd_imd_subdiv", max_age=90 * S.DAY))
        STATUS["DATA_GOV_IN_KEY"] = "used"
        S.log("IMD sub-division monsoon rainfall (data.gov.in)", int(df.index.max()))
        return df
    except Exception as e:
        return _fail("DATA_GOV_IN_KEY", e)


def parse_mandi(df):
    """Agmarknet daily prices -> tidy DataFrame: date, state, district, market, commodity, modal (Rs/quintal)."""
    ren = {"arrival_date": "date", "modal_price": "modal", "min_price": "min", "max_price": "max"}
    df = df.rename(columns=ren)
    keep = ["date", "state", "district", "market", "commodity", "variety", "min", "max", "modal"]
    df = df[[c for c in keep if c in df.columns]].copy()
    df["date"] = pd.to_datetime(df["date"], dayfirst=True, errors="coerce")
    for c in ("min", "max", "modal"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.dropna(subset=["date", "modal"])


MANDI_LOG = S.DATA_DIR.parent / "history" / "agmarknet_rajasthan.csv"   # committed: the API gives today's prices only


def mandi_rajasthan():
    """Today's Agmarknet prices in Rajasthan's mandis, appended to a committed log so a series builds week by week.
    Returns the whole log (DataFrame) or None without a key."""
    k = key("DATA_GOV_IN_KEY")
    if not k:
        return None
    try:
        today = parse_mandi(_ogd(AGMARKNET_RESOURCE, k, {"state": "Rajasthan"}, cache="ogd_mandi_rajasthan", max_age=0.5 * S.DAY))
        STATUS["DATA_GOV_IN_KEY"] = "used"
    except Exception as e:
        _fail("DATA_GOV_IN_KEY", e)
        return None
    old = pd.read_csv(MANDI_LOG, parse_dates=["date"]) if MANDI_LOG.exists() else today.iloc[:0]
    log = (pd.concat([old, today], ignore_index=True)
           .drop_duplicates(["date", "district", "market", "commodity", "variety"], keep="last")
           .sort_values(["date", "district", "market", "commodity"]))
    MANDI_LOG.parent.mkdir(exist_ok=True)
    log.to_csv(MANDI_LOG, index=False, date_format="%Y-%m-%d")
    S.log("Agmarknet mandi prices, Rajasthan (data.gov.in)", log["date"].max())
    return log


# ------------------------------------------------------------------ NASA FIRMS

FIRMS = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
FIRMS_DAYS = 5       # days per request (the API's maximum day range)


def parse_firms(body):
    """FIRMS area CSV -> detections per acquisition date (Series, may be empty). Low-confidence VIIRS points are dropped."""
    text = body.decode() if isinstance(body, bytes) else body
    if not text.strip() or text.lstrip().lower().startswith(("invalid", "error", "<")):
        if text.strip().lower().startswith(("invalid", "error", "<")):
            raise ValueError("FIRMS error response")
        return pd.Series(dtype=float)
    df = pd.read_csv(io.StringIO(text))
    if df.empty:
        return pd.Series(dtype=float)
    if "confidence" in df:
        df = df[df["confidence"].astype(str).str.lower().str[0] != "l"]
    return df.groupby(pd.to_datetime(df["acq_date"])).size().astype(float)


def firms_daily(name, bbox, start, end, source="VIIRS_SNPP_SP"):
    """Daily VIIRS fire detections inside bbox=(west, south, east, north) from start to end (inclusive), or None
    without a key. Requests go 5 days at a time and each chunk is cached; past chunks never change."""
    k = key("FIRMS_MAP_KEY")
    if not k:
        return None
    area = ",".join(str(x) for x in bbox)
    days = pd.date_range(start, end, freq="D")
    out = []
    try:
        for i in range(0, len(days), FIRMS_DAYS):
            d0 = days[i]
            n = min(FIRMS_DAYS, len(days) - i)
            recent = (pd.Timestamp.utcnow().tz_localize(None) - d0).days < 120
            src = "VIIRS_SNPP_NRT" if recent else source           # standard product lags ~3 months behind near-real-time
            body = _fetch(f"{FIRMS}/{k}/{src}/{area}/{n}/{d0:%Y-%m-%d}", f"firms_{name}_{src}_{d0:%Y%m%d}_{n}.csv",
                          max_age=(2 * S.DAY if recent else 3650 * S.DAY), timeout=180)
            out.append(parse_firms(body))
        STATUS["FIRMS_MAP_KEY"] = "used"
    except Exception as e:
        return _fail("FIRMS_MAP_KEY", e)
    s = pd.concat(out) if out else pd.Series(dtype=float)
    s = s.groupby(level=0).sum().reindex(days, fill_value=0.0)
    S.log(f"NASA FIRMS VIIRS fire detections ({name})", days.max())
    return s


# ------------------------------------------------------------------ OpenAQ v3

OPENAQ = "https://api.openaq.org/v3"


def parse_openaq_locations(body):
    """/v3/locations -> list of {location, name, provider, sensor (pm25 sensor id), lat, lon, last}."""
    out = []
    for loc in json.loads(body).get("results", []):
        for s in loc.get("sensors", []):
            if (s.get("parameter") or {}).get("name") == "pm25":
                out.append({"location": loc["id"], "name": loc.get("name") or "", "provider": (loc.get("provider") or {}).get("name", ""),
                            "sensor": s["id"], "lat": (loc.get("coordinates") or {}).get("latitude"),
                            "lon": (loc.get("coordinates") or {}).get("longitude"),
                            "last": ((loc.get("datetimeLast") or {}).get("local") or "")[:10]})
    return out


def parse_openaq_days(body):
    """/v3/sensors/{id}/days -> Series of daily means indexed by local date (days with < 75% coverage dropped)."""
    vals = {}
    for r in json.loads(body).get("results", []):
        cov = (r.get("coverage") or {}).get("percentComplete")
        if cov is not None and cov < 75:
            continue
        d = ((r.get("period") or {}).get("datetimeFrom") or {}).get("local", "")[:10]
        if d and r.get("value") is not None and 0 <= r["value"] < 1500:
            vals[pd.Timestamp(d)] = float(r["value"])
    return pd.Series(vals, dtype=float).sort_index()


def openaq_monitors(name, lat, lon, radius_m=25000):
    """PM2.5 monitors within radius of a point, or None without a key (an empty list means none exist)."""
    k = key("OPENAQ_API_KEY")
    if not k:
        return None
    try:
        body = _fetch(f"{OPENAQ}/locations?coordinates={lat},{lon}&radius={radius_m}&limit=100", f"openaq_v3_locations_{name}.json",
                      7 * S.DAY, headers={"X-API-Key": k})
        STATUS["OPENAQ_API_KEY"] = "used"
        return parse_openaq_locations(body)
    except Exception as e:
        return _fail("OPENAQ_API_KEY", e)


def openaq_daily(sensor, start, end):
    """Daily PM2.5 means for one sensor, or None without a key."""
    k = key("OPENAQ_API_KEY")
    if not k:
        return None
    parts = []
    try:
        for y0 in range(pd.Timestamp(start).year, pd.Timestamp(end).year + 1):
            a = max(pd.Timestamp(start), pd.Timestamp(y0, 1, 1))
            b = min(pd.Timestamp(end), pd.Timestamp(y0, 12, 31))
            current = b.year == pd.Timestamp.utcnow().year
            body = _fetch(f"{OPENAQ}/sensors/{sensor}/days?date_from={a:%Y-%m-%d}&date_to={b:%Y-%m-%d}&limit=400",
                          f"openaq_v3_days_{sensor}_{y0}.json", (1 * S.DAY if current else 3650 * S.DAY), headers={"X-API-Key": k})
            parts.append(parse_openaq_days(body))
            time.sleep(1.1)                                   # free tier: 60 requests a minute
    except Exception as e:
        return _fail("OPENAQ_API_KEY", e)
    s = pd.concat(parts) if parts else pd.Series(dtype=float)
    return s[~s.index.duplicated()].sort_index()


def agreement(a, b):
    """How well two daily series agree on their shared days: n, correlation, median ratio b/a."""
    d = pd.concat([a, b], axis=1, keys=["a", "b"]).dropna()
    d = d[(d["a"] > 0) & (d["b"] > 0)]
    if len(d) < 30:
        return {"n": len(d), "r": np.nan, "ratio": np.nan}
    return {"n": len(d), "r": float(np.corrcoef(np.log(d["a"]), np.log(d["b"]))[0, 1]), "ratio": float(np.median(d["b"] / d["a"]))}
