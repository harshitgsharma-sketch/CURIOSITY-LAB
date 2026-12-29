"""Dashboard · Restless Earth: do earthquakes follow the Moon, the clock, the calendar — or chance?
USGS ComCat earthquake catalogue (no key) + GDACS disaster alerts."""
import io
import json

import numpy as np
import pandas as pd

from shared import page as P
from shared import sources as S
from shared import stats as T

from . import official

START_YEAR = 1975
SYNODIC = 29.530588853
NEW_MOON = pd.Timestamp("2000-01-06 18:14", tz="UTC")
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ------------------------------------------------------------------ data

def catalogue(minmag=5.0):
    now = pd.Timestamp.utcnow()
    parts = []
    for y in range(START_YEAR, now.year + 1):
        url = (f"https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&starttime={y}-01-01&endtime={y + 1}-01-01"
               f"&minmagnitude={minmag}&orderby=time-asc")
        age = 1 * S.DAY if y == now.year else 365 * S.DAY
        parts.append(pd.read_csv(io.BytesIO(S.get(url, f"usgs_m{minmag}_{y}.csv", max_age=age, timeout=180, pause=0.3))))
    df = pd.concat(parts, ignore_index=True)
    df = df[df["type"] == "earthquake"].copy()
    df["time"] = pd.to_datetime(df["time"], utc=True, format="ISO8601")
    df = df.drop_duplicates("id").sort_values("time").reset_index(drop=True)
    S.log("USGS earthquake catalogue (M5+)", df["time"].max().tz_localize(None))
    return df[["time", "latitude", "longitude", "depth", "mag", "place", "id"]]


def gdacs(days=120):
    end = pd.Timestamp.utcnow()
    url = (f"https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventlist=EQ;TC;FL;VO;DR;WF"
           f"&fromdate={(end - pd.Timedelta(days=days)):%Y-%m-%d}&todate={end:%Y-%m-%d}&alertlevel=Orange;Red")
    try:
        feats = json.loads(S.get(url, "gdacs_recent.json", max_age=1 * S.DAY))["features"]
    except Exception:
        return pd.DataFrame()
    rows = [{"type": f["properties"].get("eventtype"), "alert": f["properties"].get("alertlevel"), "name": f["properties"].get("name"),
             "country": f["properties"].get("country"), "date": pd.Timestamp(f["properties"].get("fromdate"))} for f in feats]
    df = pd.DataFrame(rows).sort_values("date", ascending=False)
    if len(df):
        S.log("GDACS disaster alerts", df["date"].max())
    return df


# ------------------------------------------------------------------ declustering

def decluster(df):
    """Gardner–Knopoff (1974) windows: drop events within the space-time window of a larger shock.
    Returns a boolean mask of mainshocks."""
    m = df["mag"].values
    t = (df["time"] - df["time"].iloc[0]).dt.total_seconds().values / 86400
    lat, lon = np.radians(df["latitude"].values), np.radians(df["longitude"].values)
    L = 10 ** (0.1238 * m + 0.983)
    Tw = np.where(m >= 6.5, 10 ** (0.032 * m + 2.7389), 10 ** (0.5409 * m - 0.547))
    keep = np.ones(len(df), bool)
    for i in np.argsort(-m):
        if not keep[i]:
            continue
        lo, hi = np.searchsorted(t, t[i] - 1e-9), np.searchsorted(t, t[i] + Tw[i], "right")
        idx = np.arange(lo, hi)
        idx = idx[(idx != i) & keep[idx] & (m[idx] <= m[i])]
        if not len(idx):
            continue
        d = 6371 * 2 * np.arcsin(np.sqrt(np.sin((lat[idx] - lat[i]) / 2) ** 2 +
                                         np.cos(lat[i]) * np.cos(lat[idx]) * np.sin((lon[idx] - lon[i]) / 2) ** 2))
        keep[idx[d <= L[i]]] = False
    return keep


