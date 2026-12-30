"""Across dashboards · Connections: claims that need two datasets at once.

C1  A dry monsoon before a Lok Sabha election costs sitting MPs their seats (rain × TCPD Lok Dhaba)
C2  Delhi's autumn smog is blown in from Punjab's fields (Delhi PM2.5 × ERA5 wind)
C3  IPL fans are fair-weather: winning drives Wikipedia interest (IPL results × pageviews)
C4  People forget an earthquake within a week (USGS quakes × pageviews)

Hypotheses, directions and nulls were fixed in research/PREREGISTRATION.md (idea 3) before analysis.
"""
import itertools
import json

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

from shared import page as P
from shared import sources as S
from shared import stats as T

# ------------------------------------------------------------------ C1 data

STATE_POINTS = {
    "Uttar_Pradesh": [(26.8, 80.9), (27.2, 78.0)], "Bihar": [(25.6, 85.1), (26.1, 86.6)], "West_Bengal": [(22.6, 88.4), (24.8, 88.1)],
    "Maharashtra": [(19.1, 74.7), (21.1, 79.1)], "Andhra_Pradesh": [(17.4, 78.5), (15.9, 80.0)], "Madhya_Pradesh": [(23.2, 79.9), (22.7, 75.9)],
    "Tamil_Nadu": [(13.1, 80.3), (10.8, 78.7)], "Gujarat": [(23.0, 72.6), (21.2, 72.8)], "Karnataka": [(12.97, 77.6), (15.3, 75.1)],
    "Rajasthan": [(26.9, 75.8), (26.2, 73.0)], "Odisha": [(20.3, 85.8), (21.5, 84.0)], "Kerala": [(10.5, 76.2), (8.5, 76.9)],
    "Haryana": [(29.0, 76.1), (28.4, 77.0)], "Assam": [(26.2, 91.7), (26.7, 94.2)], "Punjab": [(30.9, 75.8), (31.6, 74.9)],
}
ALIASES = {"Mysore": "Karnataka", "Orissa": "Odisha"}
# The monsoon voters had just lived through: the same year if the poll came after the monsoon (Oct–Dec), else the year before.
POLL_MONSOON = {1967: 1966, 1971: 1970, 1977: 1976, 1980: 1979, 1984: 1984, 1989: 1989, 1991: 1990, 1996: 1995, 1998: 1997,
                1999: 1998, 2004: 2003, 2009: 2008, 2014: 2013, 2019: 2018}


def state_rain(first=1950, last=2019):
    """June–September rain per state (mean of its points) as a departure from the state's 1971–2020 normal."""
    out = {}
    states = list(STATE_POINTS)
    for half in (states[:8], states[8:]):
        pts = [(s, p) for s in half for p in STATE_POINTS[s]]
        lat = ",".join(str(p[0]) for _, p in pts)
        lon = ",".join(str(p[1]) for _, p in pts)
        url = (f"https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date={first}-06-01&end_date=2020-09-30"
               f"&daily=precipitation_sum&models=era5&timezone=Asia%2FKolkata")
        data = json.loads(S.get(url, f"openmeteo_era5_states_{half[0]}.json", max_age=365 * S.DAY, timeout=300, pause=2.0))
        data = data if isinstance(data, list) else [data]
        for (st, _), d in zip(pts, data):
            x = pd.Series(d["daily"]["precipitation_sum"], index=pd.to_datetime(d["daily"]["time"]), dtype=float)
            x = x[x.index.month.isin([6, 7, 8, 9])]
            out.setdefault(st, []).append(x.groupby(x.index.year).sum())
    rain = pd.DataFrame({st: pd.concat(v, axis=1).mean(axis=1) for st, v in out.items()})
    S.log("ERA5 monsoon rain by state (Open-Meteo)", 2020)
    return rain / rain.loc[1971:2020].mean() - 1


def c1_table():
    from projects.incumbency import data as ID
    df = ID.load()
    df = df.assign(state=df["State_Name"].astype(str).replace(ALIASES))
    inc = df[df["Incumbent"] & df["Year"].isin(POLL_MONSOON) & df["state"].isin(STATE_POINTS)]
    g = inc.groupby(["Year", "state"])["won"].agg(["mean", "size"]).reset_index()
    rain = state_rain()
    g["rain"] = [rain.loc[POLL_MONSOON[y], s] for y, s in zip(g["Year"], g["state"])]
    return g[g["size"] >= 3].reset_index(drop=True)


