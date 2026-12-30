"""Dashboard · Is Udaipur getting hotter? Eight things people in Udaipur say about the weather, tested on 75 years of
ERA5 reanalysis and checked against the city's own NOAA station records. Hypotheses and pass rules were fixed in
research/PREREGISTRATION.md (idea 8) before the data were analysed."""
import numpy as np
import pandas as pd

from shared import page as P
from shared import stats as T

from . import data as D

BASE = (1961, 1990)          # climate baseline (WMO's classic normal)
EARLY, LATE = (1950, 1987), (1988, None)
HEAVY = 64.5                 # IMD 'heavy rain' threshold, mm/day
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ------------------------------------------------------------------ yearly series

def complete_years(df, col, months, min_frac=0.95):
    """Years where `col` is present on at least min_frac of the days in `months` (ERA5's current year is partial)."""
    s = df[col][df.index.month.isin(months)]
    have = s.notna().groupby(s.index.year).sum()
    need = s.groupby(s.index.year).size()
    expected = {y: sum(pd.Period(f"{y}-{m:02d}").days_in_month for m in months) for y in need.index}
    return [y for y in need.index if have[y] >= min_frac * expected[y]]


def yearly(df):
    yrs_amj = complete_years(df, "tmax", [4, 5, 6])
    yrs_all = complete_years(df, "tmax", range(1, 13))
    yrs_jjas = complete_years(df, "rain", [6, 7, 8, 9])
    amj = df[df.index.month.isin([4, 5, 6])]
    out = {}
    out["summer_tmax"] = amj["tmax"].groupby(amj.index.year).mean().loc[yrs_amj]
    ann = df.groupby(df.index.year)
    out["tmax"] = ann["tmax"].mean().loc[yrs_all]
    out["tmin"] = ann["tmin"].mean().loc[yrs_all]
    out["dtr"] = (out["tmax"] - out["tmin"])
    # First day of the year reaching 40 °C (NaN if none); only years with complete Jan–Jun data.
    yrs_h1 = complete_years(df, "tmax", range(1, 7))
    hot = df[(df["tmax"] >= 40) & (df.index.month <= 6)]
    first = hot.groupby(hot.index.year).apply(lambda g: g.index.min().dayofyear)
    out["first40"] = first.reindex(yrs_h1)
    thr = amj["tmax"][(amj.index.year >= BASE[0]) & (amj.index.year <= BASE[1])].quantile(0.95)
    out["hot_days"] = (amj["tmax"] > thr).groupby(amj.index.year).sum().loc[yrs_amj].astype(float)
    out["hot_thr"] = float(thr)
    # Winter = Dec of the previous year + Jan, Feb (labelled by the Jan–Feb year).
    w = df[df.index.month.isin([12, 1, 2])]
    wy = w.index.year + (w.index.month == 12)
    cnt = w["tmin"].notna().groupby(wy).sum()
    out["winter_tmin"] = w["tmin"].groupby(wy).mean()[cnt >= 85]
    out["cold_nights"] = (w["tmin"] < 5).groupby(wy).sum()[cnt >= 85].astype(float)
    jj = df[df.index.month.isin([6, 7, 8, 9])]
    out["monsoon"] = jj["rain"].groupby(jj.index.year).sum().loc[yrs_jjas]
    out["heavy"] = (jj["rain"] >= HEAVY).groupby(jj.index.year).sum().loc[yrs_jjas].astype(float)
    out["wb_max"] = ann["wb"].max().loc[[y for y in yrs_all if y in ann["wb"].max().dropna().index]]
    return out


def one_sided_trend(series, direction, label):
    """Rank trend with a 5-year block-shuffle null (neighbouring years are alike). direction: +1 rising, -1 falling.
    Returns r, one-sided p in the stated direction, slope per decade."""
    s = series.dropna()
    r, p2, null = T.block_trend(s.values, block=5, seed=T.seed_for("heat", label), return_null=True)
    p1 = p2 / 2 if np.sign(r) == direction else 1 - p2 / 2
    return {"r": r, "p": float(min(max(p1, 1e-4), 1.0)), "slope": T.trend_slope(s.index, s.values), "n": len(s),
            "first": float(s.loc[:s.index.min() + 29].mean()), "last": float(s.loc[s.index.max() - 29:].mean()),
            "y0": int(s.index.min()), "y1": int(s.index.max()), "series": s,
            "null": P.null_world(null, r, "greater" if direction > 0 else "less", "rank trend over the years")}


