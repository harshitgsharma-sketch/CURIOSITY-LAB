"""Dashboard · The Body's Calendar: which birth and flu rhythms are real? US births by day + WHO FluNet."""
import io

import numpy as np
import pandas as pd

from shared import page as P
from shared import sources as S
from shared import stats as T

BIRTHS = {"CDC 1994–2003": "https://raw.githubusercontent.com/fivethirtyeight/data/master/births/US_births_1994-2003_CDC_NCHS.csv",
          "SSA 2000–2014": "https://raw.githubusercontent.com/fivethirtyeight/data/master/births/US_births_2000-2014_SSA.csv"}
FLUNET = "https://xmart-api-public.who.int/FLUMART/VIW_FNT?$format=csv&$filter=ISO_YEAR%20ge%202012"
TEMPERATE = {"USA": ("United States", "N"), "GBR": ("United Kingdom", "N"), "CAN": ("Canada", "N"),
             "AUS": ("Australia", "S"), "ZAF": ("South Africa", "S"), "CHL": ("Chile", "S")}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DISRUPTED = {2020, 2021}  # COVID years: excluded from flu timing tests (tested separately)


# ------------------------------------------------------------------ data

def births():
    parts = []
    for name, url in BIRTHS.items():
        df = pd.read_csv(io.BytesIO(S.get(url, "births_" + url.rsplit("/", 1)[1], max_age=180 * S.DAY)))
        df["date"] = pd.to_datetime(dict(year=df["year"], month=df["month"], day=df["date_of_month"]))
        parts.append(df.set_index("date")["births"].rename(name))
    cdc, ssa = parts
    s = pd.concat([cdc[cdc.index.year < 2000], ssa]).sort_index().astype(float)
    S.log("US births by day (CDC/SSA via FiveThirtyEight)", s.index[-1])
    return s


def flunet():
    df = pd.read_csv(io.BytesIO(S.get(FLUNET, "flunet_2012on.csv", max_age=7 * S.DAY, timeout=300)), low_memory=False)
    df["week"] = pd.to_datetime(df["ISO_WEEKSTARTDATE"])
    g = df.groupby(["COUNTRY_CODE", "week"])[["INF_ALL", "SPEC_PROCESSED_NB"]].sum(min_count=1).reset_index()
    g = g[(g["SPEC_PROCESSED_NB"] >= 20)]
    g["pos"] = g["INF_ALL"].fillna(0) / g["SPEC_PROCESSED_NB"]
    S.log("WHO FluNet", g["week"].max())
    return g


# ------------------------------------------------------------------ tests

SKIP = set()  # holiday and special dates never used as reference days


def same_weekday_ratio(s, days):
    """log(births on day ÷ mean of the same weekday one and two weeks either side), skipping reference
    days that are themselves holidays or special days (they would inflate the 'usual' level)."""
    out = []
    for d in days:
        ref = []
        for sign in (-1, 1):
            k = 7
            while len([r for r in ref if (r - d).days * sign > 0]) < 2 and k <= 35:
                r = d + pd.Timedelta(days=sign * k)
                if r not in SKIP:
                    ref.append(r)
                k += 7
        if d in s.index and all(r in s.index for r in ref):
            out.append((d, float(np.log(s[d] / np.mean([s[r] for r in ref])))))
    return pd.Series(dict(out))


def day_test(s, days, side="less"):
    r = same_weekday_ratio(s, days)
    k = int((r < 0).sum()) if side == "less" else int((r > 0).sum())
    return {"r": r, "k": k, "n": len(r), "effect": float(np.exp(r.median()) - 1), "p": T.binom_p(k, len(r), alternative="greater")}


