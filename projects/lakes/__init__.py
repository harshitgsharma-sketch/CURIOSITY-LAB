"""Dashboard · Udaipur's lakes. Do weak monsoons leave the lakes low, and how long do they take to recover? Monthly water
area of Fateh Sagar, Udai Sagar, Jaisamand and Rajsamand from JRC Global Surface Water (Landsat, 1984–2021), against the
Monsoon to Plate rain series for Udaipur. Hypotheses L1–L4 and their pass rules were fixed in research/PREREGISTRATION.md
(Round 2, L) before any lake series was analysed."""
import numpy as np
import pandas as pd
from scipy import stats as st

from shared import page as P
from shared import stats as T

from . import data as D

DRY = -20.0            # % below the 1971–2020 average that counts as a dry monsoon
BASE = (1971, 2020)
N = 10000


# ------------------------------------------------------------------ series

def seasonal(d, months):
    s = d["fill"][d.index.month.isin(months)]
    return s.groupby(s.index.year).mean()


def rain_departure():
    from projects.forecasts import udaipur_rain
    mm = udaipur_rain()
    base = mm.loc[BASE[0]:BASE[1]].mean()
    return (100 * (mm / base - 1)).rename("dep"), mm


def panel_frame(L, dep):
    """One row per lake-year: post-monsoon fill (Oct–Nov), next year's pre-monsoon fill (Apr–May) and the monsoon's rain departure."""
    rows = []
    for name, d in L.items():
        post, pre = seasonal(d, [10, 11]), seasonal(d, [4, 5])
        for y in post.index:
            rows.append({"lake": name, "year": int(y), "post": float(post[y]), "pre_next": float(pre.get(y + 1, np.nan)),
                         "dep": float(dep.get(y, np.nan))})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ tests (L1–L4)

def l1_rain_fill(df, n=N, seed=None):
    """Pooled Spearman of rain departure vs post-monsoon fill; null shuffles years within each lake. One-sided (positive)."""
    d = df.dropna(subset=["dep", "post"]).reset_index(drop=True)
    rho = float(st.spearmanr(d["dep"], d["post"])[0])
    rng = np.random.default_rng(seed if seed is not None else T.seed_for("lakes", "L1"))
    groups = [np.flatnonzero(d["lake"].values == k) for k in d["lake"].unique()]
    fr = st.rankdata(d["post"].values)
    dep = d["dep"].values
    null = np.empty(n)
    for i in range(n):
        x = dep.copy()
        for g in groups:
            x[g] = x[rng.permutation(g)]
        null[i] = np.corrcoef(st.rankdata(x), fr)[0, 1]
    return {"rho": rho, "p": T.emp_p(null, rho, "greater"), "null": null, "n": len(d), "frame": d}


def l2_recovery(df, dry=DRY):
    """After a dry monsoon, is next year's post-monsoon fill still below the lake's typical (non-dry-year median) fill?"""
    cases, rec = [], []
    for name, g in df.groupby("lake"):
        g = g.set_index("year").sort_index()
        normal = g.loc[g["dep"] > dry, "post"].median()
        for y in g.index[g["dep"] <= dry]:
            if y + 1 in g.index:
                cases.append({"lake": name, "year": int(y), "dep": float(g.loc[y, "dep"]), "fill": float(g.loc[y, "post"]),
                              "next": float(g.loc[y + 1, "post"]), "normal": float(normal),
                              "below": bool(g.loc[y + 1, "post"] < normal)})
            k = next((k for k in range(0, 15) if y + k in g.index and g.loc[y + k, "post"] >= normal), None)
            later = [yy for yy in g.index if yy >= y]
            rec.append({"lake": name, "year": int(y), "monsoons": k, "censored": k is None and len(later) > 0})
    c = pd.DataFrame(cases)
    k_below = int(c["below"].sum()) if len(c) else 0
    n = len(c)
    p = float(st.binomtest(k_below, n, 0.5, alternative="greater").pvalue) if n else np.nan
    return {"cases": c, "k": k_below, "n": n, "share": k_below / n if n else np.nan, "p": p, "recovery": pd.DataFrame(rec)}


