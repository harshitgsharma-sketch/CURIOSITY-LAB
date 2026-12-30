"""Breathe with the official feeds: K1 (stubble fires vs Delhi smog, FIRMS key) and K3 (are the air stand-ins good
enough?, OpenAQ key). Both pre-registered in research/PREREGISTRATION.md. Without the keys nothing here runs."""
import numpy as np
import pandas as pd

from shared import official as O
from shared import page as P
from shared import stats as T

STUBBLE_BOX = (73.8, 28.4, 77.5, 32.6)     # Punjab and Haryana (west, south, east, north)
EMBASSY = (28.5979, 77.1895)


def stubble_test(fires, pm, n=5000, seed=None):
    """K1. fires, pm: daily Series. Mean over seasons of the correlation between log(1 + fires on days t-1 and t-2)
    and log PM2.5 on day t, each detrended within its season; null = random circular shifts of 10-50 days."""
    rows = []
    for y in sorted(set(pm.index.year)):
        days = pd.date_range(f"{y}-10-01", f"{y}-11-30")
        f = fires.reindex(days)
        if f.isna().all():
            continue
        lag = np.log1p(f.shift(1).fillna(0) + f.shift(2).fillna(0))
        p = np.log(pm.reindex(days).where(lambda x: x > 0))
        d = pd.concat([lag, p], axis=1, keys=["f", "p"]).iloc[2:].dropna()
        if len(d) < 40:
            continue
        t = np.arange(len(d))
        resid = lambda x: x - np.polyval(np.polyfit(t, x, 1), t)
        rows.append((y, resid(d["f"].values), resid(d["p"].values)))
    if len(rows) < 6:
        return {"n": len(rows), "r": np.nan, "p": np.nan, "years": [r[0] for r in rows]}
    obs = float(np.mean([np.corrcoef(f, p)[0, 1] for _, f, p in rows]))
    rng = np.random.default_rng(seed if seed is not None else T.seed_for("breathe", "stubble"))
    null = [np.mean([np.corrcoef(np.roll(f, rng.integers(10, 51)), p)[0, 1] for _, f, p in rows]) for _ in range(n)]
    return {"n": len(rows), "r": obs, "p": T.emp_p(null, obs, "greater"), "null": null, "years": [r[0] for r in rows]}