def within_corr(rate, x, w, groups):
    """Weighted correlation of rate and x after removing each group's weighted mean from both (election fixed effects)."""
    gi = pd.factorize(np.asarray(groups))[0]
    ww = np.asarray(w, float)
    sw = np.bincount(gi, weights=ww)
    wm = lambda v: (np.bincount(gi, weights=ww * v) / sw)[gi]
    rate, x = np.asarray(rate, float), np.asarray(x, float)
    rr, xx = rate - wm(rate), x - wm(x)
    cov = np.sum(ww * rr * xx)
    return float(cov / np.sqrt(np.sum(ww * rr ** 2) * np.sum(ww * xx ** 2))), rr, xx


def c1_test(g, transform=lambda x: x, n=10000, label="c1"):
    groups = g["Year"].values
    x = transform(g["rain"].values)
    obs, rr, xx = within_corr(g["mean"].values, x, g["size"].values, groups)
    gi = pd.factorize(groups)[0]
    rng = np.random.default_rng(T.seed_for("connections", label))
    # Shuffling x within an election leaves the election means unchanged, so the de-meaned x is just permuted within groups.
    w = g["size"].values
    null = np.empty(n)
    for j in range(n):
        o = T.shuffle_within(gi, rng)
        xs_ = xx[o]
        null[j] = np.sum(w * rr * xs_) / np.sqrt(np.sum(w * rr ** 2) * np.sum(w * xs_ ** 2))
    slope = float(np.sum(w * rr * xx) / np.sum(w * xx ** 2))   # re-election change per unit of rain departure
    return {"r": obs, "null": null, "slope": slope, "n": len(g), "elections": int(len(np.unique(groups))), "rr": rr, "xx": xx}


# ------------------------------------------------------------------ C2 data

def delhi_daily():
    from projects.breathe import data as BD
    s = BD.load()
    day = s.groupby(s.index.normalize()).agg(["mean", "size"])
    pm = day.loc[day["size"] >= 18, "mean"]
    first, last = pm.index.min(), pm.index.max()
    url = (f"https://archive-api.open-meteo.com/v1/archive?latitude=28.60&longitude=77.20&start_date={first:%Y-%m-%d}&end_date={last:%Y-%m-%d}"
           f"&daily=wind_direction_10m_dominant,wind_speed_10m_mean&models=era5&timezone=Asia%2FKolkata")
    d = json.loads(S.get(url, "openmeteo_era5_delhi_wind.json", max_age=14 * S.DAY, timeout=300, pause=1.0))["daily"]
    w = pd.DataFrame({"dir": d["wind_direction_10m_dominant"], "speed": d["wind_speed_10m_mean"]}, index=pd.to_datetime(d["time"]), dtype=float)
    S.log("ERA5 daily wind at Delhi (Open-Meteo)", w.dropna().index.max())
    out = pd.concat([np.log(pm.rename("lpm")), w], axis=1).dropna()
    out["nw"] = (out["dir"] >= 270) & (out["dir"] <= 360)
    md = out.index.month * 100 + out.index.day
    out["season"] = np.where((md >= 1015) & (md <= 1130), "burn", np.where((md >= 1215) | (md <= 131), "winter", ""))
    out["sy"] = out.index.year - ((out.index.month == 1)).astype(int)     # Dec–Jan winter belongs to December's year
    return out[out["season"] != ""]