# ------------------------------------------------------------------ tests

def trend(counts, n_perm=10000, seed=1):
    """Spearman correlation of yearly counts with year; permutation p (years shuffled)."""
    y, c = counts.index.values.astype(float), counts.values.astype(float)
    r = float(pd.Series(c).corr(pd.Series(y), method="spearman"))
    rng = np.random.default_rng(seed)
    rc = pd.Series(c).rank().values
    ry = pd.Series(y).rank().values
    null = np.array([np.corrcoef(rng.permutation(rc), ry)[0, 1] for _ in range(n_perm)])
    slope = np.polyfit(y, c, 1)[0]
    return {"r": r, "p": T.emp_p(null, r, "two"), "slope": float(slope), "mean": float(c.mean()), "null": null}


def dispersion(counts, n_sim=10000, seed=2):
    """Variance ÷ mean of yearly counts: about 1 if quakes arrive at random (Poisson), above 1 if they cluster."""
    c = counts.values.astype(float)
    obs = c.var(ddof=1) / c.mean()
    rng = np.random.default_rng(seed)
    sims = rng.poisson(c.mean(), size=(n_sim, len(c)))
    null = sims.var(axis=1, ddof=1) / sims.mean(axis=1)
    return {"ratio": float(obs), "p": T.emp_p(null, obs, "greater"), "null_hi": float(np.percentile(null, 95))}


def moon_phase(times):
    days = (times - NEW_MOON).dt.total_seconds().values / 86400
    return (days / SYNODIC) % 1.0  # 0 = new, 0.5 = full


def moon(df):
    ph = moon_phase(df["time"])
    # Tidal stress peaks at both new and full moon: double the angle so both map to 0.
    R, mu, p = T.rayleigh(4 * np.pi * ph)
    near = np.mean(np.minimum(np.abs(ph - 0.5), np.minimum(ph, 1 - ph)) * SYNODIC <= 2)   # within 2 days of new/full
    base = 4 * 2 / SYNODIC                                                                    # share of time within 2 days of either
    return {"R": R, "p": p, "share": float(near), "base": float(base), "phase": ph, "n": len(df)}


def local_hour(df):
    h = (df["time"].dt.hour + df["time"].dt.minute / 60 + df["longitude"] / 15) % 24
    R, mu, p = T.rayleigh(2 * np.pi * h.values / 24)
    night = float(((h >= 20) | (h < 4)).mean())
    return {"R": R, "p": p, "night": night, "hours": h.values, "peak_hour": float(mu / (2 * np.pi) * 24)}


def months(df):
    from scipy.stats import chisquare
    m = df["time"].dt.month.value_counts().reindex(range(1, 13), fill_value=0).sort_index()
    years = df["time"].dt.year
    days = np.array([pd.Timestamp(2001, k, 1).days_in_month for k in range(1, 13)], float)
    exp = days / days.sum() * m.sum()
    stat, p = chisquare(m.values, exp)
    return {"obs": m, "exp": pd.Series(exp, index=m.index), "p": float(p), "max_dev": float(np.max(np.abs(m.values / exp - 1)))}


# ------------------------------------------------------------------ page