def holidays(years):
    out = {}
    for y in years:
        nov = pd.date_range(f"{y}-11-01", f"{y}-11-30")
        sep = pd.date_range(f"{y}-09-01", f"{y}-09-30")
        may = pd.date_range(f"{y}-05-01", f"{y}-05-31")
        out.update({pd.Timestamp(y, 1, 1): "New Year's Day", pd.Timestamp(y, 7, 4): "Independence Day",
                    pd.Timestamp(y, 12, 24): "Christmas Eve", pd.Timestamp(y, 12, 25): "Christmas Day",
                    nov[nov.dayofweek == 3][3]: "Thanksgiving", sep[sep.dayofweek == 0][0]: "Labor Day",
                    may[may.dayofweek == 0][-1]: "Memorial Day"})
    return out


def weekend(s):
    s = s[s.index >= s.index[s.index.dayofweek == 0][0]]
    wk = pd.DataFrame({"v": s.values, "week": np.arange(len(s)) // 7, "dow": s.index.dayofweek})
    wk = wk[wk.groupby("week")["v"].transform("size") == 7]
    g = wk[wk["dow"] >= 5].groupby("week")["v"].mean() / wk[wk["dow"] < 5].groupby("week")["v"].mean() - 1
    k = int((g < 0).sum())
    return {"median": float(g.median()), "k": k, "n": len(g), "p": T.binom_p(k, len(g), alternative="greater"),
            "dow": s.groupby(s.index.dayofweek).mean() / s.mean()}


def month_peak(s, month=9):
    m = s.groupby([s.index.year, s.index.month]).mean().unstack()
    rel = m.div(m.mean(axis=1), axis=0)
    top = rel.idxmax(axis=1)
    k = int((top == month).sum())
    return {"rel": rel, "top": top, "k": k, "n": len(top), "p": T.binom_p(k, len(top), 1 / 12, alternative="greater"),
            "effect": float(rel[month].mean() - 1), "top_month": int(top.mode()[0])}


def season_peaks(g, code, hemi):
    """Peak week of each flu season: NH seasons run Jul–Jun (labelled by start year), SH/tropics by calendar year."""
    d = g[g["COUNTRY_CODE"] == code].set_index("week")["pos"].sort_index()
    if d.empty:
        return pd.DataFrame()
    season = d.index.year - (d.index.month < 7) if hemi == "N" else d.index.year
    rows = []
    for y, x in d.groupby(season):
        if len(x) < 30 or y in DISRUPTED or (hemi == "N" and y + 1 in DISRUPTED and y + 1 == 2021):
            continue
        pk = x.idxmax()
        doy = pk.dayofyear
        rows.append({"season": int(y), "peak": pk, "doy": doy, "pos": float(x.max())})
    return pd.DataFrame(rows)


def covid_test(g):
    """Was the 2020-04 to 2021-03 flu year the lowest of the last six in each country?
    If years were exchangeable, each would be lowest 1 time in 6."""
    g = g.copy()
    g["fy"] = g["week"].dt.year - (g["week"].dt.month < 4)
    m = g[g["fy"].between(2015, 2020)].groupby(["COUNTRY_CODE", "fy"])["pos"].mean().unstack()
    m = m.dropna()
    lowest = (m.idxmin(axis=1) == 2020)
    k, n = int(lowest.sum()), len(m)
    drop = float((m[2020] / m[[2015, 2016, 2017, 2018, 2019]].mean(axis=1)).median())
    return {"k": k, "n": n, "p": T.binom_p(k, n, 1 / 6, alternative="greater"), "drop": drop, "table": m}


def angle(doy):
    return 2 * np.pi * (np.asarray(doy, float) - 1) / 365.25


# ------------------------------------------------------------------ page

def build():
    b = births()
    g = flunet()
    years = range(b.index.year.min(), b.index.year.max() + 1)

    f13 = day_test(b, [d for d in b.index if d.day == 13 and d.dayofweek == 4])
    other13 = day_test(b, [d for d in b.index if d.day == 13 and d.dayofweek != 4])
    hol = holidays(years)
    SKIP.clear()
    SKIP.update(hol)
    SKIP.update(d for d in b.index if d.day == 13 or (d.month, d.day) in ((10, 31), (2, 14), (12, 31), (1, 2), (12, 26)))
    hd = day_test(b, list(hol))
    by_hol = hd["r"].groupby([hol[d] for d in hd["r"].index]).median().sort_values()
    we = weekend(b)
    sep = month_peak(b, 9)
    hall = day_test(b, [pd.Timestamp(y, 10, 31) for y in years])
    val = day_test(b, [pd.Timestamp(y, 2, 14) for y in years], side="more")

    peaks = {}
    for code, (name, hemi) in TEMPERATE.items():
        pk = season_peaks(g, code, hemi)
        if len(pk):
            peaks[code] = pk
    ang = np.concatenate([angle(p["doy"]) + (np.pi if TEMPERATE[c][1] == "S" else 0) for c, p in peaks.items()])
    R, mu, p_temp = T.rayleigh(ang)
    winter_share = float(np.mean(np.cos(ang - angle(15)) > 0))  # within ±3 months of mid-January (NH-equivalent)
    ind = season_peaks(g, "IND", "T")
    Ri, mui, p_ind = T.rayleigh(angle(ind["doy"])) if len(ind) else (np.nan, np.nan, np.nan)
    ind_month = (pd.Timestamp("2021-01-01") + pd.Timedelta(days=float(mui / (2 * np.pi) * 365.25))).month if np.isfinite(mui) else None
    ind_monsoon = ind_month in (6, 7, 8, 9) if ind_month else False
    cov = covid_test(g)

    fam = {"f13": f13["p"], "holidays": hd["p"], "weekend": we["p"], "september": sep["p"], "halloween": hall["p"], "valentine": val["p"],
           "flu-temperate": p_temp, "flu-india": p_ind, "covid": cov["p"]}
    adj = P.holm_family(fam)
    v = {"f13": P.verdict(f13["p"], adj["f13"], f13["effect"] <= -0.02),
         "holidays": P.verdict(hd["p"], adj["holidays"], hd["effect"] <= -0.05),
         "weekend": P.verdict(we["p"], adj["weekend"], we["median"] <= -0.05),
         "september": P.verdict(sep["p"], adj["september"], sep["k"] >= sep["n"] / 2),
         "halloween": P.verdict(hall["p"], adj["halloween"], hall["effect"] <= -0.02),
         "valentine": P.verdict(val["p"], adj["valentine"], val["effect"] >= 0.02),
         "flu-temperate": P.verdict(p_temp, adj["flu-temperate"], R >= 0.5 and winter_share >= 0.8),
         "flu-india": P.verdict(p_ind, adj["flu-india"], ind_monsoon and Ri >= 0.4) if np.isfinite(p_ind) else "descriptive",
         "covid": P.verdict(cov["p"], adj["covid"], cov["drop"] <= 0.7)}

    pct = lambda x: f"{x:+.1%}"
    yr = f"{b.index.year.min()}–{b.index.year.max()}"
    claims = [
        P.claim("bc-weekend", "Fewer babies are born at weekends",
                f"{P.LEAD[v['weekend']]}: weekend days see {P.pct(-we['median'])} fewer births than weekdays — planned inductions and caesareans avoid weekends.",
                f"Weekend lower in {we['k']:,} of {we['n']:,} weeks, US {yr} ({P.fmt_p(we['p'])}).", v["weekend"], "Births by day of the week", None,
                {"kind": "p", "value": we["p"], "adj": adj["weekend"]}),
        P.claim("bc-holidays", "Fewer babies are born on holidays",
                f"{P.LEAD[v['holidays']]}: holidays have {P.pct(-hd['effect'])} fewer births than the same weekday a week or two either side (median).",
                f"Lower in {hd['k']} of {hd['n']} holiday dates ({P.fmt_p(hd['p'])}).", v["holidays"], "Holidays and special days", None,
                {"kind": "p", "value": hd["p"], "adj": adj["holidays"]}),
        P.claim("bc-f13", "Fewer babies are born on Friday the 13th",
                f"{P.LEAD[v['f13']]}: {P.pct(abs(f13['effect']), 1)} {'fewer' if f13['effect'] < 0 else 'more'} births than on other Fridays nearby (median); other 13ths: {pct(other13['effect'])}.",
                f"Lower on {f13['k']} of {f13['n']} Friday-the-13ths ({P.fmt_p(f13['p'])}).", v["f13"], "Holidays and special days", None,
                {"kind": "p", "value": f13["p"], "adj": adj["f13"]}),
        P.claim("bc-halloween", "Fewer babies are born on Halloween",
                f"{P.LEAD[v['halloween']]}: {P.pct(abs(hall['effect']), 1)} {'fewer' if hall['effect'] < 0 else 'more'} births on 31 October than on the same weekday nearby.",
                f"Lower in {hall['k']} of {hall['n']} years ({P.fmt_p(hall['p'])}).", v["halloween"], "Holidays and special days", None,
                {"kind": "p", "value": hall["p"], "adj": adj["halloween"]}),
        P.claim("bc-valentine", "More babies are born on Valentine's Day",
                f"{P.LEAD[v['valentine']]}: {P.pct(abs(val['effect']), 1)} {'more' if val['effect'] > 0 else 'fewer'} births on 14 February than on the same weekday nearby.",
                f"Higher in {val['k']} of {val['n']} years ({P.fmt_p(val['p'])}).", v["valentine"], "Holidays and special days", None,
                {"kind": "p", "value": val["p"], "adj": adj["valentine"]}),
        P.claim("bc-september", "September is the busiest month for births",
                f"{P.LEAD[v['september']]}: September is the top month in {sep['k']} of {sep['n']} years ({P.pct(sep['effect'], 1)} above an average month); "
                f"the most common top month is {MONTHS[sep['top_month'] - 1]}.",
                f"Against a 1-in-12 chance per year ({P.fmt_p(sep['p'])}).", v["september"], "Births by month", None,
                {"kind": "p", "value": sep["p"], "adj": adj["september"]}),
        P.claim("bc-flu-winter", "Flu peaks in winter, at the same time every year",
                f"{P.LEAD[v['flu-temperate']]}: in temperate countries {P.pct(winter_share)} of season peaks fall in the three months either side of midwinter; "
                f"bunching R = {R:.2f} (0 = random dates, 1 = same week every year).",
                f"{len(ang)} season peaks in {len(peaks)} countries (southern hemisphere shifted by six months; 2020–21 left out); Rayleigh {P.fmt_p(p_temp)}.",
                v["flu-temperate"], "When does flu peak?", None, {"kind": "p", "value": p_temp, "adj": adj["flu-temperate"]}),
        P.claim("bc-flu-india", "In India, flu peaks in the monsoon",
                (f"{P.LEAD[v['flu-india']]}: India's yearly flu peaks {'bunch' if p_ind < 0.05 else 'are spread across the year'} (bunching R = {Ri:.2f}); their average falls around {MONTHS[ind_month - 1]}."
                 if ind_month else "Too little Indian data to test."),
                f"{len(ind)} yearly peaks from FluNet test positivity; Rayleigh {P.fmt_p(p_ind)}.", v["flu-india"], "When does flu peak?", "India",
                {"kind": "p", "value": p_ind, "adj": adj["flu-india"]} if np.isfinite(p_ind) else None),
        P.claim("bc-covid", "COVID measures wiped out flu in 2020–21",
                f"{P.LEAD[v['covid']]}: April 2020–March 2021 was the lowest flu year of six in {cov['k']} of {cov['n']} countries; "
                f"typical positivity fell to {P.pct(cov['drop'])} of the 2015–19 average.",
                f"Each year would be lowest 1 time in 6 by chance ({P.fmt_p(cov['p'])}).", v["covid"], "The year flu vanished", None,
                {"kind": "p", "value": cov["p"], "adj": adj["covid"]}),
    ]

    # ------------------------------------------------------------ panels
    panels = []
    ig = g[(g["COUNTRY_CODE"] == "IND") & ~g["week"].dt.year.isin(DISRUPTED)]
    in_month = ig.groupby(ig["week"].dt.month)["pos"].median().reindex(range(1, 13))
    us_ = g[(g["COUNTRY_CODE"] == "USA") & ~g["week"].dt.year.isin(DISRUPTED)]
    us_month = us_.groupby(us_["week"].dt.month)["pos"].median().reindex(range(1, 13))
    top2 = [MONTHS[m - 1] for m in in_month.sort_values(ascending=False).index[:2]]
    panels.append(P.local(P.chart(
        "India's flu year",
        "Typical share of flu tests that come back positive, by month: India (WHO FluNet, national) against the United States. "
        "The US has one sharp winter season; India's flu is spread out, with a monsoon rise and a winter rise. Rajasthan-level data aren't published.",
        [P.line(MONTHS, P.ys(in_month.values), "India", "--accent-2", mode="lines+markers", marker={"size": 6}),
         P.line(MONTHS, P.ys(us_month.values), "United States", "--muted", dash="dot", mode="lines+markers", marker={"size": 5})],
        {"yaxis": {"tickformat": ".0%", "title": {"text": "tests positive"}}}, wide=True)))
    latest = {}
    for code in ("IND", "USA", "GBR", "AUS"):
        d = g[g["COUNTRY_CODE"] == code].set_index("week")["pos"].sort_index()
        if len(d):
            wk = d.index[-1]
            hist = d[(d.index.isocalendar().week == wk.isocalendar()[1]) & (d.index.year < wk.year) & ~d.index.year.isin(DISRUPTED)]
            latest[code] = (wk, d.iloc[-1], hist.median() if len(hist) else np.nan)
    names = {"IND": "India", "USA": "United States", "GBR": "United Kingdom", "AUS": "Australia"}
    tiles = [{"value": P.pct(x[1]), "label": f"{names[c]}: flu test positivity, week of {x[0]:%d %b %Y} (usual for this week {P.pct(x[2])})"}
             for c, x in latest.items()]
    panels.append(P.current(P.tiles("Latest flu readings", "Share of respiratory samples testing positive for influenza (WHO FluNet). Births data end in 2014.", tiles, wide=True)))

    dow = we["dow"]
    panels.append(P.key(P.chart(
        "Births by day of the week",
        f"Average US births per day by weekday, relative to the average day ({yr}).",
        [P.bars(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], P.ys(dow.values - 1), "vs average day", ["--accent"] * 5 + ["--accent-2"] * 2,
                hover="%{x}: %{y:+.1%}<extra></extra>")],
        {"yaxis": {"tickformat": "+.0%"}, "showlegend": False}, [P.hline(0, "--line", "solid")])))
    special = pd.concat([by_hol, pd.Series({"Friday the 13th": f13["r"].median(), "Other 13ths": other13["r"].median(),
                                            "Halloween": hall["r"].median(), "Valentine's Day": val["r"].median()})]).sort_values()
    panels.append(P.key(P.chart(
        "Holidays and special days",
        "Births on the day ÷ the same weekday one and two weeks either side (median across years). Comparing with the same weekday removes the weekend effect.",
        [P.bars(list(special.index), P.ys(np.exp(special.values) - 1), "vs same weekday nearby",
                ["--accent-2" if x < 0 else "--accent" for x in special.values], horizontal=True, hover="%{y}: %{x:+.1%}<extra></extra>")],
        {"xaxis": {"tickformat": "+.0%"}, "showlegend": False, "margin": {"l": 130}}, [P.vline(0, "--line", "solid")], height=380)))
    rel = sep["rel"]
    panels.append(P.key(P.chart(
        "Births by month",
        "Average births per day in each month relative to that year's average; dots are single years. A real 'September peak' would put September on top most years.",
        [P.points([MONTHS[m - 1] for m in rel.columns for _ in rel.index], P.ys(np.concatenate([rel[m].values - 1 for m in rel.columns])), "Year", "--muted@0.6", size=5),
         P.bars(MONTHS, P.ys(rel.mean().values - 1), "Average", "--accent@0.6", hover="%{x}: %{y:+.1%}<extra></extra>")],
        {"yaxis": {"tickformat": "+.0%"}, "showlegend": False}, [P.hline(0, "--line", "solid")])))
    doy = b.groupby([b.index.month, b.index.day]).mean()
    z = np.full((12, 31), np.nan)
    for (m, dday), val_ in doy.items():
        z[m - 1, dday - 1] = val_ / doy.mean() - 1
    panels.append(P.support(P.chart(
        "Every day of the year",
        "Average births on each calendar date relative to the average day: orange = fewer births, blue = more. Christmas, New Year, 4 July and the "
        "late-November Thanksgiving week stand out in orange; summer and early autumn run blue.",
        [{"type": "heatmap", "z": [[None if not np.isfinite(x) else round(float(x), 4) for x in row] for row in z], "x": list(range(1, 32)), "y": MONTHS,
          "colorscale": [[0, "--accent-2"], [0.5, "--card"], [1, "--accent"]], "zmid": 0, "zmin": -0.25, "zmax": 0.25,
          "hovertemplate": "%{y} %{x}: %{z:+.1%}<extra></extra>", "colorbar": {"tickformat": "+.0%", "thickness": 10}}],
        {"yaxis": {"autorange": "reversed"}, "xaxis": {"dtick": 5}}, wide=True, height=360)))

    traces = []
    for i, (c, pk) in enumerate(peaks.items()):
        traces.append(P.points(P.ys(pk["doy"]), [TEMPERATE[c][0]] * len(pk), TEMPERATE[c][0], P.SERIES_COLORS[i % 6], size=9,
                               hover="%{y} " + "season peak: day %{x}<extra></extra>"))
    if len(ind):
        traces.append(P.points(P.ys(ind["doy"]), ["India"] * len(ind), "India", "--c5", size=9, hover="India peak: day %{x}<extra></extra>"))
    month_ticks = [pd.Timestamp(2021, m, 1).dayofyear for m in range(1, 13)]
    panels.append(P.key(P.chart(
        "When does flu peak?",
        "Each dot is one season's peak week (highest share of positive flu tests), by day of the year. Northern seasons cluster in Dec–Feb, southern in Jun–Aug; "
        "India's peaks are shown separately. 2020–21 left out.",
        traces, {"xaxis": {"tickvals": month_ticks, "ticktext": MONTHS, "range": [1, 366]}, "showlegend": False, "margin": {"l": 110}}, wide=True, height=340)))
    tab = cov["table"]
    base = tab[[2015, 2016, 2017, 2018, 2019]].mean(axis=1)
    order = base.sort_values(ascending=False).index[:25]
    panels.append(P.key(P.chart(
        "The year flu vanished",
        f"Average flu test positivity per flu year (April–March): the 2015–19 average (grey) vs April 2020–March 2021 (blue, mostly near zero), "
        f"for the {len(order)} countries with the highest usual positivity. 2020–21 was the lowest of six years in {cov['k']} of {cov['n']} countries.",
        [P.bars(list(order), P.ys(tab.loc[order, [2015, 2016, 2017, 2018, 2019]].mean(axis=1).values), "2015–19 average", "--muted@0.6"),
         P.bars(list(order), P.ys(tab.loc[order, 2020].values), "Apr 2020–Mar 2021", "--accent")],
        {"yaxis": {"tickformat": ".0%", "title": {"text": "share of tests positive"}}}, wide=True)))

    names_t = {"f13": "Friday the 13th dip", "holidays": "Holiday dip", "weekend": "Weekend dip", "september": "September top month",
               "halloween": "Halloween dip", "valentine": "Valentine's bump", "flu-temperate": "Temperate flu peaks bunch in winter",
               "flu-india": "India flu peaks bunch", "covid": "2020–21 lowest flu year"}
    panels.append(P.tests_table(names_t, fam, adj, v))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Births:</b> US daily births {yr} (CDC 1994–99, Social Security Administration 2000–14, compiled by FiveThirtyEight).</li>
<li><b>Special days:</b> births on the day ÷ the average of the same weekday 7 and 14 days before and after; one-sided sign test across years or dates.</li>
<li><b>Weekend:</b> one number per complete week (weekend ÷ weekday − 1); weeks don't overlap.</li>
<li><b>September:</b> for each year, which month had the most births per day; with no seasonality each month would top a year 1 time in 12.</li>
<li><b>Flu timing:</b> WHO FluNet weekly positivity (positive ÷ tested, weeks with 20+ specimens). One peak per season; Rayleigh test of whether peaks bunch at one time of year. 2020–21 excluded as disrupted.</li>
<li><b>COVID year:</b> each country's mean positivity per April–March year, 2015–2020; a binomial test against the 1-in-6 chance that any given year is the lowest.</li>
<li>Holm correction across {len(fam)} tests.</li></ul>""", wide=True)))

    # Round 2 C2 (flu calendar) and C3 (births, positive control), with Time-Cycles' red-noise test; own family, outside the Holm family above.
    from shared import cycle_claims as CC
    c3 = CC.births_control(b)
    c2 = CC.flu_cycles(g, list(TEMPERATE) + ["IND"])
    cname = dict({k: n for k, (n, _) in TEMPERATE.items()}, IND="India")
    if c3["ok"]:
        v_c2 = P.verdict(c2["p"], c2["p"], c2["k"] >= 5)
        yes_c = [cname[k] for k, r in c2["rows"].items() if r["cycle"]]
        no_c = [cname[k] for k, r in c2["rows"].items() if not r["cycle"]]
        claims.append(P.claim(
            "bo-flu-cycle", "Flu comes back on a yearly calendar",
            f"{P.LEAD[v_c2]}: {c2['k']} of {c2['n']} countries show a yearly flu cycle that beats red noise ({', '.join(yes_c)})"
            + (f"; not {', '.join(no_c)}." if no_c else "."),
            f"WHO FluNet weekly positivity 2012–2019; peak at 48–56 weeks must clear the family-wise bar against {CC.N_SUR:,} AR(1) surrogates "
            f"(Time-Cycles' spectral test, vendored); one-sided binomial against 5%, {P.fmt_p(c2['p'])}; 'Holds up' needs 5 countries. "
            "The UK has no FluNet series under one national code. Pre-registered (Round 2 C2).",
            v_c2, "A yearly flu cycle, tested against red noise", None,
            {"kind": "share", "value": c2["k"] / c2["n"] if c2["n"] else None, "label": "countries with a yearly cycle"}, tags=["india"],
            null=P.coin_world(c2["k"], c2["n"], 0.05, "greater", "countries with a yearly flu cycle")))
    cyc_rows = [[cname[k], f"{r['period']:.1f}" if r["period"] == r["period"] else "—", f"{r['ratio']:.2f}" if r["ratio"] == r["ratio"] else "—",
                 f"{r['family']:.2f}", "yes" if r["cycle"] else "no"] for k, r in c2["rows"].items()]
    cyc_rows += [[f"US births, daily (control)", f"{c3['weekly']['period']:.1f} days", f"{c3['weekly']['ratio']:.0f}", f"{c3['weekly']['family']:.2f}",
                  "yes" if c3["weekly"]["cycle"] else "no"],
                 [f"US births, monthly (control)", f"{c3['yearly']['period']:.1f} months", f"{c3['yearly']['ratio']:.1f}", f"{c3['yearly']['family']:.2f}",
                  "yes" if c3["yearly"]["cycle"] else "no"]]
    panels.append(P.method(P.table(
        "A yearly flu cycle, tested against red noise",
        "Strongest peak near one year (48–56 weeks) as a multiple of the 95% red-noise band, and whether it clears the family-wise bar. "
        "The births rows are positive controls: the test must find the weekly and yearly birth rhythms, or the flu result isn't reported"
        + ("" if c3["ok"] else " (they failed, so it isn't)") + ".",
        ["Series", "Period", "Peak ÷ band", "Family-wise bar", "Beats the bar"], cyc_rows)))

    status = P.status_of(claims)
    holds = [c for c in claims if c["verdict"] == "supported"]
    takeaway = (f"Hospital schedules leave the clearest marks: {P.pct(-we['median'])} fewer births at weekends and {P.pct(-hd['effect'])} fewer on holidays. "
                f"Flu {'does' if v['flu-temperate'] == 'supported' else 'mostly'} peak in winter in temperate countries, and in 2020–21 it {'all but vanished' if cov['drop'] < 0.3 else 'fell sharply'} "
                f"(positivity {P.pct(cov['drop'])} of normal). "
                + ("September is not the reliable top month for births." if v["september"] != "supported" else "September is the top birth month."))
    evidence = f"{len(b):,} days of US births and FluNet data from {g['COUNTRY_CODE'].nunique()} countries; {len(holds)} of {len(claims)} claims hold up after correcting for {len(fam)} tests."
    now = [P.now_item(f"{names[c]} flu positivity", P.pct(x[1]), f"Week of {x[0]:%d %b %Y}; usual for this week {P.pct(x[2])}.", "medium", "India" if c == "IND" else None)
           for c, x in latest.items()]
    now = [dict(n, place="india" if n.get("segment") == "India" else None) for n in now]
    ind_now = latest.get("IND")
    local_html = (f"<p>For Udaipur the flu lesson is the most useful one here: <b>India doesn't have one winter flu season</b>. "
                  f"Nationally, positivity is highest around {top2[0]} and {top2[1]}, and the yearly peaks don't bunch reliably (bunching R = {Ri:.2f}) — "
                  "so flu can arrive with the monsoon as well as in winter.</p><ul>"
                  + (f"<li><b>Right now:</b> {P.pct(ind_now[1])} of India's flu tests were positive in the week of {ind_now[0]:%d %b} (usual for this week {P.pct(ind_now[2])}).</li>" if ind_now else "")
                  + "<li><b>The birth effects are American data</b> (India doesn't publish births by day), but the lesson travels: where caesareans are scheduled, "
                  f"fewer babies arrive at weekends ({P.pct(-we['median'])} in the US) and on holidays.</li></ul>")
    story = P.story("Are fewer babies born on Friday the 13th? Is flu a winter illness? Some body rhythms are real, some are folklore — and India's flu calendar isn't the West's.",
                    local_html, f"India's flu has no single season: positivity runs highest around {top2[0]} and {top2[1]}.")
    return {"title": "The Body's Calendar", "story": story, "question": "Which rhythms in births and flu are real, and which are folklore?", "status": status,
            "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://github.com/fivethirtyeight/data/tree/master/births'>US births by day</a> (CDC/SSA via FiveThirtyEight); "
                       "<a href='https://www.who.int/tools/flunet'>WHO FluNet</a>.",
            "gaps": "Births data end in 2014 (newer daily counts need CDC WONDER's interactive form). Indian daily births aren't published. FluNet reporting varies by country and year.",
            "panels": panels, "claims": claims, "now": now}