def c2_test(df, strata=None):
    """Per year: (NW − other) in the burning season minus (NW − other) in Dec–Jan. Exact sign-flip null across years.
    strata: optional column; gaps are then averaged across its levels (e.g. wind-speed terciles)."""
    rows = []
    for y, q in df.groupby("sy"):
        gaps = {}
        for se in ("burn", "winter"):
            z = q[q["season"] == se]
            if strata is None:
                ok = z["nw"].sum() >= 3 and (~z["nw"]).sum() >= 3
                gaps[se] = z.loc[z["nw"], "lpm"].mean() - z.loc[~z["nw"], "lpm"].mean() if ok else np.nan
            else:
                gs = [t.loc[t["nw"], "lpm"].mean() - t.loc[~t["nw"], "lpm"].mean() for _, t in z.groupby(strata)
                      if t["nw"].sum() >= 2 and (~t["nw"]).sum() >= 2]
                gaps[se] = np.mean(gs) if gs else np.nan
        rows.append({"year": int(y), **gaps, "nw_burn": int(q.loc[q["season"] == "burn", "nw"].sum()), "days_burn": int((q["season"] == "burn").sum())})
    t = pd.DataFrame(rows).dropna()
    t["did"] = t["burn"] - t["winter"]
    d = t["did"].values
    obs = float(d.mean())
    flips = np.array(list(itertools.product([1, -1], repeat=len(d)))) if len(d) <= 16 else \
        np.random.default_rng(T.seed_for("c2")).choice([1, -1], size=(20000, len(d)))
    null = (flips * d).mean(axis=1)
    return {"did": obs, "p": T.emp_p(null, obs, "greater"), "years": t, "null": null, "n": len(d)}


# ------------------------------------------------------------------ C3 data

IPL_TITLES = {"Chennai Super Kings": ["Chennai_Super_Kings"], "Mumbai Indians": ["Mumbai_Indians"],
              "Royal Challengers Bengaluru": ["Royal_Challengers_Bengaluru", "Royal_Challengers_Bangalore"],
              "Kolkata Knight Riders": ["Kolkata_Knight_Riders"], "Rajasthan Royals": ["Rajasthan_Royals"],
              "Delhi Capitals": ["Delhi_Capitals", "Delhi_Daredevils"], "Punjab Kings": ["Punjab_Kings", "Kings_XI_Punjab"],
              "Sunrisers Hyderabad": ["Sunrisers_Hyderabad"]}


def ipl_views():
    from projects.hype import data as HD
    out = {}
    for team, titles in IPL_TITLES.items():
        parts = []
        for t in titles:
            try:
                parts.append(HD.article(t))
            except Exception:
                pass
        if parts:
            out[team] = pd.concat(parts, axis=1).sum(axis=1, min_count=1)
    return pd.DataFrame(out)


def c3_rows(M, views):
    s = M[(M["comp"] == "IPL") & M["decided"] & (M["date"] >= views.index.min() + pd.Timedelta(days=8))]
    rows = []
    for _, m in s.iterrows():
        for team in (m["team1"], m["team2"]):
            if team not in views:
                continue
            v = views[team]
            d = m["date"].normalize()
            before = v.loc[d - pd.Timedelta(days=7): d - pd.Timedelta(days=1)]
            after = v.get(d + pd.Timedelta(days=1), np.nan)
            if before.notna().sum() >= 5 and np.isfinite(after) and after > 0:
                rows.append({"team": team, "year": int(m["year"]), "date": d, "won": m["win_team"] == team,
                             "lift": float(np.log(after) - np.log(before.mean()))})
    return pd.DataFrame(rows)


def c3_test(r, n=10000):
    y, g = r["lift"].values, r["won"].values
    obs = float(y[g].mean() - y[~g].mean())
    strata = pd.factorize(r["team"] + "|" + r["year"].astype(str))[0]
    rng = np.random.default_rng(T.seed_for("connections", "c3"))
    null = np.array([(lambda gg: y[gg].mean() - y[~gg].mean())(g[T.shuffle_within(strata, rng)]) for _ in range(n)])
    return {"gap": obs, "p": T.emp_p(null, obs, "greater"), "null": null, "n": len(r), "win_lift": float(y[g].mean()),
            "loss_lift": float(y[~g].mean())}


# ------------------------------------------------------------------ C4 data

def c4_curves(quakes, views, horizon=30, base_days=28):
    quakes = quakes.assign(time=quakes["time"].dt.tz_convert(None) if quakes["time"].dt.tz is not None else quakes["time"])
    q = quakes[(quakes["mag"] >= 7.0) & (quakes["time"] >= views.index.min() + pd.Timedelta(days=base_days + 1))].sort_values("time")
    q = q[q["time"] <= views.dropna().index.max() - pd.Timedelta(days=horizon)]
    prev = q["time"].diff().dt.days
    q = q[(prev.isna()) | (prev > 14)]                       # pre-registered: no other M7+ in the previous 14 days
    curves, kept = [], []
    for _, e in q.iterrows():
        d = e["time"].tz_localize(None).normalize() if getattr(e["time"], "tzinfo", None) else e["time"].normalize()
        base = views.loc[d - pd.Timedelta(days=base_days): d - pd.Timedelta(days=1)].median()
        win = views.loc[d: d + pd.Timedelta(days=horizon)].values
        if np.isfinite(base) and base > 0 and len(win) == horizon + 1:
            curves.append(win / base - 1)
            kept.append(e)
    return np.array(curves), pd.DataFrame(kept)