def l3_trend(df, min_lakes=3):
    """Rank trend of the lakes' average post-monsoon fill; 5-year blocks; one-sided (falling)."""
    g = df.groupby("year")["post"].agg(["mean", "size"])
    s = g.loc[g["size"] >= min_lakes, "mean"]
    r, _, null = T.block_trend(s.values, block=5, n=N, seed=T.seed_for("lakes", "L3"), return_null=True)
    return {"r": r, "p": T.emp_p(null, r, "less"), "null": null, "series": s,
            "first": float(s.iloc[:10].mean()), "last": float(s.iloc[-10:].mean())}


def l4_drawdown(df):
    """Pre-monsoon fill the next April–May vs the previous October–November; sign test, one-sided (lower)."""
    d = df.dropna(subset=["pre_next", "post"])
    drop = 100 * (d["post"] - d["pre_next"])
    k = int((drop > 0).sum())
    n = int((drop != 0).sum())
    p = float(st.binomtest(k, n, 0.5, alternative="greater").pvalue) if n else np.nan
    return {"drop": drop, "median": float(drop.median()), "k": k, "n": n, "p": p,
            "by_lake": drop.groupby(d["lake"]).median()}


# ------------------------------------------------------------------ page

def build():
    L = D.lakes()
    dep, mm = rain_departure()
    df = panel_frame(L, dep)
    l1, l2, l3, l4 = l1_rain_fill(df), l2_recovery(df), l3_trend(df), l4_drawdown(df)
    fam = {"rain": l1["p"], "recover": l2["p"], "trend": l3["p"], "summer": l4["p"]}
    adj = P.holm_family(fam)
    v = {"rain": P.verdict(l1["p"], adj["rain"], l1["rho"] >= 0.3),
         "recover": P.verdict(l2["p"], adj["recover"], l2["share"] >= 2 / 3),
         "trend": P.verdict(l3["p"], adj["trend"], l3["r"] <= -0.3),
         "summer": P.verdict(l4["p"], adj["summer"], l4["median"] >= 10)}
    yes = {"supported": "Yes", "mixed": "Partly", "not supported": "Not proven"}
    y0, y1 = int(df["year"].min()), int(df["year"].max())
    rec = l2["recovery"]
    rec_known = rec.dropna(subset=["monsoons"])
    rec_same = int((rec_known["monsoons"] == 0).sum())
    rest = rec_known.loc[rec_known["monsoons"] > 0, "monsoons"]
    rec_med = float(rest.median()) if len(rest) else np.nan
    rec_txt = (f"{rec_same} of {len(rec)} were at their usual level that same October; the others took a median of {rec_med:.0f} monsoons to get back"
               if len(rest) else f"{rec_same} of {len(rec)} were at their usual level that same October")

    claims = [
        P.claim("lk-rain", "A weak monsoon leaves Udaipur's lakes low",
                f"{yes[v['rain']]}: across four lakes and {l1['n']} lake-years, a wetter monsoon goes with fuller lakes in October–November "
                f"(rank correlation {l1['rho']:+.2f}).",
                f"Rain: June–September at Udaipur vs the {BASE[0]}–{BASE[1]} average. Null: years shuffled within each lake, {N:,} times; "
                f"{P.fmt_p(l1['p'])}, Holm {P.fmt_p(adj['rain'])}. 'Holds up' also needs a correlation of at least 0.3.",
                v["rain"], "Monsoon rain vs how full the lakes are afterwards", None,
                {"kind": "corr", "value": l1["rho"], "label": "rank correlation"}, tags=["udaipur"],
                null=P.null_world(l1["null"], l1["rho"], "greater", "rank correlation, rain vs post-monsoon fill")),
        P.claim("lk-recover", "After a dry year the lakes take more than a year to recover",
                f"{yes[v['recover']]}: in {l2['k']} of {l2['n']} cases, the lake was still below its usual post-monsoon level the year after a dry monsoon "
                f"({P.pct(l2['share'])}). Recovery: {rec_txt}." if l2["n"] else
                "Too few dry years to test.",
                f"Dry = rain at least {abs(DRY):.0f}% below average. Usual level = the lake's median October–November fill in non-dry years. "
                f"One-sided binomial test against 50%, {P.fmt_p(l2['p'])}, Holm {P.fmt_p(adj['recover'])}; 'Holds up' needs at least two-thirds.",
                v["recover"], "After a dry monsoon", None,
                {"kind": "share", "value": l2["share"], "label": "still low a year later"} if l2["n"] else None, tags=["udaipur"],
                null=P.coin_world(l2["k"], l2["n"], 0.5, "greater", "cases still below normal a year later") if l2["n"] else None),
        P.claim("lk-trend", "Udaipur's lakes are shrinking",
                f"{yes[v['trend']]}: the four lakes' average October–November fill went from {P.pct(l3['first'])} in the first ten years "
                f"to {P.pct(l3['last'])} in the last ten (rank trend {l3['r']:+.2f}).",
                f"{len(l3['series'])} years, {int(l3['series'].index.min())}–{int(l3['series'].index.max())}; null shuffles 5-year blocks; "
                f"one-sided (falling), {P.fmt_p(l3['p'])}, Holm {P.fmt_p(adj['trend'])}.",
                v["trend"], "How full the lakes are after each monsoon", None,
                {"kind": "corr", "value": l3["r"], "label": "rank trend"}, tags=["udaipur"],
                null=P.null_world(l3["null"], l3["r"], "less", "rank trend of post-monsoon fill")),
        P.claim("lk-summer", "Summer leaves the lakes much lower than after the monsoon",
                f"{yes[v['summer']]}: by April–May the lakes hold a median {l4['median']:.0f} points less of their full area than the October–November before "
                f"(lower in {l4['k']} of {l4['n']} lake-years).",
                f"Sign test, one-sided, {P.fmt_p(l4['p'])}, Holm {P.fmt_p(adj['summer'])}; 'Holds up' also needs a median drop of at least 10 points.",
                v["summer"], "How much the summer takes", None,
                {"kind": "share", "value": l4["k"] / l4["n"] if l4["n"] else None, "label": "lake-years lower by summer"}, tags=["udaipur"],
                null=P.coin_world(l4["k"], l4["n"], 0.5, "greater", "lake-years lower by April–May")),
        P.claim("lk-pichola", "A good monsoon fills Lake Pichola",
                "Can't be tested: JRC's reservoir series doesn't cover Pichola (it isn't in Global Dam Watch), and its level isn't published as open data.",
                "Pichola could be measured from JRC's raw monthly water maps; that needs a raster reader this site doesn't use yet.",
                "descriptive", None, tags=["udaipur"]),
    ]

    # ---- panels
    panels = []
    city = {n: L[n] for n in (D.LAKES[g] for g in D.CITY)}
    colors = {"Fateh Sagar": "--accent", "Udai Sagar": "--accent-2", "Jaisamand": "--c3", "Rajsamand": "--c4"}
    panels.append(P.local(P.chart(
        "Fateh Sagar and Udai Sagar, month by month",
        f"Share of each lake's largest mapped area under water, from Landsat, {y0}–{y1}. Months with more than 5% of the lake hidden by cloud are left out.",
        [P.line(P.xs(d.index), P.ys(100 * d["fill"].values), n, colors[n], mode="lines+markers", marker={"size": 3},
                hover="%{x|%b %Y}: %{y:.0f}% full<extra></extra>") for n, d in city.items()],
        {"yaxis": {"title": {"text": "% of full area"}, "range": [0, 105]}}, wide=True)))
    last_rows = df[df["year"] == y1].set_index("lake")
    panels.append(P.local(P.tiles(
        f"After the {y1} monsoon (latest JRC data)",
        "October–November water area as a share of each lake's largest mapped area. JRC's reservoir series currently ends in 2021.",
        [{"label": f"{n} (usual {P.pct(df[df['lake'] == n]['post'].median())})",
          "value": P.pct(last_rows.loc[n, "post"]) if n in last_rows.index else "—"} for n in D.LAKES.values()])))
    d1 = l1["frame"]
    panels.append(P.key(P.chart(
        "Monsoon rain vs how full the lakes are afterwards",
        "Each dot is one lake after one monsoon: June–September rain at Udaipur (vs average) against October–November fill.",
        [P.points(P.ys(g["dep"].values), P.ys(100 * g["post"].values), n, colors[n], size=7, text=[str(y) for y in g["year"]],
                  hover="%{text}: rain %{x:+.0f}%, %{y:.0f}% full<extra></extra>") for n, g in d1.groupby("lake")],
        {"xaxis": {"title": {"text": "monsoon rain, % vs average"}}, "yaxis": {"title": {"text": "% full, Oct–Nov"}}},
        [P.vline(0), {"type": "line", "xref": "x", "yref": "paper", "x0": DRY, "x1": DRY, "y0": 0, "y1": 1, "line": {"color": "--c4", "dash": "dash", "width": 1}}])))
    if l2["n"]:
        c = l2["cases"].sort_values(["year", "lake"])
        panels.append(P.key(P.table(
            "After a dry monsoon",
            f"Every lake-year after a monsoon at least {abs(DRY):.0f}% below average: how full the lake was, how full it was a year later, and its usual level.",
            ["Monsoon", "Lake", "Rain vs average", "Fill that year", "A year later", "Usual", "Still low?"],
            [[int(r.year), r.lake, f"{r.dep:+.0f}%", P.pct(r.fill), P.pct(r.next), P.pct(r.normal), "yes" if r.below else "no"] for r in c.itertuples()])))
    s3 = l3["series"]
    panels.append(P.key(P.chart(
        "How full the lakes are after each monsoon",
        "Average October–November fill of the four lakes (years with at least three lakes seen), with a 5-year running mean.",
        [P.bars(P.xs(s3.index), P.ys(100 * s3.values), "Average fill", "--accent", hover="%{x}: %{y:.0f}%<extra></extra>"),
         P.series_line(100 * s3.rolling(5, center=True, min_periods=3).mean(), "5-year mean", "--accent-2", width=2.2)],
        {"yaxis": {"title": {"text": "% full"}}})))
    bl = l4["by_lake"]
    panels.append(P.key(P.chart(
        "How much the summer takes",
        "Median drop in fill from October–November to the next April–May, in percentage points of the full area.",
        [P.bars(list(bl.index), P.ys(bl.values), "Median drop", "--c3", hover="%{x}: %{y:.0f} points<extra></extra>")],
        {"showlegend": False, "yaxis": {"title": {"text": "points"}}})))
    panels.append(P.support(P.chart(
        "Monsoon rain at Udaipur",
        f"June–September rain vs the {BASE[0]}–{BASE[1]} average; red bars are dry monsoons ({DRY:.0f}% or worse).",
        [P.bars(P.xs(dep.loc[y0:].index), P.ys(dep.loc[y0:].values), "Rain vs average", "--accent", hover="%{x}: %{y:+.0f}%<extra></extra>")],
        {"showlegend": False, "yaxis": {"title": {"text": "%"}}}, [P.hline(DRY, "--c4", "dash")])))
    names = {"rain": "Weak monsoon, low lakes (L1)", "recover": "Slow recovery after a dry year (L2)",
             "trend": "Lakes shrinking (L3)", "summer": "Big summer drawdown (L4)"}
    panels.append(P.tests_table(names, fam, adj, v))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Data:</b> JRC Global Surface Water's reservoir water extents: Landsat maps each lake every month; where cloud hides part of it, JRC fills the gap