def build():
    df = catalogue(5.0)
    last_full = df["time"].dt.year.max() - 1
    full = df[df["time"].dt.year <= last_full]
    m6 = full[full["mag"] >= 6.0].reset_index(drop=True)
    main6 = m6[decluster(m6)].reset_index(drop=True)
    m7_all = full[full["mag"] >= 7.0]
    main7 = main6[main6["mag"] >= 7.0]
    yrs = range(START_YEAR, last_full + 1)
    cnt = lambda d: d["time"].dt.year.value_counts().reindex(yrs, fill_value=0).sort_index()
    c5, c6, c7, c7m = cnt(full[full["mag"] < 6]), cnt(m6), cnt(m7_all), cnt(main7)

    tr6 = trend(cnt(main6))
    tr5 = trend(c5, seed=3)
    tr65 = trend(cnt(main6[main6["mag"] >= 6.5]), seed=5)   # robustness: well above the cut-off, less sensitive to magnitude-scale changes
    disp_all, disp_main = dispersion(c7), dispersion(c7m, seed=4)
    mo = moon(main6)
    mo_all = moon(m6)
    lh = local_hour(main6)
    mn = months(main6)
    alerts = gdacs()

    fam = {"trend": tr6["p"], "cluster": disp_main["p"], "moon": mo["p"], "night": lh["p"], "month": mn["p"]}
    adj = P.holm_family(fam)
    v = {"trend": P.verdict(tr6["p"], adj["trend"], tr6["r"] > 0.3),
         "cluster": P.verdict(disp_main["p"], adj["cluster"], disp_main["ratio"] > 1.3),
         "moon": P.verdict(mo["p"], adj["moon"], mo["share"] / mo["base"] >= 1.05),
         "night": P.verdict(lh["p"], adj["night"], lh["night"] >= 0.36),
         "month": P.verdict(mn["p"], adj["month"], mn["max_dev"] >= 0.1)}
    n6 = len(main6)
    claims = [
        P.claim("ea-trend", "Earthquakes are getting more frequent",
                (f"{P.LEAD[v['trend']]}: independent M6+ earthquakes average {tr6['mean']:.0f} a year, with a {'slight upward drift' if tr6['r'] > 0 else 'slight downward drift'} "
                 f"(rank correlation with year {tr6['r']:+.2f}, {P.survives(tr6['p'], adj['trend'])}). "
                 f"For M6.5+ the drift is {tr65['r']:+.2f} ({P.fmt_p(tr65['p'])}); changes in how magnitudes are measured can move counts near a cut-off."),
                f"M6+ after removing aftershocks, {START_YEAR}–{last_full}; permutation {P.fmt_p(tr6['p'])}.", v["trend"], "Big earthquakes per year", None,
                {"kind": "p", "value": tr6["p"], "adj": adj["trend"]},
                null=P.null_world(tr6["null"], tr6["r"], "two", "rank correlation of yearly counts with the year")),
        P.claim("ea-cluster", "Big earthquakes come in clusters worldwide",
                (f"{P.LEAD[v['cluster']]}: once aftershocks are removed, yearly counts of M7+ quakes vary {disp_main['ratio']:.1f}× as much as pure chance "
                 f"(1.0) would give; with aftershocks left in it's {disp_all['ratio']:.1f}×."),
                f"{len(main7)} independent M7+ quakes; variance-to-mean ratio vs 10,000 random (Poisson) worlds, {P.fmt_p(disp_main['p'])}.",
                v["cluster"], "Do big quakes cluster?", None, {"kind": "p", "value": disp_main["p"], "adj": adj["cluster"]}),
        P.claim("ea-moon", "Earthquakes strike more at full and new moon",
                (f"{P.LEAD[v['moon']]}: {P.pct(mo['share'], 1)} of independent M6+ quakes fall within two days of a new or full moon, "
                 f"against {P.pct(mo['base'], 1)} of the time."),
                f"{n6:,} quakes; Rayleigh test on doubled lunar phase, {P.fmt_p(mo['p'])}.", v["moon"], "The Moon and earthquakes", None,
                {"kind": "p", "value": mo["p"], "adj": adj["moon"]}),
        P.claim("ea-night", "Earthquakes happen more at night",
                (f"{P.LEAD[v['night']]}: {P.pct(lh['night'], 1)} of independent M6+ quakes struck between 8 pm and 4 am local solar time — "
                 f"a third of the day would give 33.3%."),
                f"{n6:,} quakes; Rayleigh test on local hour, {P.fmt_p(lh['p'])}.",
                v["night"], "Time of day", None, {"kind": "p", "value": lh["p"], "adj": adj["night"]}),
        P.claim("ea-month", "Earthquakes have a season ('earthquake weather')",
                (f"{P.LEAD[v['month']]}: monthly counts of independent M6+ quakes stay within {P.pct(mn['max_dev'])} of what each month's length predicts."),
                f"Chi-square against equal rates per day, {P.fmt_p(mn['p'])}.", v["month"], "Earthquakes by month", None,
                {"kind": "p", "value": mn["p"], "adj": adj["month"]}),
    ]

    # ---- around Udaipur
    U = (24.58, 73.71)
    la, lo_ = np.radians(df["latitude"].values), np.radians(df["longitude"].values)
    dist = 6371 * 2 * np.arcsin(np.sqrt(np.sin((la - np.radians(U[0])) / 2) ** 2 +
                                         np.cos(np.radians(U[0])) * np.cos(la) * np.sin((lo_ - np.radians(U[1])) / 2) ** 2))
    near = df.assign(km=dist, place=df["place"].astype(str).str.replace("Bhach?u", "Bhachau", regex=False))
    near = near[near["km"] <= 1000].sort_values("time")
    n300, n600 = int((near["km"] <= 300).sum()), int((near["km"] <= 600).sum())
    biggest = near.loc[near["mag"].idxmax()] if len(near) else None
    last_near = near[near["km"] <= 600].iloc[-1] if n600 else None
    claims.append(P.claim("ea-udaipur", "Udaipur is safe from big earthquakes",
                          f"Can't be put as odds from 50 years of records, but the record is quiet: {n300} quake{'s' if n300 != 1 else ''} of M5+ within 300 km of Udaipur since {START_YEAR}, "
                          f"{n600} within 600 km. The largest within 1,000 km was M{biggest['mag']:.1f} ({biggest['time']:%Y}, {biggest['km']:.0f} km away: {biggest['place']})."
                          if biggest is not None else "No M5+ quakes within 1,000 km in the record.",
                          "India's seismic code puts Udaipur in a low-hazard zone; rare quakes can still be felt from far away (Gujarat, the Himalaya).",
                          "descriptive", "Earthquakes around Udaipur", None, tags=["udaipur"]))

    panels = []
    if len(near):
        panels.append(P.local(P.chart(
            "Earthquakes around Udaipur",
            f"Every M5+ earthquake within 1,000 km of Udaipur since {START_YEAR} (dot size = magnitude). Udaipur is the blue star.",
            [{"type": "scattergeo", "lat": P.ys(near["latitude"].values, 3), "lon": P.ys(near["longitude"].values, 3), "mode": "markers",
              "text": [f"M{m:.1f} · {t:%b %Y} · {k:.0f} km · {pl}" for m, t, k, pl in zip(near["mag"], near["time"], near["km"], near["place"].astype(str))],
              "hovertemplate": "%{text}<extra></extra>", "name": "M5+ quake",
              "marker": {"size": P.ys((near["mag"].values - 4.5) * 6, 1), "color": "--accent-2@0.7", "line": {"color": "--card", "width": 0.6}}},
             {"type": "scattergeo", "lat": [U[0]], "lon": [U[1]], "mode": "markers+text", "text": ["Udaipur"], "textposition": "top center", "name": "Udaipur",
              "textfont": {"color": "--ink", "size": 12}, "marker": {"size": 14, "symbol": "star", "color": "--accent"}, "hoverinfo": "skip"}],
            {"geo": {"scope": "asia", "projection": {"type": "mercator"}, "lataxis": {"range": [14, 35]}, "lonaxis": {"range": [62, 86]},
                     "showcountries": True, "countrycolor": "--line", "showland": True, "landcolor": "--card", "showocean": True, "oceancolor": "--bg",
                     "coastlinecolor": "--line", "bgcolor": "rgba(0,0,0,0)"}, "showlegend": False, "margin": {"l": 0, "r": 0, "t": 0, "b": 0}},
            height=440)))
        big_near = near[near["km"] <= 600].sort_values("mag", ascending=False).head(8)
        panels.append(P.local(P.table(
            "The biggest quakes within 600 km", "Largest M5+ earthquakes within 600 km of Udaipur since 1975 (USGS).",
            ["Date", "Magnitude", "Distance", "Where"],
            [[f"{r.time:%d %b %Y}", f"M{r.mag:.1f}", f"{r.km:.0f} km", r.place] for r in big_near.itertuples()])))
    last30 = df[df["time"] >= df["time"].max() - pd.Timedelta(days=30)]
    yr_now = df[df["time"].dt.year == df["time"].dt.year.max()]
    big_now = yr_now[yr_now["mag"] >= 6.0]
    frac = (df["time"].max().dayofyear / 365.25)
    tiles = [{"value": f"{len(big_now)}", "label": f"M6+ quakes so far in {df['time'].dt.year.max()} (pace for ~{len(big_now) / max(frac, 0.05):.0f}; long-run {c6.mean():.0f} a year incl. aftershocks)"},
             {"value": f"{len(last30[last30['mag'] >= 5])}", "label": f"M5+ quakes in the last 30 days (to {df['time'].max():%d %b %Y})"},
             {"value": f"{last30['mag'].max():.1f}" if len(last30) else "–", "label": "Largest magnitude in the last 30 days" + (f": {last30.loc[last30['mag'].idxmax(), 'place']}" if len(last30) else "")}]
    if len(alerts):
        tiles.append({"value": f"{len(alerts)}", "label": f"GDACS orange/red disaster alerts in the last 120 days"})
    panels.append(P.current(P.tiles("Latest readings", "From the live USGS catalogue and GDACS alerts.", tiles, wide=True)))
    if len(alerts):
        panels.append(P.current(P.table("Recent serious disaster alerts (GDACS)", "Orange and red alerts: events likely to need international help. Shown for context; not tested.",
                                        ["Date", "Type", "Alert", "Event", "Country"],
                                        [[r.date.strftime("%d %b %Y"), {"EQ": "Earthquake", "TC": "Cyclone", "FL": "Flood", "VO": "Volcano", "DR": "Drought", "WF": "Wildfire"}.get(r.type, r.type),
                                          r.alert, r.name, r.country] for r in alerts.head(12).itertuples()]), None))

    yl = list(yrs)
    panels.append(P.key(P.chart(
        "Big earthquakes per year",
        f"Yearly counts by size. Independent M6+ quakes (aftershocks removed): rank correlation with year {tr6['r']:+.2f} ({P.fmt_p(tr6['p'])}). "
        f"M5–6 counts: {tr5['r']:+.2f}. Smaller quakes depend more on how many seismometers are listening, so they are shown but not tested.",
        [P.bars(yl, P.ys(c5.values), "M5–6 (all)", "--muted@0.45"),
         P.line(yl, P.ys(c6.values), "M6+ (all)", "--accent", mode="lines+markers", marker={"size": 4}, axis="y2"),
         P.line(yl, P.ys(cnt(main6).values), "M6+ independent", "--accent-2", mode="lines+markers", marker={"size": 4}, axis="y2")],
        {"yaxis": {"title": {"text": "M5–6 per year"}}, "yaxis2": {"title": {"text": "M6+ per year"}, "rangemode": "tozero"}}, wide=True)))
    panels.append(P.key(P.chart(
        "Do big quakes cluster?",
        f"Independent M7+ quakes per year (aftershocks removed). Variance ÷ mean = {disp_main['ratio']:.2f}; random arrivals give about 1 (95% of random worlds stay below {disp_main['null_hi']:.2f}).",
        [P.bars(yl, P.ys(c7m.values), "Independent M7+", "--accent", hover="%{x}: %{y}<extra></extra>"),
         P.line(yl, P.ys(c7.values), "All M7+ (incl. aftershocks)", "--muted", width=1.2, dash="dot")],
        {"yaxis": {"title": {"text": "quakes per year"}}}, [P.hline(c7m.mean(), "--accent", "dot")])))
    hist, edges = np.histogram(mo["phase"], bins=30, range=(0, 1))
    panels.append(P.key(P.chart(
        "The Moon and earthquakes",
        "Independent M6+ quakes by lunar phase (0 = new moon, 0.5 = full moon). A tidal trigger would show peaks at both ends and the middle. Dashed line = equal spread.",
        [P.bars(P.ys((edges[:-1] + edges[1:]) / 2, 3), P.ys(hist), "Quakes", "--accent", hover="phase %{x:.2f}: %{y}<extra></extra>")],
        {"xaxis": {"tickvals": [0, 0.25, 0.5, 0.75, 1], "ticktext": ["new", "first quarter", "full", "last quarter", "new"]}, "yaxis": {"title": {"text": "quakes"}}, "showlegend": False},
        [P.hline(len(mo["phase"]) / 30, "--muted", "dash")])))
    hh, he = np.histogram(lh["hours"], bins=24, range=(0, 24))
    panels.append(P.key(P.chart(
        "Time of day",
        "Independent M6+ quakes by local solar hour (from longitude). Dashed line = equal spread across the day.",
        [P.bars(list(range(24)), P.ys(hh), "Quakes", ["--accent-2" if (h >= 20 or h < 4) else "--accent" for h in range(24)], hover="%{x}:00: %{y}<extra></extra>")],
        {"xaxis": {"title": {"text": "local hour"}, "dtick": 2}, "showlegend": False}, [P.hline(len(lh["hours"]) / 24, "--muted", "dash")])))
    panels.append(P.key(P.chart(
        "Earthquakes by month",
        "Independent M6+ quakes per calendar month vs the count expected from the month's length alone.",
        [P.bars(MONTHS, P.ys(mn["obs"].values), "Actual", "--accent"),
         P.line(MONTHS, P.ys(mn["exp"].values, 1), "Expected (equal rate per day)", "--ink", width=1.5, dash="dot", mode="lines+markers", marker={"size": 5})],
        {"yaxis": {"title": {"text": "quakes"}}})))
    panels.append(P.support(P.tiles("Effect of removing aftershocks", "Gardner–Knopoff windows: anything within a size-dependent distance and time of a bigger quake counts as its aftershock.",
                                    [{"value": f"{len(m6):,}", "label": f"M6+ quakes {START_YEAR}–{last_full}"},
                                     {"value": f"{n6:,}", "label": "left after removing aftershocks"},
                                     {"value": f"{mo_all['share']:.1%}", "label": "within 2 days of new/full moon, aftershocks included"},
                                     {"value": f"{mo['share']:.1%}", "label": "… aftershocks removed"}])))

    names_t = {"trend": "Rising trend in M6+ quakes", "cluster": "Global clustering of M7+", "moon": "New/full moon", "night": "Night-time", "month": "Seasonal months"}
    panels.append(P.tests_table(names_t, fam, adj, v))
    off_claims, off_panels, off_notes = official.run()        # pre-registered K2; empty without the FIRMS key
    claims += off_claims
    panels += off_panels
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Data:</b> USGS ComCat, all M5+ earthquakes worldwide from {START_YEAR}. The global catalogue is complete for M6+ over this period; smaller quakes were missed more often in early years.</li>
<li><b>Aftershocks:</b> one big quake brings many more, which would fake clustering and timing patterns. Gardner–Knopoff windows remove them; tests use the {n6:,} independent M6+ quakes.</li>
<li><b>Trend:</b> rank correlation of yearly counts with year; p-value from shuffling years 10,000 times.</li>
<li><b>Clustering:</b> variance ÷ mean of yearly M7+ counts against 10,000 simulated Poisson (random-arrival) catalogues of the same rate.</li>
<li><b>Moon:</b> phase from the mean synodic month (29.53 days). Doubling the angle maps new and full moon together, since tides peak at both; Rayleigh test.</li>
<li><b>Time of day:</b> local solar time from longitude; Rayleigh test on the 24-hour clock. Restricting to M6+ avoids the detection bias that makes small quakes look nocturnal.</li>
<li><b>Months:</b> chi-square against counts proportional to month length. Holm correction across {len(fam)} tests.</li>{"".join(off_notes)}</ul>""", wide=True)))

    holds = [c for c in claims if c["verdict"] == "supported"]
    takeaway = (f"Big earthquakes arrive like a steady, random rain: about {tr6['mean']:.0f} independent M6+ quakes a year, "
                + ("with no rise that survives testing, " if v["trend"] != "supported" else "with a rising trend, ")
                + ("no tie to the Moon, " if v["moon"] == "not supported" else "a small Moon effect, ")
                + ("the clock or the calendar. " if v["night"] == "not supported" and v["month"] == "not supported" else "and some timing pattern. ")
                + ("Even after removing aftershocks, M7+ years vary more than chance would give." if v["cluster"] == "supported" else
                   "Once aftershocks are removed, yearly counts of M7+ quakes vary no more than chance would give."))
    evidence = f"{len(df):,} M5+ quakes since {START_YEAR}; {len(holds)} of {len(claims)} claims hold up after correcting for {len(fam)} tests."
    now = [P.now_item(f"M6+ quakes so far in {df['time'].dt.year.max()}", f"{len(big_now)}", f"Long-run average {c6.mean():.0f} a year including aftershocks.", "low"),
           P.now_item("Largest quake in the last 30 days", f"M{last30['mag'].max():.1f}" if len(last30) else "–",
                      (last30.loc[last30['mag'].idxmax(), 'place'] if len(last30) else "") + ". Timing of big quakes is indistinguishable from chance.", "low")]
    if last_near is not None:
        now.insert(0, P.now_item("Latest M5+ quake within 600 km of Udaipur", f"M{last_near['mag']:.1f}",
                                 f"{last_near['time']:%d %b %Y}, {last_near['km']:.0f} km away ({last_near['place']}).", "low", place="udaipur"))
    now = [dict(n, place=n.get("place")) for n in now]
    local_html = (f"<p>Udaipur sits on old, stable rock in one of India's lowest earthquake-hazard zones. Since {START_YEAR} the USGS recorded "
                  f"<b>{n300}</b> quake{'s' if n300 != 1 else ''} of M5+ within 300 km and {n600} within 600 km"
                  + (f"; the strongest in the wider region was M{biggest['mag']:.1f} in {biggest['time']:%Y}, {biggest['km']:.0f} km away ({biggest['place']})." if biggest is not None else ".")
                  + "</p><ul><li><b>Should a full moon or a hot day worry you?</b> No: worldwide, big quakes show no link to the Moon, the hour or the month.</li>"
                  "<li><b>Is the Earth getting shakier?</b> Not provably: big quakes arrive at a steady, random rate.</li>"
                  "<li><b>What matters for Udaipur</b> is building quality for rare, distant shocks — not timing myths.</li></ul>")
    story = P.story("Every big quake in the news brings the same questions: is the Earth getting shakier, is it the full moon — and could it happen here in Udaipur?",
                    local_html, f"{n300} M5+ quake{'s' if n300 != 1 else ''} within 300 km of Udaipur since {START_YEAR}; timing myths (Moon, night, season) don't hold.")
    return {"title": "Restless Earth", "story": story, "question": "Do earthquakes follow the Moon, the clock or the calendar — or is it chance?",
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://earthquake.usgs.gov/fdsnws/event/1/'>USGS ComCat</a> earthquake catalogue; <a href='https://www.gdacs.org/'>GDACS</a> disaster alerts.",
            "gaps": "NASA FIRMS fire data needs a personal API key, so wildfires aren't covered. GDACS alerts are shown, not tested: their criteria changed over time.",
            "panels": panels, "claims": claims, "now": now}