def run(daily, cams_udaipur):
    """-> (claims, panels, method lines). daily: Delhi Embassy daily PM2.5; cams_udaipur: modelled Udaipur daily PM2.5."""
    claims, panels, notes = [], [], []
    first = max(2016, int(daily.index.min().year))
    last_season = daily.index.max().year if daily.index.max() >= pd.Timestamp(daily.index.max().year, 11, 30) else daily.index.max().year - 1
    fires = O.firms_daily("punjab_haryana_octnov", STUBBLE_BOX, f"{first}-10-01", f"{last_season}-11-30")
    if fires is not None:
        fires = fires[fires.index.month.isin([10, 11])]
        k1 = stubble_test(fires, daily)
        if np.isfinite(k1["r"]):
            v = P.verdict(k1["p"], k1["p"], k1["r"] >= 0.15)       # its own one-test Holm family (pre-registered)
            lead = P.LEAD[v]
            claims.append(P.claim("br-stubble", "Crop fires in Punjab and Haryana drive Delhi's post-monsoon smog",
                                  f"{lead}: in October–November, days after more crop fires are smokier in Delhi — an average within-season correlation of {k1['r']:+.2f} "
                                  f"between fires on the two previous days and the next day's PM2.5, over {k1['n']} seasons.",
                                  f"NASA FIRMS (VIIRS) detections in Punjab and Haryana; both series detrended within each season; fire series shifted 10–50 days in 5,000 "
                                  f"chance worlds, one-sided {P.fmt_p(k1['p'])}. Pre-registered (K1).", v, "Crop fires and Delhi's smog", None,
                                  {"kind": "corr", "value": k1["r"]}, null=P.null_world(k1["null"], k1["r"], "greater", "average correlation if fire timing were unrelated")))
        else:
            claims.append(P.claim("br-stubble", "Crop fires in Punjab and Haryana drive Delhi's post-monsoon smog",
                                  f"Can't be tested yet: only {k1['n']} usable seasons (6 needed).", "Pre-registered (K1).", "descriptive", "Crop fires and Delhi's smog", None))
        season = fires.groupby(fires.index.year).sum()
        panels.append(P.key(P.chart("Crop fires and Delhi's smog",
                                    "Fire detections in Punjab and Haryana each October–November (NASA FIRMS, VIIRS satellite), and Delhi's average PM2.5 over the same weeks.",
                                    [P.bars(list(season.index), P.ys(season.values, 0), "Fires (Oct–Nov)", "--accent"),
                                     P.line(list(season.index), P.ys([daily[(daily.index.year == y) & daily.index.month.isin([10, 11])].mean() for y in season.index], 1),
                                            "Delhi PM2.5 (Oct–Nov)", "--accent-2", axis="y2", mode="lines+markers", marker={"size": 6})],
                                    {"yaxis": {"title": {"text": "fire detections"}}, "yaxis2": {"title": {"text": "PM2.5 µg/m³"}, "overlaying": "y", "side": "right"}})))
    # K3 (a) Udaipur monitor vs the model
    ud = O.openaq_monitors("udaipur", 24.58, 73.71, 25000)
    if ud is not None:
        if ud:
            m = ud[0]
            meas = O.openaq_daily(m["sensor"], "2022-08-01", pd.Timestamp.utcnow().tz_localize(None).normalize())
            a = O.agreement(meas, cams_udaipur) if meas is not None else {"n": 0, "r": np.nan, "ratio": np.nan}
            ok = a["n"] >= 90 and a["r"] >= 0.6
            notes.append(f"<li><b>Udaipur monitor check (pre-registered K3a):</b> {m['name'] or 'monitor'} ({m['provider']}) vs the CAMS model, {a['n']} shared days: "
                         f"correlation {a['r']:.2f}, model/monitor ratio ×{1 / a['ratio'] if a['ratio'] else np.nan:.2f}. "
                         + ("The model is adequate by the pre-registered bar." if ok else "<b>Below the pre-registered bar</b>: treat the Udaipur model figures with caution.") + "</li>")
            if meas is not None and len(meas):
                panels.append(P.local(P.chart("Udaipur's monitor vs the model",
                                              f"Daily PM2.5 at {m['name'] or 'the Udaipur monitor'} (measured, via OpenAQ) and the CAMS model the page otherwise relies on.",
                                              [P.series_line(meas.tail(365), "Monitor", "--accent"), P.series_line(cams_udaipur.reindex(meas.tail(365).index), "Model", "--accent-2")],
                                              {"yaxis": {"title": {"text": "PM2.5 µg/m³"}}}, wide=True)))
        else:
            notes.append("<li><b>Udaipur monitor check (K3a):</b> OpenAQ lists no PM2.5 monitor within 25 km of Udaipur, so the model stays the only source.</li>")
    # K3 (b) Delhi CPCB monitors vs the Embassy monitor
    dl = O.openaq_monitors("delhi_embassy", *EMBASSY, 15000)
    if dl:
        rs = []
        for m in dl[:8]:
            meas = O.openaq_daily(m["sensor"], "2019-01-01", daily.index.max())
            if meas is not None:
                a = O.agreement(daily, meas)
                if np.isfinite(a["r"]):
                    rs.append(a["r"])
        if rs:
            med = float(np.median(rs))
            notes.append(f"<li><b>Delhi monitors check (K3b):</b> {len(rs)} nearby monitors vs the US Embassy monitor: median correlation {med:.2f} — "
                         + ("representative by the pre-registered bar (≥ 0.8)." if med >= 0.8 else "<b>below the pre-registered bar (0.8)</b>, so Delhi results speak for the Embassy's neighbourhood only.") + "</li>")
    note = O.status_note()
    if note:
        notes.append(f"<li>{note}</li>")
    return claims, panels, notes