# ------------------------------------------------------------------ validation against the station

def validate(df, dabok, city):
    res = {}
    j = pd.concat([df["tmax"], dabok["TMAX"]], axis=1, keys=["era5", "stn"]).dropna()
    res["tmax_r"] = float(j.corr().iloc[0, 1])
    res["tmax_bias"] = float((j["era5"] - j["stn"]).mean())
    res["tmax_days"] = len(j)
    # Summer trend over the overlap, in both: years with 80%+ of April–June station days.
    a = j[j.index.month.isin([4, 5, 6])]
    yr = a.groupby(a.index.year).agg(era5=("era5", "mean"), stn=("stn", "mean"), n=("stn", "size"))
    yr = yr[yr["n"] >= 0.8 * 91]
    res["overlap_years"] = [int(y) for y in yr.index]
    if len(yr) >= 8:
        res["trend_era5"] = T.trend_slope(yr.index, yr["era5"])
        res["trend_stn"] = T.trend_slope(yr.index, yr["stn"])
        res["agree"] = bool(np.sign(res["trend_era5"]) == np.sign(res["trend_stn"]))
    else:
        res["trend_era5"] = res["trend_stn"] = np.nan
        res["agree"] = None
    jn = pd.concat([df["tmin"], dabok["TMIN"]], axis=1, keys=["era5", "stn"]).dropna()
    res["tmin_r"] = float(jn.corr().iloc[0, 1]) if len(jn) > 100 else np.nan
    res["tmin_bias"] = float((jn["era5"] - jn["stn"]).mean()) if len(jn) > 100 else np.nan
    res["tmin_days"] = len(jn)
    # Rain: monsoon totals and heavy days, 1950–1970 (city gauge).
    r = pd.concat([df["rain"], city["PRCP"]], axis=1, keys=["era5", "stn"]).dropna()
    r = r[r.index.month.isin([6, 7, 8, 9])]
    g = r.groupby(r.index.year)
    tot = g.sum()[g.size() >= 115]
    res["rain_years"] = len(tot)
    res["rain_r"] = float(tot.corr().iloc[0, 1]) if len(tot) >= 8 else np.nan
    res["rain_ratio"] = float(tot["era5"].mean() / tot["stn"].mean()) if len(tot) else np.nan
    hv = (r >= HEAVY).groupby(r.index.year).sum().loc[tot.index]
    res["heavy_era5"], res["heavy_stn"] = float(hv["era5"].mean()), float(hv["stn"].mean())
    res["pair"] = j
    res["summer_pair"] = yr
    res["rain_pair"] = tot
    return res


# ------------------------------------------------------------------ page

