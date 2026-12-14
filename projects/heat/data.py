"""Udaipur's climate since 1950.

- ERA5 reanalysis (ECMWF) via Open-Meteo's archive, pinned to the ERA5 model so the series never switches source
  part-way (Open-Meteo's default blends models, which would fake a trend at the join).
- NOAA GHCN-Daily station records, used to check ERA5 against real thermometers and rain gauges:
  IN019261900 Udaipur Dabok airport (Tmax 2004 on, Tmin 2016 on) and IN019260100 Udaipur city (daily rain 1901–1970).
"""
import io
import json

import pandas as pd

from shared import sources as S

LAT, LON = 24.58, 73.71
FIRST = 1950
GROUPS = {"temp": "temperature_2m_max,temperature_2m_min",
          "wet": "precipitation_sum,relative_humidity_2m_mean",
          "wb": "wet_bulb_temperature_2m_max"}
STATIONS = {"dabok": "IN019261900", "city": "IN019260100"}


def _last_day():
    # ERA5 runs about five days behind real time.
    return (pd.Timestamp.utcnow().tz_localize(None).normalize() - pd.Timedelta(days=7)).strftime("%Y-%m-%d")


def era5():
    """Daily ERA5 at Udaipur from 1950: tmax, tmin, rain, rh, wb (°C, mm, %)."""
    end = _last_day()
    cols = {}
    for key, var in GROUPS.items():
        url = (f"https://archive-api.open-meteo.com/v1/archive?latitude={LAT}&longitude={LON}&start_date={FIRST}-01-01&end_date={end}"
               f"&daily={var}&models=era5&timezone=Asia%2FKolkata")
        d = json.loads(S.get(url, f"openmeteo_era5_udaipur_{key}.json", max_age=14 * S.DAY, timeout=300, pause=1.0))["daily"]
        idx = pd.to_datetime(d["time"])
        for v in var.split(","):
            cols[v] = pd.Series(d[v], index=idx, dtype=float)
    df = pd.DataFrame(cols).rename(columns={"temperature_2m_max": "tmax", "temperature_2m_min": "tmin", "precipitation_sum": "rain",
                                            "relative_humidity_2m_mean": "rh", "wet_bulb_temperature_2m_max": "wb"})
    df = df.dropna(how="all")
    S.log("ERA5 daily weather at Udaipur (Open-Meteo)", df["tmax"].dropna().index.max())
    return df


def recent():
    """Last 30 days and the next 7 at Udaipur (Open-Meteo forecast API: weather-model analysis, not ERA5)."""
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}&daily=temperature_2m_max,temperature_2m_min"
           f"&past_days=30&forecast_days=7&timezone=Asia%2FKolkata")
    d = json.loads(S.get(url, "openmeteo_udaipur_recent.json", max_age=0.5 * S.DAY, timeout=60))["daily"]
    return pd.DataFrame({"tmax": d["temperature_2m_max"], "tmin": d["temperature_2m_min"]}, index=pd.to_datetime(d["time"]), dtype=float)


def station(name):
    sid = STATIONS[name]
    raw = S.get(f"https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/{sid}.csv",
                f"ghcnd_{sid}.csv", max_age=30 * S.DAY, timeout=180)
    keep = ("TMAX", "TMIN", "PRCP")
    df = pd.read_csv(io.BytesIO(raw), low_memory=False, dtype=str,
                     usecols=lambda c: c == "DATE" or c in keep or c in [k + "_ATTRIBUTES" for k in keep])
    df.index = pd.to_datetime(df.pop("DATE"))
    out = pd.DataFrame(index=df.index)
    for k in keep:
        if k not in df:
            continue
        v = pd.to_numeric(df[k], errors="coerce") / 10.0            # stored in tenths of °C / tenths of mm
        attr = df.get(k + "_ATTRIBUTES", pd.Series("", index=df.index)).fillna("")
        failed_qc = attr.str.split(",").str[1].fillna("").str.strip().ne("")   # 2nd attribute = quality flag
        out[k] = v.where(~failed_qc)
    df = out
    label = {"dabok": "NOAA GHCN-Daily: Udaipur Dabok station", "city": "NOAA GHCN-Daily: Udaipur city rain gauge"}[name]
    S.log(label, df.dropna(how="all").index.max())
    return df