def c4_test(curves, n_boot=5000):
    t = np.arange(1, curves.shape[1])
    mean = curves.mean(axis=0)[1:]
    raw = curves[:, 1:]

    def after_share(c):
        tot = c.sum()
        return float(c[7:].sum() / tot) if tot > 0 else np.nan     # days 8..30 of days 1..30

    share = after_share(np.clip(mean, 0, None))
    rng = np.random.default_rng(T.seed_for("connections", "c4"))
    boots = np.array([after_share(np.clip(raw[rng.integers(0, len(raw), len(raw))].mean(axis=0), 0, None)) for _ in range(n_boot)])
    boots = boots[np.isfinite(boots)]
    # One-sided test of the claim "under 20% of the attention comes after the first week".
    p = float((np.sum(boots >= 0.20) + 1) / (len(boots) + 1))
    y = np.clip(mean, 1e-6, None)
    fits = {}
    for name, f, p0 in (("exponential", lambda x, a, k: a * np.exp(-x / k), (y[0], 3.0)),
                        ("power law", lambda x, a, b: a * x ** (-b), (y[0], 1.0))):
        try:
            par, _ = curve_fit(f, t, y, p0=p0, maxfev=20000)
            rss = float(np.sum((y - f(t, *par)) ** 2))
            fits[name] = {"par": par, "aic": len(t) * np.log(rss / len(t)) + 4, "fit": f(t, *par)}
        except Exception:
            pass
    return {"share": share, "lo": float(np.percentile(boots, 2.5)), "hi": float(np.percentile(boots, 97.5)), "p": p,
            "mean": mean, "t": t, "fits": fits, "n": len(curves), "boots": boots}


# ------------------------------------------------------------------ page