from the lake's history of which pixels are wet at which levels. Months with more than 5% of the lake unseen are dropped anyway. Each lake is matched to its
Global Dam Watch id by the coordinates of JRC's mask, not by name. Fill = water area ÷ the largest area JRC mapped for that lake.</li>
<li><b>Rain:</b> ERA5 June–September rain at Udaipur (the Monsoon to Plate series), as % above or below the {BASE[0]}–{BASE[1]} average.</li>
<li><b>Area is not volume.</b> A lake with steep sides can lose a lot of water before its surface shrinks; Fateh Sagar and Udai Sagar are also topped up
by feeder channels, which weakens the link to local rain.</li>
<li><b>Tests</b> (fixed in <code>research/PREREGISTRATION.md</code>, Round 2 L, before the series was analysed): L1 rank correlation with years shuffled within each lake;
L2 one-sided binomial; L3 rank trend with 5-year blocks; L4 sign test. Holm correction across the four.</li></ul>""", wide=True)))

    held = [c for c in claims if c["verdict"] == "supported"]
    takeaway = (f"{len(held)} of 4 lake sayings hold up. "
                + (f"A weak monsoon does leave the lakes low (rank correlation {l1['rho']:+.2f}). " if v["rain"] == "supported" else
                   f"The link between one monsoon and the lakes is {'only partly proven' if v['rain'] == 'mixed' else 'not proven'} (rank correlation {l1['rho']:+.2f}). ")
                + (f"After a dry year, the lake was still low a year later in {l2['k']} of {l2['n']} cases." if l2["n"] else ""))
    evidence = (f"{len(df)} lake-years from four lakes, {y0}–{y1}, Landsat via JRC Global Surface Water; 4 tests, Holm-corrected; "
                f"hypotheses fixed before analysis.")
    fs = df[df["lake"] == "Fateh Sagar"].set_index("year")["post"]
    local_html = (f"<ul><li><b>Fateh Sagar</b> was {P.pct(fs.iloc[-1])} full after the {int(fs.index[-1])} monsoon; its usual level is {P.pct(fs.median())}.</li>"
                  f"<li><b>Dry years:</b> of {len(rec)} lake-years after a monsoon {abs(DRY):.0f}% or more below average, {rec_txt}. "
                  f"The run of dry monsoons from 1997 to 2002 kept the lakes low for most of a decade.</li>"
                  f"<li><b>Summer:</b> by April–May the lakes typically hold {l4['median']:.0f} points less of their area than after the monsoon.</li>"
                  f"<li><b>Pichola</b> isn't in the satellite series, so the most-asked question, whether a good monsoon fills Pichola, can't be checked here yet.</li></ul>")
    story = P.story("Every Udaipur conversation in a dry year turns to the lakes: will Pichola and Fateh Sagar fill this monsoon, and how long until "
                    "they recover? Satellites have photographed them every month since 1984.", local_html,
                    f"Udaipur's lakes: after a dry monsoon, still low a year later in {l2['k']} of {l2['n']} cases." if l2["n"] else
                    "Udaipur's lakes, month by month since 1984.")
    now = [P.now_item(f"Fateh Sagar after the {int(fs.index[-1])} monsoon", P.pct(fs.iloc[-1]),
                      f"Share of its full area under water (latest JRC data; usual {P.pct(fs.median())}).", "medium", place="udaipur")]
    return {"title": "Udaipur's Lakes", "question": "Do weak monsoons leave Udaipur's lakes low, and how long do they take to recover?",
            "story": story, "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://global-surface-water.appspot.com/'>JRC Global Surface Water</a> reservoir extents (Pekel et al. 2016; CC BY 4.0); "
                       "<a href='https://www.globaldamwatch.org/'>Global Dam Watch</a> ids; ERA5 rain via Open-Meteo.",
            "gaps": "JRC's reservoir series ends in December 2021 and doesn't include Lake Pichola. Water area is not water volume or depth. "
                    "Fateh Sagar and Udai Sagar get water from feeder channels as well as local rain.",
            "panels": panels, "claims": claims, "now": now}