def build():
    df = D.era5()
    Y = yearly(df)
    dabok, city = D.station("dabok"), D.station("city")
    V = validate(df, dabok, city)
    try:
        rec = D.recent()
    except Exception:
        rec = None

    t = {"summer": one_sided_trend(Y["summer_tmax"], +1, "summer"),
         "dtr": one_sided_trend(Y["dtr"], -1, "dtr"),
         "first40": one_sided_trend(Y["first40"], -1, "first40"),
         "hotdays": one_sided_trend(Y["hot_days"], +1, "hotdays"),
         "winter": one_sided_trend(Y["winter_tmin"], +1, "winter"),
         "heavy": one_sided_trend(Y["heavy"], +1, "heavy"),
         "wb": one_sided_trend(Y["wb_max"], +1, "wb")}
    mon = Y["monsoon"]
    early, late = mon.loc[EARLY[0]:EARLY[1]], mon.loc[LATE[0]:]
    spread_ratio, p_spread, _ = T.levene_perm(early.values, late.values, seed=T.seed_for("heat", "spread"))
    tmin_tr = one_sided_trend(Y["tmin"], +1, "tmin")
    tmax_tr = one_sided_trend(Y["tmax"], +1, "tmax")

    fam = {k: t[k]["p"] for k in ("summer", "dtr", "first40", "hotdays", "winter", "heavy", "wb")}
    fam["spread"] = p_spread
    adj = P.holm_family(fam)
    temp_keys = ("summer", "dtr", "first40", "hotdays", "winter", "wb")
    cap = V["agree"] is False                         # pre-registered: station disagrees in sign → at most 'Partly holds'

    def ver(k, effect_ok):
        x = P.verdict(fam[k], adj[k], effect_ok)
        if cap and k in temp_keys and x == "supported":
            x = "mixed"
        return x

    big = lambda k: abs(t[k]["r"]) >= 0.3
    v = {k: ver(k, big(k)) for k in t}
    v["spread"] = ver("spread", spread_ratio >= 1.15)
    # Direction: a significant change the wrong way is not support.
    want = {"summer": +1, "dtr": -1, "first40": -1, "hotdays": +1, "winter": +1, "heavy": +1, "wb": +1}
    for k, d in want.items():
        if np.sign(t[k]["r"]) != d:
            v[k] = "not supported"
    if spread_ratio < 1:
        v["spread"] = "not supported"

    deg = lambda x: f"{x:+.1f} °C"
    s, dt, f4, hd, wi, hv, wb = (t[k] for k in ("summer", "dtr", "first40", "hotdays", "winter", "heavy", "wb"))
    doy = lambda d: (pd.Timestamp("2001-01-01") + pd.Timedelta(days=int(round(d)) - 1)).strftime("%-d %b")
    lead = lambda k: P.LEAD[v[k]] if v[k] != "not supported" else ("No" if np.sign(t.get(k, {"r": 1})["r"]) != want.get(k, 1) else "Not proven")
    meter = lambda k: {"kind": "p", "value": fam[k], "adj": adj[k]}
    era = lambda x: f"{x['y0']}–{x['y0'] + 29} vs {x['y1'] - 29}–{x['y1']}"
    tag = ["udaipur"]
    claims = [
        P.claim("ht-summer", "Udaipur's summers are hotter than they used to be",
                f"{lead('summer')}: April–June afternoons averaged {s['last']:.1f} °C in the last 30 years vs {s['first']:.1f} °C in the first 30 "
                f"({deg(s['last'] - s['first'])}); the trend is {s['slope']:+.2f} °C a decade.",
                f"ERA5 at Udaipur, {s['y0']}–{s['y1']}; rank trend {s['r']:+.2f}, 5-year blocks shuffled, one-sided {P.fmt_p(s['p'])}.",
                v["summer"], "Summer afternoons, year by year", None, meter("summer"), tag, null=s["null"]),
        P.claim("ht-nights", "Nights don't cool down any more (the day–night gap is shrinking)",
                f"{lead('dtr')}: the gap between the day's high and the night's low averaged {dt['last']:.1f} °C in the last 30 years vs {dt['first']:.1f} °C "
                f"({dt['slope']:+.2f} °C a decade). Nights warmed {tmin_tr['slope']:+.2f} °C a decade, afternoons {tmax_tr['slope']:+.2f}.",
                f"Yearly mean of (Tmax − Tmin), {dt['y0']}–{dt['y1']}; rank trend {dt['r']:+.2f}, one-sided {P.fmt_p(dt['p'])}.",
                v["dtr"], "Days and nights: which is warming faster?", None, meter("dtr"), tag, null=dt["null"]),
        P.claim("ht-early", "The heat arrives earlier every year",
                f"{lead('first40')}: the first 40 °C day came on average around {doy(f4['last'])} in the last 30 years vs {doy(f4['first'])} in the first 30 "
                f"({f4['slope']:+.1f} days a decade).",
                f"First day ≥ 40 °C each year ({f4['n']} years that reached 40 °C by June); rank trend {f4['r']:+.2f}, one-sided {P.fmt_p(f4['p'])}.",
                v["first40"], "When does the 40 °C heat arrive?", None, meter("first40"), tag, null=f4["null"]),
        P.claim("ht-hotdays", "Scorching days are more common",
                f"{lead('hotdays')}: April–June days above {Y['hot_thr']:.1f} °C (the hottest 5% in {BASE[0]}–{BASE[1]}) went from {hd['first']:.1f} a year "
                f"to {hd['last']:.1f} a year (first vs last 30 years).",
                f"Rank trend {hd['r']:+.2f}, one-sided {P.fmt_p(hd['p'])}. By construction the baseline averages ~4.6 such days a year.",
                v["hotdays"], "Scorching days per summer", None, meter("hotdays"), tag, null=hd["null"]),
        P.claim("ht-winter", "Udaipur's winters are milder than they used to be",
                f"{lead('winter')}: December–February nights averaged {wi['last']:.1f} °C in the last 30 winters vs {wi['first']:.1f} °C in the first 30 "
                f"({wi['slope']:+.2f} °C a decade).",
                f"Winter mean Tmin, {wi['y0']}–{wi['y1']}; rank trend {wi['r']:+.2f}, one-sided {P.fmt_p(wi['p'])}.",
                v["winter"], "Winter nights", None, meter("winter"), tag, null=wi["null"]),
        P.claim("ht-erratic", "The monsoon has become more erratic",
                f"{P.LEAD[v['spread']] if v['spread'] != 'not supported' else ('No' if spread_ratio < 1 else 'Not proven')}: "
                f"June–September totals swing {spread_ratio:.2f}× as widely in {LATE[0]}–{int(late.index.max())} as in {EARLY[0]}–{EARLY[1]} "
                f"(typical miss from the median: {np.mean(np.abs(late - late.median())):.0f} mm vs {np.mean(np.abs(early - early.median())):.0f} mm).",
                f"Spread compared with a label-shuffle null (Brown–Forsythe), one-sided {P.fmt_p(p_spread)}.",
                v["spread"], "Monsoon totals: steadier or wilder?", None, meter("spread"), tag),
        P.claim("ht-heavy", "Downpours (64.5 mm+ in a day) are more common",
                f"{lead('heavy')}: heavy-rain days per monsoon averaged {hv['last']:.2f} in the last 30 years vs {hv['first']:.2f} in the first 30. "
                f"ERA5 smooths rain over ~30 km, so it sees {V['heavy_era5']:.1f} such days a monsoon where the city gauge saw {V['heavy_stn']:.1f} (1950–70).",
                f"Rank trend {hv['r']:+.2f}, one-sided {P.fmt_p(hv['p'])}.", v["heavy"], "Heavy-rain days", None, meter("heavy"), tag, null=hv["null"]),
        P.claim("ht-humid", "Humid heat (wet-bulb temperature) is rising",
                f"{lead('wb')}: the year's highest wet-bulb temperature averaged {wb['last']:.1f} °C in the last 30 years vs {wb['first']:.1f} °C "
                f"({wb['slope']:+.2f} °C a decade). Above ~31 °C the body struggles to cool itself by sweating.",
                f"Yearly maximum of daily wet-bulb temperature, {wb['y0']}–{wb['y1']}; rank trend {wb['r']:+.2f}, one-sided {P.fmt_p(wb['p'])}.",
                v["wb"], "Humid heat", None, meter("wb"), tag, null=wb["null"]),
        P.claim("ht-lakes", "A good monsoon fills Pichola and Fateh Sagar",
                "Can't tell for Pichola: it isn't in the satellite water series, and lake levels aren't published as open data. Fateh Sagar's water area "
                "is tested against the monsoon on the Udaipur's Lakes page.",
                "Rajasthan Water Resources Department and India-WRIS dashboards checked; no scriptable level series. JRC Global Surface Water covers "
                "Fateh Sagar, Udai Sagar, Jaisamand and Rajsamand, not Pichola.", "descriptive", None, None, None, tag),
    ]

    # ---------------- panels
    panels = []
    last_full = int(s["y1"])
    if rec is not None and len(rec):
        clim = df[(df.index.year >= 1991) & (df.index.year <= 2020)]
        doy_mean = clim.groupby(clim.index.dayofyear)[["tmax", "tmin"]].mean()
        today = pd.Timestamp.utcnow().tz_localize(None).normalize()
        past = rec[rec.index < today].tail(30)
        fut = rec[rec.index >= today]
        anom_max = float((past["tmax"].values - doy_mean.loc[past.index.dayofyear, "tmax"].values).mean())
        anom_min = float((past["tmin"].values - doy_mean.loc[past.index.dayofyear, "tmin"].values).mean())
        fut_anom = float((fut["tmax"].values - doy_mean.loc[fut.index.dayofyear, "tmax"].values).mean()) if len(fut) else np.nan
        tiles = [{"value": deg(anom_max), "label": f"Afternoons, last 30 days, vs the 1991–2020 average for these dates"},
                 {"value": deg(anom_min), "label": "Nights, last 30 days, vs the 1991–2020 average"},
                 {"value": f"{fut['tmax'].max():.0f} °C" if len(fut) else "–", "label": f"Hottest afternoon forecast in the next 7 days ({fut_anom:+.1f} °C vs normal)"},
                 {"value": f"{int((s['series'] >= s['series'].iloc[-1]).sum())} of {s['n']}", "label": f"Rank of {last_full}'s summer among all summers since {s['y0']} (1 = hottest)"}]
        panels.append(P.current(P.tiles("Udaipur's weather now", "Recent days and the forecast come from Open-Meteo's weather models; the history below is ERA5.", tiles, wide=True)))
    ss = s["series"]
    roll = ss.rolling(10, center=True, min_periods=6).mean()
    panels.append(P.key(P.chart(
        "Summer afternoons, year by year",
        "Average April–June daily high at Udaipur. The line is a 10-year running mean. ERA5 reanalysis, checked against the Dabok airport thermometer (see Method).",
        [P.bars(P.xs(ss.index), P.ys(ss.values), "April–June high", "--accent@0.55", hover="%{x}: %{y:.1f} °C<extra></extra>"),
         P.series_line(roll, "10-year mean", "--accent", width=2.4)],
        {"yaxis": {"title": {"text": "°C"}, "range": [float(ss.min()) - 1, float(ss.max()) + 0.5]}}, wide=True)))
    an = lambda x: x - x.loc[BASE[0]:BASE[1]].mean()
    panels.append(P.key(P.chart(
        "Days and nights: which is warming faster?",
        f"Yearly mean daily high and low, as the change from their {BASE[0]}–{BASE[1]} averages (10-year running means). If nights warm faster, the blue line climbs above the orange.",
        [P.series_line(an(Y["tmin"]).rolling(10, center=True, min_periods=6).mean(), "Nights (Tmin)", "--accent", width=2.4),
         P.series_line(an(Y["tmax"]).rolling(10, center=True, min_periods=6).mean(), "Afternoons (Tmax)", "--accent-2", width=2.4)],
        {"yaxis": {"title": {"text": f"°C vs {BASE[0]}–{BASE[1]}"}}}, [P.hline(0, "--line", "solid")])))
    f = Y["first40"].dropna()
    panels.append(P.key(P.chart(
        "When does the 40 °C heat arrive?",
        "Day of the year Udaipur first reached 40 °C (lower = earlier). Years that never reached 40 °C by June are left out.",
        [P.points(P.xs(f.index), P.ys(f.values), "First 40 °C day", "--accent", size=7,
                  hover="%{x}: day %{y}<extra></extra>"),
         P.series_line(f.rolling(10, center=True, min_periods=6).mean(), "10-year mean", "--accent-2", width=2)],
        {"yaxis": {"autorange": "reversed", "title": {"text": "day of year (earlier is higher)"},
                   "tickvals": [75, 91, 105, 121, 135, 152], "ticktext": ["16 Mar", "1 Apr", "15 Apr", "1 May", "15 May", "1 Jun"]}})))
    h = Y["hot_days"]
    panels.append(P.key(P.chart(
        "Scorching days per summer",
        f"April–June days above {Y['hot_thr']:.1f} °C, the hottest 5% of days in {BASE[0]}–{BASE[1]}.",
        [P.bars(P.xs(h.index), P.ys(h.values), "Days", "--accent-2", hover="%{x}: %{y:.0f} days<extra></extra>")],
        {"showlegend": False})))
    w = Y["winter_tmin"]
    panels.append(P.key(P.chart(
        "Winter nights",
        "Average December–February night-time low, labelled by the January year, with a 10-year running mean.",
        [P.points(P.xs(w.index), P.ys(w.values), "Winter nights", "--accent", size=6, hover="%{x}: %{y:.1f} °C<extra></extra>"),
         P.series_line(w.rolling(10, center=True, min_periods=6).mean(), "10-year mean", "--accent", width=2.2)], {"yaxis": {"title": {"text": "°C"}}})))
    panels.append(P.key(P.chart(
        "Monsoon totals: steadier or wilder?",
        f"June–September rain each year. Grey bands mark the middle half of each era ({EARLY[0]}–{EARLY[1]} and {LATE[0]} on); a wider band means more erratic monsoons.",
        [P.bars(P.xs(mon.index), P.ys(mon.values), "Monsoon rain", "--accent", hover="%{x}: %{y:.0f} mm<extra></extra>")],
        {"showlegend": False, "yaxis": {"title": {"text": "mm"}}},
        [{"type": "rect", "xref": "x", "yref": "y", "x0": EARLY[0] - 0.5, "x1": EARLY[1] + 0.5, "y0": float(early.quantile(0.25)), "y1": float(early.quantile(0.75)),
          "fillcolor": "--muted@0.18", "line": {"width": 0}, "layer": "below"},
         {"type": "rect", "xref": "x", "yref": "y", "x0": LATE[0] - 0.5, "x1": float(late.index.max()) + 0.5, "y0": float(late.quantile(0.25)), "y1": float(late.quantile(0.75)),
          "fillcolor": "--muted@0.18", "line": {"width": 0}, "layer": "below"}], wide=True)))
    hv_s = Y["heavy"]
    panels.append(P.key(P.chart(
        "Heavy-rain days",
        f"Monsoon days with {HEAVY} mm or more (IMD's 'heavy rain'). ERA5 averages rain over a ~30 km square, so it undercounts downpours that hit one neighbourhood.",
        [P.bars(P.xs(hv_s.index), P.ys(hv_s.values), "Heavy-rain days", "--c4", hover="%{x}: %{y:.0f}<extra></extra>")], {"showlegend": False})))
    wbs = Y["wb_max"]
    panels.append(P.key(P.chart(
        "Humid heat",
        "The year's highest daily wet-bulb temperature, which combines heat and humidity (sweat stops cooling the body near 31–35 °C).",
        [P.points(P.xs(wbs.index), P.ys(wbs.values), "Yearly max wet-bulb", "--c3", size=6, hover="%{x}: %{y:.1f} °C<extra></extra>"),
         P.series_line(wbs.rolling(10, center=True, min_periods=6).mean(), "10-year mean", "--c3", width=2.2)], {"yaxis": {"title": {"text": "°C"}}})))
    # Month-by-month change
    a0 = df[(df.index.year >= BASE[0]) & (df.index.year <= BASE[1])]
    a1 = df[(df.index.year >= last_full - 29) & (df.index.year <= last_full)]
    dmax = a1.groupby(a1.index.month)["tmax"].mean() - a0.groupby(a0.index.month)["tmax"].mean()
    dmin = a1.groupby(a1.index.month)["tmin"].mean() - a0.groupby(a0.index.month)["tmin"].mean()
    panels.append(P.support(P.chart(
        "Which months have warmed most?",
        f"Average change from {BASE[0]}–{BASE[1]} to {last_full - 29}–{last_full}, by month.",
        [P.bars(MONTHS, P.ys(dmax.values), "Afternoons", "--accent-2", hover="%{x}: %{y:+.2f} °C<extra></extra>"),
         P.bars(MONTHS, P.ys(dmin.values), "Nights", "--accent", hover="%{x}: %{y:+.2f} °C<extra></extra>")],
        {"yaxis": {"title": {"text": "°C"}}}, [P.hline(0, "--line", "solid")], wide=True)))

    # ---- Method: validation and tests
    sp = V["summer_pair"]
    rp = V["rain_pair"]
    agree_txt = ("agree in direction" if V["agree"] else "disagree in direction, so temperature verdicts are capped at 'Partly holds'" if V["agree"] is False
                 else "cover too few complete years to compare trends")
    panels.append(P.method(P.chart(
        "Checking ERA5 against Udaipur's thermometer",
        f"April–June average daily high in years the Dabok airport station reported 80%+ of days. Daily highs correlate {V['tmax_r']:.2f} over {V['tmax_days']:,} days; "
        f"ERA5 runs {V['tmax_bias']:+.1f} °C vs the station. The two trends over these years "
        f"({V['trend_era5']:+.2f} vs {V['trend_stn']:+.2f} °C a decade) {agree_txt}.",
        [P.line(P.xs(sp.index), P.ys(sp["stn"].values), "Dabok station", "--accent-2", mode="lines+markers", marker={"size": 6}),
         P.line(P.xs(sp.index), P.ys(sp["era5"].values), "ERA5", "--accent", mode="lines+markers", marker={"size": 6})],
        {"yaxis": {"title": {"text": "°C"}}})))
    panels.append(P.method(P.chart(
        "Checking ERA5 rain against the city rain gauge",
        f"June–September totals, {int(rp.index.min()) if len(rp) else ''}–{int(rp.index.max()) if len(rp) else ''}: correlation {V['rain_r']:.2f}; "
        f"ERA5 gives {V['rain_ratio']:.0%} of the gauge's rain on average.",
        [P.points(P.ys(rp["stn"].values), P.ys(rp["era5"].values), "Monsoon", "--accent", size=8, text=[str(y) for y in rp.index],
                  hover="%{text}: gauge %{x:.0f} mm, ERA5 %{y:.0f} mm<extra></extra>")],
        {"xaxis": {"title": {"text": "city rain gauge, mm"}}, "yaxis": {"title": {"text": "ERA5, mm"}}, "showlegend": False})))
    names = {"summer": "Hotter summers", "dtr": "Day–night gap shrinking", "first40": "Heat arrives earlier", "hotdays": "More scorching days",
             "winter": "Milder winters", "heavy": "More downpours", "wb": "Rising humid heat", "spread": "More erratic monsoon"}
    panels.append(P.tests_table(names, fam, adj, v))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Data:</b> ERA5 reanalysis for the ~30 km square around Udaipur, pinned to the ERA5 model so the record never switches source. A reanalysis blends
