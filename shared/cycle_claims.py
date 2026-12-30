"""Round-2 cycle tests C1–C3 (research/PREREGISTRATION.md, Round 2 C), using the red-noise test vendored in shared/cycles.py.
A series 'has a cycle' only if one of the test's top peaks inside the stated period range clears the family-wise bar."""
import numpy as np
import pandas as pd
from scipy import stats as st

from . import cycles as C

N_SUR = 1000


def has_cycle(y, lo, hi, seed):
    res = C.spectral_test(np.asarray(y, float), kind="ar1", n_sur=N_SUR, seed=seed)
    hit = [p for p in res["peaks"] if lo <= p["period"] <= hi and p["beats_family"]]
    best = max((p for p in res["peaks"] if lo <= p["period"] <= hi), key=lambda p: p["ratio"], default=None)
    return {"cycle": bool(hit), "period": best["period"] if best else np.nan, "ratio": best["ratio"] if best else np.nan,
            "family": res["family"], "n": res["n"]}


def count_test(rows, p0=0.05):
    k, n = sum(r["cycle"] for r in rows.values()), len(rows)
    p = float(st.binomtest(k, n, p0, alternative="greater").pvalue) if n else np.nan
    return {"k": int(k), "n": n, "p": p, "rows": rows}


def word_cycles(df, words, start=1900, end=2022, lo=8, hi=40):
    """C1: yearly log share of each word; AR(1) surrogates on the detrended level."""
    rows = {}
    for i, w in enumerate(words):
        if w not in df:
            continue
        s = df[w].loc[start:end]
        s = s[s > 0]
        if len(s) < 0.9 * (end - start + 1):
            continue
        rows[w] = has_cycle(np.log(s.values), lo, hi, seed=100 + i)
    return count_test(rows)


def weekly_series(g, code, start="2012-01-01", end="2019-12-31", max_gap=4):
    """C2: one country's weekly positivity; gaps up to max_gap weeks interpolated, the longest unbroken stretch kept."""
    s = g[g["COUNTRY_CODE"] == code].set_index("week")["pos"].sort_index()
    s = s[(s.index >= start) & (s.index <= end)]
    if s.empty:
        return s
    s = s[~s.index.duplicated()].asfreq("7D")
    s = s.interpolate(limit=max_gap, limit_area="inside")
    ok = s.notna()
    run = (ok != ok.shift()).cumsum()
    best = ok.groupby(run).sum().idxmax()
    return s[(run == best) & ok]


def flu_cycles(g, codes, lo=48, hi=56, min_weeks=156):
    rows = {}
    for i, c in enumerate(codes):
        s = weekly_series(g, c)
        if len(s) >= min_weeks:
            rows[c] = has_cycle(s.values, lo, hi, seed=200 + i)
    return count_test(rows)


def births_control(b):
    """C3: positive control. Daily births (weekly cycle) and monthly totals (yearly cycle) must both show a cycle."""
    daily = has_cycle(b.values, 6.5, 7.5, seed=301)
    m = b.groupby([b.index.year, b.index.month]).sum()
    monthly = has_cycle(m.values, 11, 13, seed=302)
    return {"weekly": daily, "yearly": monthly, "ok": daily["cycle"] and monthly["cycle"]}
