"""Dashboard · Hype Meter: how attention rises and fades, tested on Wikipedia pageviews."""
import numpy as np
import pandas as pd

from shared import page as P
from shared import stats as T

from . import data as D

NICE = lambda t: t.replace("_", " ")
D_NICE = NICE


# ------------------------------------------------------------------ tests

def weekend(agg):
    """Non-overlapping Mon–Sun weeks: weekend mean ÷ weekday mean − 1."""
    s = agg.dropna()
    s = s[s.index >= s.index[s.index.dayofweek == 0][0]]
    wk = pd.DataFrame({"v": s.values, "week": (np.arange(len(s)) // 7), "dow": s.index.dayofweek})
    full = wk.groupby("week")["v"].transform("size") == 7
    wk = wk[full]
    we = wk[wk["dow"] >= 5].groupby("week")["v"].mean()
    wd = wk[wk["dow"] < 5].groupby("week")["v"].mean()
    g = we / wd - 1
    start = s.index[0]
    g.index = [start + pd.Timedelta(days=7 * int(w)) for w in g.index]
    k = int((g < 0).sum())
    # one-sided: the claim is that weekends are quieter
    return {"series": g, "median": float(g.median()), "k_lower": k, "n": len(g), "p": T.binom_p(k, len(g), alternative="greater"),
            "dow": s.groupby(s.index.dayofweek).mean() / s.mean()}


def month_bump(series_by_title, month=1):
    """Per article-year: log(mean views in `month` ÷ mean of the months 2–3 either side). Skips December/
    holiday dips by not using the adjacent months."""
    rows = []
    for t, s in series_by_title.items():
        m = s.resample("MS").mean()
        for d in m.index:
            if d.month != month:
                continue
            ref = [d + pd.DateOffset(months=k) for k in (-3, -2, 2, 3)]
            if all(r in m.index and np.isfinite(m[r]) and m[r] > 0 for r in ref) and m[d] > 0:
                rows.append({"title": t, "year": d.year, "lr": float(np.log(m[d] / np.mean([m[r] for r in ref])))})
    return pd.DataFrame(rows)


def resolutions(res):
    jan = month_bump(res, 1)
    k = int((jan["lr"] > 0).sum())
    placebo = {m: month_bump(res, m)["lr"].mean() for m in range(1, 13)}
    rank = int(sum(v >= placebo[1] - 1e-12 for v in placebo.values()))
    per_title = jan.groupby("title")["lr"].mean().sort_values(ascending=False)
    return {"df": jan, "k": k, "n": len(jan), "p": T.binom_p(k, len(jan), alternative="greater"),
            "median": float(np.exp(jan["lr"].median()) - 1), "placebo": placebo, "rank": rank, "per_title": per_title,
            "last": jan[jan["year"] == jan["year"].max()]}


def random_deaths(k=60):
    """Pre-registered R4: 60 people drawn at random from Wikidata's notable deaths (sorted by id, fixed seed).
    Returns ({title: series}, {title: date of death}, size of the sampling frame)."""
    frame = D.notable_deaths()
    rng = np.random.default_rng(T.seed_for("hype deaths random"))
    pick = frame.iloc[np.sort(rng.choice(len(frame), size=min(k, len(frame)), replace=False))]
    series = D.load_group(list(pick["title"]))
    return series, dict(zip(pick["title"], pick["died"])), len(frame)


def deaths(series, agg, died=None):
    """died: {title: date of death}. With it, the spike is the highest day 0-3 days after the death (R4); without it,
    the article's highest day (the hand-picked list's original rule)."""
    rows = []
    for t, s in series.items():
        s = s.fillna(0)
        if died is not None:
            d0 = pd.Timestamp(died[t])
            win = s[(s.index >= d0) & (s.index <= d0 + pd.Timedelta(days=3))]
            if win.empty:
                continue
            peak = win.idxmax()
        else:
            peak = s.idxmax()
        if (peak - s.index[0]).days < 400 or (s.index[-1] - peak).days < 370:
            continue
        w = lambda a, b, x: x[(x.index >= peak + pd.Timedelta(days=a)) & (x.index < peak + pd.Timedelta(days=b))].mean()
        before, after = w(-365, -30, s), w(180, 365, s)
        abefore, aafter = w(-365, -30, agg), w(180, 365, agg)
        year = s[(s.index >= peak) & (s.index < peak + pd.Timedelta(days=365))] - before
        excess = year.clip(lower=0)
        rows.append({"title": t, "peak": peak, "peak_x": float(s[peak] / max(before, 1)), "before": before, "after": after,
                     "lr": float(np.log(after / before) - np.log(aafter / abefore)),
                     "week1": float(excess.iloc[:7].sum() / excess.sum()) if excess.sum() > 0 else np.nan})
    df = pd.DataFrame(rows)
    k = int((df["lr"] > 0).sum())
    lo, hi = T.bootstrap_stat(list(df["lr"]), lambda x: float(np.mean(x)), seed=T.seed_for("hype", "deaths"))
    r, rlo, rhi = T.bootstrap_corr(np.log(df["peak_x"]), df["week1"], method="spearman", seed=T.seed_for("hype", "fade"))
    # p for the fade correlation: permutation of spike sizes
    rng = np.random.default_rng(T.seed_for("hype", "fade-p"))
    x, y = pd.Series(np.log(df["peak_x"])).rank().values, df["week1"].rank().values
    null = [np.corrcoef(rng.permutation(x), y)[0, 1] for _ in range(5000)]
    return {"df": df.sort_values("peak"), "k": k, "n": len(df), "p": T.binom_p(k, len(df)), "mean": float(np.exp(df["lr"].mean())),
            "lo": float(np.exp(lo)), "hi": float(np.exp(hi)), "week1": float(df["week1"].median()),
            "fade_r": r, "fade_lo": rlo, "fade_hi": rhi, "fade_p": T.emp_p(null, r, "two")}


def anniversaries(series, shift=0):
    """shift: move the 'anniversary' by this many days (a placebo date should show no bump)."""
    rows = []
    for t, s in series.items():
        mo, dd = D.ANNIVERSARIES[t]
        for y in range(s.index[0].year, s.index[-1].year + 1):
            day = pd.Timestamp(y, mo, dd) + pd.Timedelta(days=shift)
            around = [day + pd.Timedelta(days=k) for k in list(range(-21, -6)) + list(range(7, 22))]
            if day not in s.index or any(a not in s.index for a in around):
                continue
            ref = np.nanmedian([s[a] for a in around])
            if s[day] > 0 and ref > 0:
                rows.append({"title": t, "year": y, "lr": float(np.log(s[day] / ref))})
    df = pd.DataFrame(rows)
    k = int((df["lr"] > 0).sum())
    return {"df": df, "k": k, "n": len(df), "p": T.binom_p(k, len(df), alternative="greater"),
            "median": float(np.exp(df["lr"].median())), "per_title": df.groupby("title")["lr"].median().sort_values(ascending=False)}


def buzz(series):
    rows = []
    for t, s in series.items():
        m = s.resample("MS").mean()
        pk = m.idxmax()
        later = m.get(pk + pd.DateOffset(months=24), np.nan)
        rows.append({"title": t, "peak": pk, "peak_views": float(m[pk]), "after24": float(later / m[pk]) if np.isfinite(later) else np.nan,
                     "latest": float(m.iloc[-2] / m[pk])})
    return pd.DataFrame(rows).sort_values("peak")


# ------------------------------------------------------------------ page

def build():
    agg = D.aggregate()
    agg_desk, agg_mob = D.aggregate("desktop"), D.aggregate("mobile-web")
    res = D.load_group(D.RESOLUTIONS)
    dth = D.load_group(D.DEATHS)
    ann = D.load_group(list(D.ANNIVERSARIES))
    bz = D.load_group(D.BUZZ)

    wk = weekend(agg)
    wk_d, wk_m = weekend(agg_desk), weekend(agg_mob)
    rs = resolutions(res)
    dd_hand = deaths(dth, agg)                       # the original hand-picked list, now a secondary line
    rnd, died, frame_n = random_deaths()
    dd = deaths(rnd, agg, died)                       # R4: a random sample of notable deaths is the primary test
    an = anniversaries(ann)
    an_placebo = anniversaries(ann, shift=100)
    bb = buzz(bz)

    # ---- Udaipur on Wikipedia
    ud = D.load_group(D.UDAIPUR)
    us = ud.get("Udaipur")
    um = us.resample("MS").mean() if us is not None else None
    if um is not None:
        full_y = [y for y in um.index.year.unique() if (um.index.year == y).sum() == 12]
        umf = um[um.index.year.isin(full_y)]
        peak_m = umf.groupby(umf.index.year).idxmax().dt.month
        season = [10, 11, 12, 1, 2]
        k_season = int(peak_m.isin(season).sum())
        p_season = T.binom_p(k_season, len(peak_m), len(season) / 12, "greater")
        prof = (np.log(umf) - np.log(umf).groupby(umf.index.year).transform("mean")).groupby(umf.index.month).mean()
    else:
        k_season, peak_m, p_season, prof = 0, pd.Series(dtype=int), np.nan, pd.Series(dtype=float)
    fam = {"weekend": wk["p"], "january": rs["p"], "deaths": dd["p"], "fade": dd["fade_p"], "anniv": an["p"], "ud-season": p_season}
    adj = P.holm_family(fam)
    v = {
        "weekend": P.verdict(wk["p"], adj["weekend"], wk["median"] <= -0.03),
        "january": P.verdict(rs["p"], adj["january"], rs["median"] >= 0.05),
        "deaths": P.verdict(dd["p"], adj["deaths"], dd["mean"] >= 1.1),
        "fade": P.verdict(dd["fade_p"], adj["fade"], dd["fade_r"] >= 0.2),
        "anniv": P.verdict(an["p"], adj["anniv"], an["median"] >= 1.1),
        "ud-season": P.verdict(p_season, adj["ud-season"], k_season >= len(peak_m) / 2),
    }
    claims = [
        P.claim("hy-weekend", "People read Wikipedia less at weekends",
                (f"{P.LEAD[v['weekend']]}: weekend days get {P.pct(abs(wk['median']))} fewer views than weekdays in a typical week "
                 f"(desktop {wk_d['median']:+.0%}, mobile {wk_m['median']:+.0%})." if wk["median"] < 0 else
                 f"Not overall: weekends get {wk['median']:+.0%} views. Desktop readers do drop away ({wk_d['median']:+.0%}), "
                 f"but phone readers more than make up for it ({wk_m['median']:+.0%})."),
                f"Weekend lower in {wk['k_lower']} of {wk['n']} complete weeks since 2015 (one-sided {P.fmt_p(wk['p'])}); desktop lower in {wk_d['k_lower']} of {wk_d['n']}.",
                v["weekend"], "The weekly rhythm of reading", None, {"kind": "p", "value": wk["p"], "adj": adj["weekend"]}),
        P.claim("hy-january", "New Year's resolutions spike interest in diets and the gym",
                f"{P.LEAD[v['january']]}: January views run {rs['median']:+.0%} against the months around it (median article-year); "
                f"January ranks {rs['rank']} of 12 months by this measure.",
                f"{rs['k']} of {rs['n']} article-years higher in January ({len(res)} self-improvement articles; {P.fmt_p(rs['p'])}).",
                v["january"], "New Year's resolutions", None, {"kind": "p", "value": rs["p"], "adj": adj["january"]}),
        P.claim("hy-deaths", "A famous death leaves interest permanently higher",
                f"{P.LEAD[v['deaths']]}: six to twelve months after the spike, views run ×{dd['mean']:.1f} the year-before level "
                f"(95% range ×{dd['lo']:.1f}–×{dd['hi']:.1f}), after allowing for Wikipedia's overall traffic trend.",
                f"Higher afterwards for {dd['k']} of {dd['n']} people drawn at random from {frame_n:,} notable deaths on Wikidata, 2016–2025 ({P.fmt_p(dd['p'])}; pre-registered R4). "
                f"The earlier hand-picked list of famous deaths: ×{dd_hand['mean']:.1f}, higher for {dd_hand['k']} of {dd_hand['n']}.",
                v["deaths"], "After the spike: does attention stay?", None, {"kind": "p", "value": dd["p"], "adj": adj["deaths"]}),
        P.claim("hy-fade", "Bigger spikes fade faster",
                f"{P.LEAD[v['fade']] if dd['fade_r'] > 0 else 'No'}: correlation between spike size and the share of attention in the first week is {dd['fade_r']:+.2f} "
                f"(95% range {dd['fade_lo']:+.2f} to {dd['fade_hi']:+.2f}). Typically {P.pct(dd['week1'])} of a death's first-year extra views come in week one.",
                f"{dd['n']} death spikes from a random sample of notable deaths; rank correlation, permutation {P.fmt_p(dd['fade_p'])}. "
                f"Hand-picked list: {dd_hand['fade_r']:+.2f}.",
                v["fade"], "How fast does a spike fade?", None, {"kind": "corr", "value": dd["fade_r"], "lo": dd["fade_lo"], "hi": dd["fade_hi"]}),
        P.claim("hy-anniv", "Interest in historic events returns on the anniversary",
                f"{P.LEAD[v['anniv']]}: on the anniversary itself, articles get ×{an['median']:.1f} the views of the weeks around it (median).",
                f"Higher on the day in {an['k']} of {an['n']} article-years across {len(ann)} events ({P.fmt_p(an['p'])}). "
                f"Placebo check, 100 days later: ×{an_placebo['median']:.2f}, higher in {an_placebo['k']} of {an_placebo['n']}.",
                v["anniv"], "Anniversaries", None, {"kind": "p", "value": an["p"], "adj": adj["anniv"]}),
        P.claim("hy-buzz", "Tech and pop-culture hype crashes back down",
                f"Mostly, but there's no fair 'chance' to test against: 24 months after the peak month, the median buzzword sits at "
                f"{P.pct(bb['after24'].median())} of its peak.",
                f"{bb['after24'].notna().sum()} buzzwords with two years of data after their peak.",
                "descriptive", "Hype cycles: two years after the peak", None),
    ]

    MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    claims.append(P.claim("hy-udaipur", "Interest in Udaipur peaks in the winter tourist season",
                          (f"{P.LEAD[v['ud-season']]}: the Udaipur Wikipedia article had its busiest month in October–February in {k_season} of {len(peak_m)} years; "
                           f"the most common peak is {MON[int(peak_m.mode()[0]) - 1]}." if len(peak_m) else "No data."),
                          f"Against a 5-in-12 chance each year ({P.fmt_p(p_season)}). Wikipedia reading is a rough stand-in for travel interest, not bookings.",
                          v["ud-season"], "Udaipur on Wikipedia", None, {"kind": "p", "value": p_season, "adj": adj["ud-season"]}, tags=["udaipur"]))

    panels = []
    if um is not None:
        traces = [P.series_line(t_.resample("MS").mean(), D_NICE(n_), c_, width=1.4) for (n_, t_), c_ in
                  zip(sorted(ud.items(), key=lambda kv: -kv[1].mean())[:5], P.SERIES_COLORS)]
        panels.append(P.local(P.chart(
            "Udaipur on Wikipedia",
            "Average daily views per month of English Wikipedia articles about Udaipur and Mewar. Spikes follow news, films and big weddings; the yearly wave follows the tourist season.",
            traces, {"yaxis": {"type": "log", "title": {"text": "views a day (log)"}}}, wide=True)))
        panels.append(P.local(P.chart(
            "Udaipur's attention calendar",
            f"How each month compares with that year's average for the Udaipur article (all years pooled). Busiest month in Oct–Feb in {k_season} of {len(peak_m)} years.",
            [P.bars(MON, P.ys(np.expm1(prof.reindex(range(1, 13)).values)), "vs yearly average", ["--accent-2" if m in (10, 11, 12, 1, 2) else "--accent" for m in range(1, 13)],
                    hover="%{x}: %{y:+.0%}<extra></extra>")],
            {"yaxis": {"tickformat": "+.0%"}, "showlegend": False}, [P.hline(0, "--line", "solid")])))
    last = wk["series"].iloc[-1]
    jan_last = rs["last"]
    gpt = bz.get("ChatGPT")
    tiles = [{"value": f"{last:+.0%}", "label": f"Weekend vs weekday views, week of {wk['series'].index[-1]:%d %b %Y}"},
             {"value": f"{np.exp(jan_last['lr'].median()) - 1:+.0%}", "label": f"January {int(jan_last['year'].max())} bump in self-improvement articles (median)"}]
    if gpt is not None:
        m = gpt.resample("MS").mean()
        tiles.append({"value": P.pct(m.iloc[-2] / m.max()), "label": f"ChatGPT article views in {m.index[-2]:%b %Y}, as share of its peak month ({m.idxmax():%b %Y})"})
    panels.append(P.current(P.tiles("Latest readings", f"Pageviews to {agg.index[-1]:%d %b %Y}.", tiles, wide=True)))

    dow = wk["dow"]
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    panels.append(P.key(P.chart(
        "The weekly rhythm of reading",
        "Average English Wikipedia views by day of the week, relative to the overall average (all devices, human readers). "
        f"Desktop readers fall away at weekends ({P.pct(wk_d['median'])}); phone readers {'rise' if wk_m['median'] > 0 else 'fall'} ({wk_m['median']:+.0%}).",
        [P.bars(names, P.ys(dow.values - 1), "vs average day", ["--accent"] * 5 + ["--accent-2"] * 2, hover="%{x}: %{y:+.1%}<extra></extra>")],
        {"yaxis": {"tickformat": "+.0%", "title": {"text": "views vs average day"}}, "showlegend": False}, [P.hline(0, "--line", "solid")])))
    ws = wk["series"].rolling(13, center=True).median()
    panels.append(P.support(P.chart(
        "Weekend dip, week by week",
        "Weekend views ÷ weekday views − 1 for every complete week (13-week rolling median). Below zero = quieter weekends.",
        [P.series_line(ws, "Weekend vs weekday", "--accent")],
        {"yaxis": {"tickformat": "+.0%"}, "showlegend": False}, [P.hline(0, "--line", "solid")], wide=True)))

    pt = rs["per_title"]
    panels.append(P.key(P.chart(
        "New Year's resolutions",
        "January views ÷ the average of Oct, Nov, Mar and Apr around it (median article-year shown per article; December is skipped because of holiday dips). "
        f"January ranks {rs['rank']} of 12 when every month is put through the same test.",
        [P.bars([NICE(t) for t in pt.index], P.ys(np.exp(pt.values) - 1), "January bump", "--accent", horizontal=True,
                hover="%{y}: %{x:+.0%}<extra></extra>")],
        {"xaxis": {"tickformat": "+.0%"}, "yaxis": {"autorange": "reversed"}, "showlegend": False, "margin": {"l": 140}}, [P.vline(0, "--line", "solid")])))
    pl = rs["placebo"]
    panels.append(P.support(P.chart(
        "Every month tested the same way",
        "Average bump for each calendar month against the months 2–3 either side. A real January effect should stand out from the rest.",
        [P.bars(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], P.ys([np.exp(pl[m]) - 1 for m in range(1, 13)]),
                "Bump", ["--accent-2"] + ["--accent"] * 11, hover="%{x}: %{y:+.0%}<extra></extra>")],
        {"yaxis": {"tickformat": "+.0%"}, "showlegend": False}, [P.hline(0, "--line", "solid")])))

    df = dd["df"]
    panels.append(P.key(P.chart(
        "After the spike: does attention stay?",
        "Each bar, one person drawn at random from Wikidata's notable deaths: views 6–12 months after the death ÷ views in the year before (minus a month), divided by the same ratio for all of Wikipedia "
        "(overall traffic has been drifting). Above 1 = a lasting rise in interest.",
        [P.bars([NICE(t) for t in df["title"]], P.ys(np.exp(df["lr"].values), 3), "After ÷ before", "--accent", horizontal=True,
                hover="%{y}: ×%{x:.1f}<extra></extra>")],
        {"xaxis": {"type": "log", "title": {"text": "after ÷ before (log scale)"}}, "yaxis": {"autorange": "reversed"}, "showlegend": False, "margin": {"l": 150}},
        [P.vline(1, "--line", "solid")], height=max(620, 16 * len(df)))))
    panels.append(P.key(P.chart(
        "How fast does a spike fade?",
        "Each dot is a death: spike size (peak day ÷ the year-before level) against the share of the first year's extra views that came in week one.",
        [P.points(P.ys(df["peak_x"].values), P.ys(df["week1"].values), "Death spike", "--c3", size=8, text=None,
                  hover="%{customdata}<br>peak ×%{x:.0f}, week one %{y:.0%}<extra></extra>")
         | {"customdata": [NICE(t) for t in df["title"]]}],
        {"xaxis": {"type": "log", "title": {"text": "spike size (× normal)"}}, "yaxis": {"tickformat": ".0%", "title": {"text": "share of extra views in week one"}}, "showlegend": False})))

    ap = an["per_title"]
    panels.append(P.key(P.chart(
        "Anniversaries",
        "Views on the anniversary day ÷ the median of days 7–21 before and after, median across years.",
        [P.bars([NICE(t) for t in ap.index], P.ys(np.exp(ap.values)), "Anniversary ÷ usual", "--c4", horizontal=True, hover="%{y}: ×%{x:.1f}<extra></extra>")],
        {"xaxis": {"type": "log", "title": {"text": "× usual (log scale)"}}, "yaxis": {"autorange": "reversed"}, "showlegend": False, "margin": {"l": 220}},
        [P.vline(1, "--line", "solid")], height=420)))

    traces = []
    for i, (t, s) in enumerate(sorted(bz.items(), key=lambda kv: kv[1].resample("MS").mean().idxmax())):
        m = s.resample("MS").mean()
        pk = m.idxmax()
        rel = m[(m.index >= pk - pd.DateOffset(months=12)) & (m.index <= pk + pd.DateOffset(months=36))] / m[pk]
        x = [(d.year - pk.year) * 12 + d.month - pk.month for d in rel.index]
        traces.append(P.line(x, P.ys(rel.values), NICE(t), P.SERIES_COLORS[i % 6], width=1.3, hover=NICE(t) + ": %{y:.0%}<extra></extra>"))
    panels.append(P.support(P.chart(
        "Hype cycles: two years after the peak",
        "Monthly views of buzzword articles, lined up on each one's peak month (0) and scaled to the peak. Shown as description: "
        "there is no fair 'chance' version of a hype cycle to compare against.",
        traces, {"xaxis": {"title": {"text": "months from peak"}}, "yaxis": {"tickformat": ".0%", "title": {"text": "share of peak month"}},
                 "showlegend": False}, [P.vline(0, "--muted", "dot"), P.vline(24, "--muted", "dot")], wide=True)))

    names_t = {"ud-season": "Udaipur winter peak", "weekend": "Weekend dip (weekly)", "january": "January bump", "deaths": "Lasting rise after a death", "fade": "Bigger spikes fade faster",
               "anniv": "Anniversary bump"}
    panels.append(P.tests_table(names_t, fam, adj, v))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Data:</b> daily views of English Wikipedia by human readers (Wikimedia's 'user' agent filter removes known bots) from July 2015.</li>
<li><b>Weekend dip:</b> each complete Monday–Sunday week gives one number (weekend mean ÷ weekday mean − 1), so weeks don't overlap; sign test across {wk['n']} weeks.</li>
<li><b>January:</b> each article-year compares January with Oct, Nov, Mar and Apr (December and February are skipped to avoid holiday dips and spill-over). One-sided sign test; every other month gets the same test as a placebo.</li>
<li><b>After a death:</b> 60 people drawn at random (fixed seed) from Wikidata's humans who died between Aug 2016 and Nov 2025 with an English article and 40+ language editions; the spike is the highest day within 3 days of the recorded death (pre-registered R4). The earlier hand-picked list of famous deaths, where the spike was the article's highest day, is kept as a comparison; 'before' = days 365–30 before it, 'after' = days 180–365 after. Wikipedia's overall traffic in the same windows is divided out. Sign test across people, bootstrap range for the average.</li>
<li><b>Fade speed:</b> rank correlation between spike size and week-one share of first-year extra views; p-value from shuffling spike sizes 5,000 times.</li>
<li><b>Anniversaries:</b> the anniversary day vs the median of days 7–21 either side in the same year; one-sided sign test across article-years.</li>
<li>Articles were chosen in advance as well-known examples of each kind; the hand-picked death list was replaced as the primary test by the random sample because famous names are picked with hindsight. Holm correction across {len(fam)} tests; seeded randomness.</li></ul>""", wide=True)))

    status = P.status_of(claims)
    holds = [c for c in claims if c["verdict"] == "supported"]
    bits = []
    if v["anniv"] == "supported":
        bits.append(f"anniversaries bring ×{an['median']:.1f} the usual views")
    if v["january"] == "supported":
        bits.append(f"January lifts diet and fitness articles {rs['median']:+.0%}")
    takeaway = ("Attention has a few real rhythms: " + " and ".join(bits) + ". " if bits else "") + (
        f"Weekends are only quieter on desktop ({wk_d['median']:+.0%}); phones fill the gap. " if wk["median"] >= 0 else "") + (
        f"A famous death doesn't reliably leave lasting interest (×{dd['mean']:.1f}, range ×{dd['lo']:.1f}–×{dd['hi']:.1f}); "
        f"about {P.pct(dd['week1'])} of the first year's extra attention is spent in a single week." if v["deaths"] != "supported" else
        f"A famous death leaves interest ×{dd['mean']:.1f} higher a year on.")
    evidence = f"{len(res) + len(dth) + len(ann) + len(bz)} articles plus all of English Wikipedia; {len(holds)} of {len([c for c in claims if c['verdict'] != 'descriptive'])} testable claims hold up after correcting for {len(fam)} tests."
    now = [
        P.now_item("Weekend vs weekday reading, latest week", f"{last:+.0%}", f"Long-run typical week: {wk['median']:+.0%}.", {"supported": "high"}.get(v["weekend"], "medium")),
        P.now_item(f"January {int(jan_last['year'].max())} resolution bump", f"{np.exp(jan_last['lr'].median()) - 1:+.0%}",
                   f"Median across {len(jan_last)} self-improvement articles; long-run {rs['median']:+.0%}.", {"supported": "high"}.get(v["january"], "medium")),
    ]
    if gpt is not None:
        m = gpt.resample("MS").mean()
        now.append(P.now_item("ChatGPT article: share of peak attention", P.pct(m.iloc[-2] / m.max()),
                              f"{m.index[-2]:%b %Y} vs its peak month {m.idxmax():%b %Y}. Descriptive only.", "low"))
    if um is not None:
        last_m = um.index[-2]
        prev = um.get(last_m - pd.DateOffset(years=1), np.nan)
        now.insert(0, P.now_item(f"Udaipur on Wikipedia, {last_m:%b %Y}", f"{um.iloc[-2]:,.0f}/day",
                                 (f"{um.iloc[-2] / prev - 1:+.0%} on a year earlier. " if np.isfinite(prev) and prev > 0 else "") + "Interest usually peaks Oct–Feb.",
                                 "medium", place="udaipur"))
    hald = an["df"][an["df"]["title"] == "Battle_of_Haldighati"]
    local_html = (f"<p>The world's attention on Udaipur has a calendar: the Udaipur article is busiest from October to February in "
                  f"<b>{k_season} of {len(peak_m)}</b> years, tracking the tourist season.</p><ul>"
                  + (f"<li><b>Anniversaries work here too:</b> the Battle of Haldighati article gets ×{np.exp(hald['lr'].median()):.1f} its usual views every 18 June.</li>" if len(hald) else "")
                  + f"<li><b>Spikes fade fast:</b> about {P.pct(dd['week1'])} of a famous death's extra attention is spent in one week — the same pull any viral Udaipur moment (a celebrity wedding, a film) follows.</li>"
                  + f"<li><b>January resolutions are real</b> ({rs['median']:+.0%} for diet and fitness pages): if you run a gym or yoga studio, January is when people look.</li></ul>")
    story = P.story("Attention online rises and crashes — after a death, an anniversary or a New Year's resolution. Is any of it predictable, and does Udaipur have its own season?",
                    local_html, f"Interest in Udaipur peaks in Oct–Feb in {k_season} of {len(peak_m)} years.")
    return {"title": "Hype Meter", "story": story, "question": "Does attention rise and fade in predictable ways?", "status": status,
            "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://wikimedia.org/api/rest_v1/'>Wikimedia pageviews API</a> (English Wikipedia, human readers, July 2015 on).",
            "gaps": "Pageviews before July 2015 use a different method and aren't included. Article lists are hand-picked examples, not a random sample. "
                    + (f"Not downloaded: {', '.join(D.MISSING)}." if D.MISSING else ""),
            "panels": panels, "claims": claims, "now": now}