def build(ctx=None):
    from projects.cricket import analysis as CA
    from projects.cricket import data as CD
    from projects.earth import catalogue
    from projects.hype import data as HD

    g = c1_table()
    c1 = c1_test(g)
    c1x = c1_test(g, transform=np.abs, label="c1-abs")
    p_c1 = T.emp_p(c1["null"], c1["r"], "greater")        # drier (lower rain) → lower re-election = positive correlation with rain
    p_c1x = T.emp_p(c1x["null"], c1x["r"], "two")

    dd = delhi_daily()
    c2 = c2_test(dd)
    dd = dd.assign(speed_t=dd.groupby(["sy", "season"])["speed"].transform(lambda x: pd.qcut(x.rank(method="first"), 3, labels=False)))
    c2s = c2_test(dd, strata="speed_t")

    M = CA.prepare(CD.load())
    views = ipl_views()
    r3 = c3_rows(M, views)
    c3 = c3_test(r3)

    quakes = catalogue(5.0)
    eq_views = HD.article("Earthquake")
    curves, kept = c4_curves(quakes, eq_views)
    c4 = c4_test(curves)

    fam = {"c1": p_c1, "c2": c2["p"], "c3": c3["p"], "c4": c4["p"]}
    adj = P.holm_family(fam)
    per10 = c1["slope"] * 0.10                    # re-election change for a monsoon 10% wetter
    v = {"c1": P.verdict(p_c1, adj["c1"], per10 >= 0.01) if c1["r"] > 0 else "not supported",
         "c2": P.verdict(c2["p"], adj["c2"], c2["did"] >= np.log(1.15)) if c2["did"] > 0 else "not supported",
         "c3": P.verdict(c3["p"], adj["c3"], c3["gap"] >= np.log(1.05)) if c3["gap"] > 0 else "not supported",
         "c4": P.verdict(c4["p"], adj["c4"], True) if c4["share"] < 0.20 else "not supported"}
    pts = lambda x: f"{100 * x:+.1f} points"
    xpct = lambda x: f"{np.expm1(x):+.0%}"
    rj = g[g["state"] == "Rajasthan"].sort_values("Year")
    claims = [
        P.claim("cx-monsoon-vote", "A dry monsoon before an election costs sitting MPs their seats",
                (f"{P.LEAD[v['c1']] if v['c1'] != 'not supported' else ('No' if c1['r'] <= 0 else 'Not proven')}: within the same Lok Sabha election, "
                 f"states that had just had a drier monsoon re-elected their sitting MPs {'less' if c1['r'] > 0 else 'no less'} often "
                 f"(correlation {c1['r']:+.2f}; about {pts(per10)} of re-election for every 10% more rain). "
                 f"Extremes either way: correlation {c1x['r']:+.2f}."),
                f"{c1['n']} state-elections in {c1['elections']} Lok Sabha polls, 1967–2019; rain shuffled between states within each election, one-sided {P.fmt_p(p_c1)}. "
                f"Cole, Healy & Werker (2012) found this for state assemblies.",
                v["c1"], "Pre-election monsoon and sitting MPs", None, {"kind": "p", "value": p_c1, "adj": adj["c1"]},
                null=P.null_world(c1["null"], c1["r"], "greater", "within-election correlation, rain vs re-election")),
        P.claim("cx-smog-wind", "Delhi's autumn smog is blown in from Punjab's fields",
                (f"{P.LEAD[v['c2']] if v['c2'] != 'not supported' else ('No' if c2['did'] <= 0 else 'Not proven')}: in the stubble-burning season (15 Oct–30 Nov), "
                 f"north-westerly days are {xpct(c2['did'])} dirtier, relative to other wind days, than the same winds make Delhi's air in December–January, when no fields burn. "
                 f"Comparing days of similar wind speed: {xpct(c2s['did'])}."),
                f"{c2['n']} burning seasons of daily PM2.5 at the US Embassy and ERA5 wind; every sign flip of the yearly gaps enumerated, one-sided {P.fmt_p(c2['p'])}.",
                v["c2"], "North-west winds and Delhi's air", None, {"kind": "p", "value": c2["p"], "adj": adj["c2"]}, tags=["india"],
                null=P.null_world(c2["null"], c2["did"], "greater", "extra dirtiness of NW-wind days in burning season (log)")),
        P.claim("cx-fans", "IPL fans are fair-weather: a win draws more interest than a loss",
                (f"{P.LEAD[v['c3']] if v['c3'] != 'not supported' else ('No' if c3['gap'] <= 0 else 'Not proven')}: the day after a win, a team's Wikipedia page gets "
                 f"{xpct(c3['win_lift'])} views vs its previous week; after a loss {xpct(c3['loss_lift'])} (a gap of {xpct(c3['gap'])})."),
                f"{c3['n']:,} team-matches, 8 franchises, 2016 on; win/loss labels shuffled within team-season, one-sided {P.fmt_p(c3['p'])}.",
                v["c3"], "Wikipedia interest after wins and losses", None, {"kind": "p", "value": c3["p"], "adj": adj["c3"]}, tags=["india"],
                null=P.null_world(c3["null"], c3["gap"], "greater", "next-day interest gap, wins − losses (log)")),
        P.claim("cx-forget", "People forget a big earthquake within a week",
                (f"{P.LEAD[v['c4']] if v['c4'] != 'not supported' else 'No'}: of the extra attention the Wikipedia article 'Earthquake' gets in the month after an M7+ quake, "
                 f"{P.pct(c4['share'])} comes after the first week (95% range {P.pct(c4['lo'])}–{P.pct(c4['hi'])}); the claim needs under 20%. "
                 + (f"The fade follows a {min(c4['fits'], key=lambda k: c4['fits'][k]['aic'])} better than the alternative." if len(c4["fits"]) == 2 else "")),
                f"{c4['n']} M7+ quakes since mid-2015 (none within 14 days of another); quakes resampled, one-sided {P.fmt_p(c4['p'])}.",
                v["c4"], "How fast attention to an earthquake fades", None, {"kind": "share", "value": c4["share"], "lo": c4["lo"], "hi": c4["hi"],
                                                                         "label": "after week one"}),
    ]

    panels = []
    panels.append(P.key(P.chart(
        "Pre-election monsoon and sitting MPs",
        "Each dot is a state in one Lok Sabha election: the monsoon voters had just lived through (across) and the share of recontesting MPs who won (up), "
        "both measured against that election's average across states, so national waves cancel out. Dot size: number of MPs.",
        [P.points(P.ys(c1["xx"]), P.ys(c1["rr"]), "State-election", "--accent", size=[float(6 + 1.2 * np.sqrt(s_)) for s_ in g["size"]],
                  text=None, hover="%{customdata}<extra></extra>") | {"customdata": [f"{s.replace('_', ' ')} {y}: rain {r:+.0%}, re-elected {m:.0%}" for s, y, r, m in
                                                                     zip(g["state"], g["Year"], g["rain"], g["mean"])]}],
        {"xaxis": {"tickformat": "+.0%", "title": {"text": "monsoon rain vs state normal, relative to the election's average"}},
         "yaxis": {"tickformat": "+.0%", "title": {"text": "re-election rate vs election average"}}, "showlegend": False},
        [P.vline(0, "--muted", "dot"), P.hline(0, "--muted", "dot")], wide=True)))
    yt = c2["years"]
    panels.append(P.key(P.chart(
        "North-west winds and Delhi's air",
        "How much dirtier north-westerly days are than other days, each year: in the stubble-burning season (15 Oct–30 Nov) and in December–January (no burning). "
        "Smoke carried from Punjab and Haryana should only show up in the burning season.",
        [P.bars(P.xs(yt["year"]), P.ys(np.expm1(yt["burn"].values)), "Burning season", "--accent-2"),
         P.bars(P.xs(yt["year"]), P.ys(np.expm1(yt["winter"].values)), "Dec–Jan", "--accent")],
        {"yaxis": {"tickformat": "+.0%", "title": {"text": "NW-wind days vs other days"}}}, [P.hline(0, "--line", "solid")])))
    panels.append(P.key(P.chart(
        "Wikipedia interest after wins and losses",
        "Change in a franchise's Wikipedia views the day after a match, compared with its previous week.",
        [{"type": "box", "y": P.ys(np.expm1(r3.loc[r3["won"], "lift"].values)), "name": "After a win", "marker": {"color": "--accent"}, "boxpoints": False},
         {"type": "box", "y": P.ys(np.expm1(r3.loc[~r3["won"], "lift"].values)), "name": "After a loss", "marker": {"color": "--accent-2"}, "boxpoints": False}],
        {"yaxis": {"tickformat": "+.0%", "range": [-0.6, 2.5]}, "showlegend": False})))
    tr = [P.line(list(range(0, curves.shape[1])), P.ys(np.r_[curves.mean(axis=0)[0], c4["mean"]]), "Average extra views", "--accent", mode="lines+markers",
                 marker={"size": 5})]
    for name, col in (("exponential", "--muted"), ("power law", "--c3")):
        if name in c4["fits"]:
            tr.append(P.line(list(map(int, c4["t"])), P.ys(c4["fits"][name]["fit"]), f"{name} fit", col, dash="dot"))
    panels.append(P.key(P.chart(
        "How fast attention to an earthquake fades",
        f"Extra daily views of the Wikipedia article 'Earthquake' after {c4['n']} M7+ quakes, vs the median of the 4 weeks before (day 0 = quake day, UTC). "
        "A long tail means people keep reading after the news moves on.",
        tr, {"xaxis": {"title": {"text": "days after the quake"}}, "yaxis": {"tickformat": "+.0%"}}, [P.vline(7.5, "--muted", "dot")])))
    if len(rj):
        panels.append(P.local(P.table(
            "Rajasthan: the monsoon before each Lok Sabha election",
            "Descriptive only: one state's 13 elections are far too few to test on their own.",
            ["Election", "Monsoon", "Rain vs normal", "Sitting MPs re-elected"],
            [[int(y), POLL_MONSOON[int(y)], f"{r:+.0%}", f"{m:.0%} of {int(n_)}"] for y, r, m, n_ in zip(rj["Year"], rj["rain"], rj["mean"], rj["size"])])))
    rr_ = r3[r3["team"] == "Rajasthan Royals"]
    if len(rr_) >= 20:
        panels.append(P.local(P.tiles(
            "Rajasthan Royals fans",
            "The same next-day measure for the Royals alone (descriptive; too few matches for a separate test).",
            [{"value": xpct(rr_.loc[rr_["won"], "lift"].mean()), "label": f"Royals' page the day after a win ({int(rr_['won'].sum())} wins)"},
             {"value": xpct(rr_.loc[~rr_["won"], "lift"].mean()), "label": f"…and after a loss ({int((~rr_['won']).sum())} losses)"}])))
    names = {"c1": "Dry monsoon → sitting MPs lose", "c2": "Smog blown in from Punjab", "c3": "Fair-weather IPL fans", "c4": "Earthquakes forgotten in a week"}
    from .chain import chain
    ch_claim, ch_panel, _ = chain(list((ctx or {}).get("claims", [])) + claims, g)
    panels.append(ch_panel)
    panels.append(P.tests_table(names, fam, adj, v))
    panels.append(P.method(P.note("How each connection was tested", f"""<ul>
<li><b>Monsoon → MPs.</b> 15 large states, Lok Sabha 1967–2019 (TCPD). Rain: ERA5 June–September totals at two points per state, as a % of the state's 1971–2020 normal,
for the monsoon just before the poll. Both rain and re-election are measured within each election (election fixed effects), so nationwide waves can't create the link.
Null: rain shuffled between states inside each election. 'Holds up' also needs at least 1 point of re-election per 10% of rain.</li>
<li><b>Smoke from Punjab.</b> Daily PM2.5 (18+ hourly readings) and ERA5's dominant wind direction at Delhi. North-westerly = 270°–360°. The burning-season gap minus the
December–January gap removes everything NW winds do to Delhi's air all winter (e.g. bringing cold, still air). Each year gives one difference; the null flips their signs
(every one of the 2<sup>n</sup> combinations), so days within a season never count as independent.</li>
<li><b>Fans.</b> Wikipedia views (all access, humans) of the eight franchises that played most seasons, summing renamed titles (Delhi Daredevils, Kings XI Punjab,
Royal Challengers Bangalore). Win/loss labels shuffled within each team-season.</li>
<li><b>Forgetting.</b> Views of the article 'Earthquake' around each M7+ quake (USGS) since July 2015, skipping quakes within 14 days of another M7+. Share of the
30-day extra attention after day 7; quakes resampled for the interval and the one-sided test.</li>
<li>Holm correction across the four tests. Hypotheses and directions were fixed in <code>research/PREREGISTRATION.md</code> before the analysis.</li></ul>""", wide=True)))

    held = [c for c in claims if c["verdict"] == "supported"]
    takeaway = (f"{len(held)} of {len(claims)} cross-dataset claims hold up. "
                + ("Smoke really does ride the north-west wind into Delhi in burning season. " if v["c2"] == "supported" else "")
                + ("A dry monsoon before a Lok Sabha poll costs sitting MPs. " if v["c1"] == "supported" else
                   "A dry pre-election monsoon doesn't measurably cost sitting MPs. " if v["c1"] == "not supported" else
                   "A dry pre-election monsoon may cost sitting MPs, but not provably. "))
    evidence = f"Four tests joining seven datasets; Holm-corrected; hypotheses fixed before analysis."
    local_html = (f"<ul><li><b>Rajasthan's MPs and the monsoon:</b> the national test {'finds' if v['c1'] == 'supported' else 'does not find'} a rain penalty; "
                  f"Rajasthan's own record is in the table below.</li>"
                  f"<li><b>Royals fans</b> click more after a win than a loss? See the tiles below — the league-wide answer is "
                  f"{'yes' if v['c3'] == 'supported' else 'not clearly'}.</li></ul>")
    return {"title": "Connections", "question": "Which claims only show up when two datasets are joined?", "kind": "cross",
            "story": P.story("Some of the most popular claims cut across topics: does the monsoon swing elections, does Punjab's stubble choke Delhi, "
                             "do fans only care when their team wins? Each needs two datasets at once.", local_html,
                             f"{len(held)} of {len(claims)} cross-dataset claims hold up."),
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "TCPD Lok Dhaba; ERA5 via Open-Meteo; OpenAQ archive (US Embassy New Delhi); Cricsheet; Wikimedia pageviews; USGS ComCat.",
            "gaps": "State rain uses two reanalysis points per state; Lok Sabha data end in 2019. Delhi has one long-running monitor. Wikipedia views measure English-language interest only.",
            "panels": panels, "claims": claims + [ch_claim], "now": []}
