"""Official feeds behind free keys: the parsers read each API's documented response shape, every feed skips
cleanly when its key is missing, and the K1 stubble test finds a planted link and not a fake one."""
import json

import numpy as np
import pandas as pd
import pytest

from shared import official as O


@pytest.fixture(autouse=True)
def no_keys(monkeypatch):
    for k in O.KEYS:
        monkeypatch.delenv(k, raising=False)
    O.STATUS.clear()


def test_every_feed_skips_without_its_key():
    assert O.imd_monsoon() is None
    assert O.mandi_rajasthan() is None
    assert O.firms_daily("x", (0, 0, 1, 1), "2020-01-01", "2020-01-10") is None
    assert O.openaq_monitors("x", 0, 0) is None
    assert O.openaq_daily(1, "2020-01-01", "2020-02-01") is None
    assert set(O.STATUS.values()) == {"missing"}
    assert "missing" in O.status_note()


def test_parse_ogd_records_and_error_payload():
    body = json.dumps({"records": [{"State": "Rajasthan", "Modal_Price": "2400"}]})
    df = O.parse_ogd_records(body)
    assert list(df.columns) == ["state", "modal_price"]
    with pytest.raises(ValueError):
        O.parse_ogd_records(json.dumps({"error": "Invalid key"}))


def test_parse_mandi():
    df = pd.DataFrame({"state": ["Rajasthan"] * 2, "district": ["Udaipur", "Jaipur"], "market": ["Udaipur (F&V)", "Jaipur"],
                       "commodity": ["Onion", "Onion"], "variety": ["Red", "Red"], "arrival_date": ["28/12/2026", "28/12/2026"],
                       "min_price": ["1800", "1700"], "max_price": ["2600", "2500"], "modal_price": ["2200", "x"]})
    out = O.parse_mandi(df)
    assert len(out) == 1 and out.iloc[0]["modal"] == 2200 and out.iloc[0]["date"] == pd.Timestamp("2026-12-28")


def test_parse_imd_subdivision_monthly_and_seasonal():
    monthly = pd.DataFrame({"subdivision": ["EAST RAJASTHAN", "EAST RAJASTHAN"], "year": [2016, 2017],
                            "jun": [50, 60], "jul": [200, 210], "aug": [250, 100], "sep": [80, 90], "jan": [1, 1]})
    m = O.parse_imd_subdivision(monthly)
    assert m.loc[2016, "East Rajasthan"] == 580 and m.loc[2017, "East Rajasthan"] == 460
    seasonal = pd.DataFrame({"subdivision": ["West Rajasthan"], "year": ["2015"], "jjas": ["301.5"]})
    assert O.parse_imd_subdivision(seasonal).loc[2015, "West Rajasthan"] == 301.5


def test_parse_firms_counts_and_errors():
    csv = ("latitude,longitude,bright_ti4,acq_date,acq_time,confidence\n"
           "30.1,75.2,330,2024-10-28,0812,n\n30.2,75.3,331,2024-10-28,0812,h\n30.3,75.4,300,2024-10-28,0812,l\n"
           "30.4,75.5,340,2024-10-29,0812,n\n")
    s = O.parse_firms(csv)
    assert s[pd.Timestamp("2024-10-28")] == 2 and s[pd.Timestamp("2024-10-29")] == 1
    assert O.parse_firms("latitude,longitude,acq_date,confidence\n").empty
    with pytest.raises(ValueError):
        O.parse_firms("Invalid MAP_KEY.")


def test_parse_openaq():
    locs = {"results": [{"id": 1, "name": "Ashok Nagar", "provider": {"name": "CPCB"}, "coordinates": {"latitude": 24.6, "longitude": 73.7},
                         "datetimeLast": {"local": "2026-12-28T10:00:00+05:30"},
                         "sensors": [{"id": 11, "parameter": {"name": "pm10"}}, {"id": 12, "parameter": {"name": "pm25"}}]}]}
    out = O.parse_openaq_locations(json.dumps(locs))
    assert out == [{"location": 1, "name": "Ashok Nagar", "provider": "CPCB", "sensor": 12, "lat": 24.6, "lon": 73.7, "last": "2026-12-28"}]
    days = {"results": [{"value": 55.0, "period": {"datetimeFrom": {"local": "2026-12-01T00:00:00+05:30"}}, "coverage": {"percentComplete": 96}},
                        {"value": 70.0, "period": {"datetimeFrom": {"local": "2026-12-02T00:00:00+05:30"}}, "coverage": {"percentComplete": 40}},
                        {"value": 9999, "period": {"datetimeFrom": {"local": "2026-12-03T00:00:00+05:30"}}}]}
    s = O.parse_openaq_days(json.dumps(days))
    assert list(s.index) == [pd.Timestamp("2026-12-01")] and s.iloc[0] == 55.0


def test_agreement():
    i = pd.date_range("2025-01-01", periods=100)
    a = pd.Series(np.exp(np.random.default_rng(1).normal(4, 0.5, 100)), i)
    g = O.agreement(a, a * 2)
    assert g["n"] == 100 and g["r"] > 0.999 and abs(g["ratio"] - 2) < 1e-9
    assert np.isnan(O.agreement(a.head(10), a.head(10))["r"])


def _seasons(link, seed=0):
    rng = np.random.default_rng(seed)
    fires, pm = [], []
    for y in range(2016, 2025):
        d = pd.date_range(f"{y}-10-01", f"{y}-11-30")
        f = pd.Series(rng.poisson(200, len(d)) * rng.lognormal(0, 1, len(d)), d)
        lag = np.log1p(f.shift(1).fillna(0) + f.shift(2).fillna(0))
        p = np.exp(4.5 + link * (lag - lag.mean()) + rng.normal(0, 0.3, len(d)))
        fires.append(f)
        pm.append(pd.Series(p, d))
    return pd.concat(fires), pd.concat(pm)


def test_stubble_test_finds_planted_link_only():
    from projects.breathe.official import stubble_test
    f, p = _seasons(0.3)
    r = stubble_test(f, p, n=500, seed=1)
    assert r["n"] == 9 and r["r"] > 0.3 and r["p"] < 0.01
    f0, p0 = _seasons(0.0, seed=2)
    r0 = stubble_test(f0, p0, n=500, seed=1)
    assert r0["p"] > 0.01
    assert np.isnan(stubble_test(f.loc["2016"], p.loc["2016"], n=10)["r"])
