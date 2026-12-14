"""The tools added for the cross-dashboard pages behave: streaks found when planted and not otherwise, robustness
labels follow the pre-registered thresholds, forecasts are scored correctly, and nothing looks ahead."""
import numpy as np
import pandas as pd

from shared import forecast as F
from shared import multiverse as MV
from shared.stats import levene_perm, null_quantiles, spearman_perm, streak_excess, trend_slope


def test_null_quantiles_reproduce_distribution():
    rng = np.random.default_rng(1)
    x = rng.normal(size=20000)
    q = null_quantiles(x, k=200)
    assert len(q) == 200 and q == sorted(q)
    assert abs(np.median(q)) < 0.05 and abs(np.std(q) - 1) < 0.08
    assert null_quantiles([np.nan]) == []


def test_spearman_perm_finds_real_and_rejects_noise():
    rng = np.random.default_rng(2)
    x = rng.normal(size=60)
    r = spearman_perm(x, x + rng.normal(scale=0.5, size=60), n=2000, seed=1)
    assert r["r"] > 0.7 and r["p"] < 0.01 and r["lo"] < r["r"] < r["hi"]
    r0 = spearman_perm(x, rng.normal(size=60), n=2000, seed=1)
    assert r0["p"] > 0.01


def test_streak_excess_detects_planted_streaks_only():
    rng = np.random.default_rng(3)
    units = np.repeat(np.arange(40), 100)
    blocks = units * 10 + np.tile(np.repeat(np.arange(10), 10), 40)
    iid = rng.normal(size=4000)
    hi = iid > np.quantile(iid, 0.8)
    r = streak_excess(iid, units, hi, blocks, n=300, seed=1)
    assert r["p"] > 0.01
    # AR(1) within units: a high value really does predict a high next value.
    ar = np.empty(4000)
    for u in range(40):
        e = rng.normal(size=100)
        for t in range(100):
            ar[u * 100 + t] = e[t] + (0.5 * ar[u * 100 + t - 1] if t else 0)
    hi2 = ar > np.quantile(ar, 0.8)
    r2 = streak_excess(ar, units, hi2, blocks, n=300, seed=1)
    assert r2["excess"] > 0 and r2["p"] < 0.01


def test_levene_perm_and_trend_slope():
    rng = np.random.default_rng(4)
    a, b = rng.normal(size=200), rng.normal(scale=2.0, size=200)
    ratio, p, _ = levene_perm(a, b, n=2000, seed=1)
    assert ratio > 1.5 and p < 0.01
    assert abs(trend_slope([2000, 2010, 2020], [1.0, 2.0, 3.0]) - 1.0) < 1e-9


def test_multiverse_agreement_and_labels():
    assert MV.agrees(0.3, 0.01, "supported", +1)
    assert not MV.agrees(-0.3, 0.01, "supported", +1)
    assert MV.agrees(0.3, 0.2, "not supported", +1)
    assert MV.agrees(-0.3, 0.01, "not supported", +1)
    grid = {"a": [("pub", 1), ("alt", 2)], "b": [("x", 0.0), ("y", 1.0), ("z", 2.0)]}
    df = MV.run(grid, lambda v: {"effect": v["a"] - v["b"], "p": 0.01})
    assert len(df) == 6 and df["headline"].sum() == 1
    s = MV.summary(df, "supported", +1)
    assert s["n_specs"] == 6 and abs(s["agree"] - 3 / 6) < 1e-9 and s["label"] == "Somewhat robust"
    s2 = MV.summary(df.assign(effect=1.0), "supported", +1)
    assert s2["label"] == "Robust"


def test_timeline_uses_no_future_data():
    seen = []

    def fn(v):
        seen.append((v["start"], v["end"]))
        return {"effect": float(v["end"]), "p": 0.5}

    rows = MV.timeline(fn, {}, [2000, 2005, 2010], "expanding", start=1990)
    assert [r[0] for r in rows] == [2000, 2005, 2010]
    assert all(s == 1990 and e <= y for (s, e), y in zip(seen, [2000, 2005, 2010]))


def test_interval_score_and_hindcast():
    assert F.interval_score(0, 10, 5) == 10
    assert F.interval_score(0, 10, 12) == 10 + 2 / 0.2 * 2
    obs = pd.Series(np.random.default_rng(5).normal(size=60), index=range(1960, 2020))

    def method(past):
        assert past.index[-1] < 2020          # never sees the period it forecasts
        m, s = past.mean(), past.std(ddof=1)
        return m, m - 1.2816 * s, m + 1.2816 * s

    rows, h = F.hindcast(obs, method, min_hist=10)
    assert all(r["period"] > 1969 for r in rows)
    assert 0.65 < h["coverage"] < 0.95


def test_ledger_is_append_only():
    led = []
    e = {"target": "t", "period": 2027, "lo": 1, "hi": 2, "outcome": None}
    assert F.add(led, dict(e)) and not F.add(led, dict(e, lo=0))
    assert led[0]["lo"] == 1
    assert F.resolve(led, "t", 2027, 1.5, "2028-01-01") and led[0]["covered"]
    assert not F.resolve(led, "t", 2027, 9, "2028-01-02")      # an outcome is recorded once
