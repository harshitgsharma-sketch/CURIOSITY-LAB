"""Multiverse (specification-curve) analysis and the 'time machine'.

A claim's published test is one path through many reasonable choices (thresholds, eras, filters, strata).
run() re-does the test along every combination; summary() says how often the published verdict survives and
whether the published choice sat on the favourable side. timeline() re-runs the published test on windows that end
in each year (no look-ahead) or on rolling eras.

Simonsohn, Simmons & Nelson (2020), 'Specification curve analysis', Nature Human Behaviour;
Steegen et al. (2016), 'Increasing transparency through a multiverse analysis'.
"""
import itertools

import numpy as np
import pandas as pd

ROBUST, FRAGILE = 0.80, 0.50       # pre-registered labels (research/PREREGISTRATION.md, idea 4)


def run(grid, fn):
    """grid: {choice name: [(label, value), ...]} with the PUBLISHED option first in each list.
    fn(values: dict) -> {"effect": float, "p": float} or None (spec not computable). Returns a DataFrame,
    one row per specification; 'headline' marks the all-first-options spec."""
    names = list(grid)
    rows = []
    for combo in itertools.product(*[range(len(grid[n])) for n in names]):
        values = {n: grid[n][i][1] for n, i in zip(names, combo)}
        try:
            r = fn(values)
        except Exception:
            r = None
        if r is None or not np.isfinite(r.get("effect", np.nan)):
            continue
        row = {n: grid[n][i][0] for n, i in zip(names, combo)}
        row.update(effect=float(r["effect"]), p=float(r["p"]) if r.get("p") is not None else np.nan,
                   headline=all(i == 0 for i in combo))
        rows.append(row)
    return pd.DataFrame(rows)


def agrees(effect, p, verdict, direction):
    """Does one specification agree with the published verdict? For a claim that holds (fully or partly) it must point
    the claimed way and pass p < 0.05; for one that doesn't hold, it must fail to pass or point the other way."""
    same_way = np.sign(effect) == direction
    if verdict in ("supported", "mixed"):
        return bool(same_way and p < 0.05)
    return bool((not same_way) or p >= 0.05)


def summary(df, verdict, direction):
    if df is None or not len(df):
        return None
    ag = np.array([agrees(e, p, verdict, direction) for e, p in zip(df["effect"], df["p"])])
    share = float(ag.mean())
    label = "Robust" if share >= ROBUST else ("Fragile" if share < FRAGILE else "Somewhat robust")
    signed = df["effect"].values * direction
    pct = None
    if df["headline"].any():
        h = float(signed[df["headline"].values][0])
        pct = float((np.sum(signed < h) + 0.5 * np.sum(signed == h)) / len(signed))
    return {"n_specs": int(len(df)), "agree": share, "label": label, "median": float(np.median(df["effect"])),
            "lo": float(df["effect"].min()), "hi": float(df["effect"].max()), "share_sig": float((df["p"] < 0.05).mean()),
            "headline_pct": pct, "favourable": bool(pct is not None and pct >= 0.9)}


def curve_panel(P, title, df, choices, direction, unit_fmt, help_extra=""):
    """Specification curve: effects sorted from smallest to largest (signed so that 'up' = the claimed direction),
    filled when p < 0.05; below, which option each specification used."""
    d = df.assign(signed=df["effect"] * direction).sort_values("signed").reset_index(drop=True)
    x = list(range(1, len(d) + 1))
    sig = d["p"] < 0.05
    traces = [
        P.points([i for i, s in zip(x, sig) if s], P.ys(d.loc[sig, "signed"].values), "p < 0.05", "--accent", size=7,
                 hover="%{y:" + unit_fmt + "}<extra>p < 0.05</extra>"),
        P.points([i for i, s in zip(x, sig) if not s], P.ys(d.loc[~sig, "signed"].values), "not significant", "--muted", size=7,
                 hover="%{y:" + unit_fmt + "}<extra>not significant</extra>"),
    ]
    if d["headline"].any():
        i = int(np.flatnonzero(d["headline"].values)[0])
        traces.append(P.points([x[i]], [float(d["signed"].iloc[i])], "published choice", "--accent-2", size=13, symbol="diamond-open",
                               hover="published: %{y:" + unit_fmt + "}<extra></extra>"))
    rows_y = []
    for c in choices:
        for lab in d[c].unique():
            rows_y.append(f"{c}: {lab}")
    ind_x, ind_y = [], []
    for c in choices:
        for i, lab in enumerate(d[c]):
            ind_x.append(x[i])
            ind_y.append(f"{c}: {lab}")
    traces.append({"type": "scatter", "mode": "markers", "x": ind_x, "y": ind_y, "yaxis": "y3", "showlegend": False, "hoverinfo": "skip",
                   "marker": {"symbol": "line-ns-open", "size": 9, "color": "--ink@0.6", "line": {"width": 1.4, "color": "--ink@0.6"}}})
    h = 300 + 18 * len(rows_y)
    top = 1 - 0.0
    split = max(0.3, min(0.6, 18 * len(rows_y) / h))
    lay = {"yaxis": {"domain": [split + 0.06, top], "title": {"text": "effect (up = claimed direction)"}, "zeroline": True, "zerolinecolor": "--muted"},
           "yaxis3": {"domain": [0, split], "type": "category", "categoryorder": "array", "categoryarray": list(reversed(rows_y)), "gridcolor": "--line",
                      "tickfont": {"size": 10}, "automargin": True, "anchor": "x"},
           "xaxis": {"title": {"text": "specifications, sorted by effect"}, "showgrid": False}}
    return P.chart(title, "Every reasonable version of the test, sorted by effect. Filled dots pass p < 0.05; the open diamond is the version published on the "
                   "dashboard. The rows below show which choice each version made. " + help_extra, traces, lay, wide=True, height=int(h))


def timeline(fn, base_values, years, mode="expanding", start=None, window=8, min_years=4):
    """Re-run the published test on (a) windows from `start` to each year ('expanding'), or (b) `window`-year eras ending in
    each year ('rolling'). fn must accept base_values plus 'start'/'end'. Returns [[end_year, effect, p], ...]."""
    out = []
    for y in years:
        a = start if mode == "expanding" else y - window + 1
        if y - a + 1 < min_years:
            continue
        try:
            r = fn(dict(base_values, start=a, end=y))
        except Exception:
            r = None
        if r and np.isfinite(r.get("effect", np.nan)):
            out.append([int(y), round(float(r["effect"]), 5), round(float(r["p"]), 5)])
    return out