weather observations with a physics model; it is consistent over time but smooths local extremes and can't see the city's own heat island.</li>
<li><b>Check against real instruments:</b> NOAA GHCN-Daily records from the Dabok airport station (daily highs since 2004, lows since 2016) and the old city rain gauge
(daily rain 1901–1970). Values flagged by NOAA's quality checks are dropped. Written down before the analysis: if ERA5's and the station's summer trends disagree in direction,
no temperature claim can be better than 'Partly holds'.</li>
<li><b>Trends:</b> rank correlation of each yearly series with time. Neighbouring years are alike, so the null shuffles whole 5-year blocks. Every test is one-sided in the
direction the saying claims; a change the other way counts as "No".</li>
<li><b>Erratic monsoon:</b> the spread of yearly totals (mean absolute distance from the median) in {LATE[0]} on vs {EARLY[0]}–{EARLY[1]}, against shuffled years.</li>
<li>Holm correction across {len(fam)} tests; 'Holds up' also needs a trend of at least ±0.3 (or a 15% wider spread). The hypotheses and these rules were fixed in
<code>research/PREREGISTRATION.md</code> before the data were analysed.</li></ul>""", wide=True)))

    holds = [c for c in claims if c["verdict"] == "supported"]
    phrase = {"summer": "summer afternoons are hotter", "dtr": "nights are warming faster than afternoons", "first40": "the 40 °C heat comes earlier",
              "hotdays": "scorching days are more common", "winter": "winters are milder", "heavy": "downpours are more common",
              "wb": "humid heat is rising", "spread": "the monsoon is more erratic"}
    held = [phrase[k] for k in phrase if v[k] == "supported"]
    n_test = len(claims) - 1
    takeaway = (f"{len(held)} of {n_test} weather sayings hold up" + (": " + ", ".join(held[:-1]) + (" and " if len(held) > 1 else "") + held[-1] if held else "") + ". ")
    if v["summer"] == "supported":
        takeaway += f"Summer afternoons have warmed {deg(s['last'] - s['first'])} between the first and last 30 years of the record."
    else:
        takeaway += (f"The one people mention most, hotter summer afternoons, isn't proven: April–June highs moved only {deg(s['last'] - s['first'])} "
                     f"between the first and last 30 years.")
    evidence = (f"{len(df):,} days of ERA5 weather, {s['y0']}–{s['y1']}, checked against the Dabok airport thermometer (daily highs correlate {V['tmax_r']:.2f}). "
                f"{len(fam)} tests, Holm-corrected; hypotheses fixed before analysis.")
    local_html = (f"<ul><li><b>Summers:</b> the average April–June afternoon is now {s['last']:.1f} °C, up from {s['first']:.1f} °C in {s['y0']}–{s['y0'] + 29}.</li>"
                  f"<li><b>Nights:</b> warming {tmin_tr['slope']:+.2f} °C a decade vs afternoons {tmax_tr['slope']:+.2f} — "
                  + ("nights really are catching up." if v["dtr"] in ("supported", "mixed") else "the day–night gap hasn't measurably shrunk.") + "</li>"
                  f"<li><b>The first 40 °C day</b> now comes around {doy(f4['last'])} on average (it was {doy(f4['first'])}).</li>"
                  f"<li><b>Lakes:</b> satellite water areas for Fateh Sagar, Udai Sagar, Jaisamand and Rajsamand are on the "
                  f"<a href='dashboard.html?id=lakes'>Udaipur's Lakes</a> page; Pichola isn't in that series.</li></ul>")
    story = P.story("Every Udaipur grandparent says the summers were gentler when they were young, the nights cooler and the monsoon more dependable. "
                    "Do 75 years of weather records agree?", local_html,
                    f"Udaipur's summers: {deg(s['last'] - s['first'])} since the 1950s–70s; {len(holds)} of {len(claims) - 1} weather sayings hold up.")
    now = [P.now_item(f"Udaipur summer {last_full}", f"{ss.iloc[-1]:.1f} °C", f"April–June average high; #{int((ss >= ss.iloc[-1]).sum())} hottest of {s['n']} since {s['y0']}.",
                      "high", place="udaipur")]
    if rec is not None and len(rec):
        now.append(P.now_item("Udaipur, last 30 days", deg(anom_max), "Afternoons vs the 1991–2020 average for these dates (weather-model analysis).", "medium", place="udaipur"))
    return {"title": "Is Udaipur Getting Hotter?", "question": "Which of the things people say about Udaipur's weather hold up?", "story": story,
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://open-meteo.com/en/docs/historical-weather-api'>ERA5 reanalysis via Open-Meteo</a>; "
                       "<a href='https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily'>NOAA GHCN-Daily</a> (Udaipur Dabok, Udaipur city).",
            "gaps": "ERA5 is a ~30 km reanalysis, not a city thermometer: it misses the urban heat island and smooths downpours. The Dabok station has long gaps (lows only since 2016). "
                    "Lake water areas (not levels) are on the Udaipur's Lakes page; Pichola isn't covered.",
            "panels": panels, "claims": claims, "now": now}
