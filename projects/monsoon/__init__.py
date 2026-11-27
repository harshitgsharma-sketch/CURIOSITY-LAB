"""Dashboard · Monsoon to Plate: do weak monsoons really push up food prices?
Monsoon rain: ERA5 reanalysis via Open-Meteo (June–September totals at points across India).
Prices: WFP retail food prices for India (HDX). El Niño: NOAA Oceanic Niño Index."""
import io
import json

import numpy as np
import pandas as pd

from shared import page as P
from shared import sources as S
from shared import stats as T

POINTS = [(28.6, 77.2), (26.9, 75.8), (26.8, 80.9), (25.6, 85.1), (24.6, 73.7), (23.3, 77.4), (23.2, 81.6), (23.3, 85.3),
          (21.2, 72.8), (21.1, 79.1), (20.3, 85.8), (19.1, 74.7), (19.9, 79.3), (17.4, 78.5), (16.7, 74.2), (15.3, 77.6),
          (13.1, 80.3), (12.3, 76.6), (10.8, 78.7), (26.2, 91.7), (22.6, 88.4), (30.9, 75.8)]
STAPLES = ["Rice", "Wheat", "Wheat flour", "Lentils", "Lentils (masur)", "Lentils (moong)", "Onions", "Potatoes", "Tomatoes", "Sugar", "Oil (mustard)", "Milk (pasteurized)"]
PULSES = ["Lentils", "Lentils (masur)", "Lentils (moong)", "Lentils (urad)", "Chickpeas"]
WFP = "https://data.humdata.org/dataset/dc663585-4b6f-46ae-a6d6-b2f3e4ea32b5/resource/3b1ff071-6b01-4998-aa62-2f3efb5d4888/download/wfp_food_prices_ind.csv"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ------------------------------------------------------------------ data

def monsoon_rain(first=1950):
    last = pd.Timestamp.utcnow().year - (1 if pd.Timestamp.utcnow().month < 10 else 0)
    lat = ",".join(str(a) for a, _ in POINTS)
    lon = ",".join(str(b) for _, b in POINTS)
    url = (f"https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date={first}-06-01&end_date={last}-09-30"
           f"&daily=precipitation_sum&timezone=Asia%2FKolkata")
    data = json.loads(S.get(url, f"openmeteo_monsoon_{first}_{last}.json", max_age=30 * S.DAY, timeout=300))
    tot = []
    for d in data:
        s = pd.Series(d["daily"]["precipitation_sum"], index=pd.to_datetime(d["daily"]["time"]), dtype=float)
        s = s[s.index.month.isin([6, 7, 8, 9])]
        tot.append(s.groupby(s.index.year).sum())
    rain = pd.concat(tot, axis=1).mean(axis=1)
    anom = rain / rain.loc[1971:2020].mean() - 1          # % departure from the 1971–2020 normal, as IMD reports it
    S.log("ERA5 monsoon rainfall (Open-Meteo)", int(anom.index.max()))
    return anom


def oni():
    raw = S.get("https://psl.noaa.gov/data/correlation/oni.data", "noaa_oni.txt", max_age=30 * S.DAY).decode()
    vals = {}
    for line in raw.splitlines()[1:]:
        p = line.split()
        if len(p) == 13 and p[0].isdigit():
            v = [float(x) for x in p[1:]]
            if all(x > -90 for x in v[5:8]):
                vals[int(p[0])] = np.mean(v[5:8])      # June–August average
    S.log("NOAA Oceanic Niño Index", max(vals))
    return pd.Series(vals)


def prices():
    df = pd.read_csv(io.BytesIO(S.get(WFP, "wfp_food_prices_ind.csv", max_age=30 * S.DAY, timeout=300)), skiprows=[1])
    df = df[(df["pricetype"] == "Retail") & (df["currency"] == "INR")].copy()
    df["date"] = pd.to_datetime(df["date"]).dt.to_period("M").dt.to_timestamp()
    df["lp"] = np.log(pd.to_numeric(df["price"], errors="coerce"))
    df = df[np.isfinite(df["lp"])]
    # National index per commodity: log price with each market's own level removed (markets enter and leave the panel).
    df["key"] = df["market_id"].astype(str) + "|" + df["commodity"] + "|" + df["unit"]
    df["rel"] = df["lp"] - df.groupby("key")["lp"].transform("mean")
    idx = df.groupby(["commodity", "date"])["rel"].mean().unstack(0).sort_index()
    S.log("WFP retail food prices, India", df["date"].max())
    return idx, df


def food_year_change(idx, cols, first=2001, min_k=1):
    """Price change over the 12 months after each monsoon (Oct y – Sep y+1 vs Oct y-1 – Sep y): each commodity's
    change where both food years have 9+ months of data, averaged over the commodities available (at least min_k)."""
    sub = idx[[c for c in cols if c in idx]]
    fy = sub.index.year - (sub.index.month < 10)
    m = sub.groupby(fy).mean().where(sub.groupby(fy).count() >= 9)
    ch = m.diff()
    out = ch.mean(axis=1).where(ch.notna().sum(axis=1) >= min_k)
    return out.dropna().loc[first:]


def corr_test(x, y, label, n=10000):
    d = pd.concat([x, y], axis=1, keys=["x", "y"]).dropna()
    r, lo, hi = T.bootstrap_corr(d["x"], d["y"], seed=T.seed_for("monsoon", label))
    rng = np.random.default_rng(T.seed_for("monsoon", label, "p"))
    null = [np.corrcoef(d["x"].values, rng.permutation(d["y"].values))[0, 1] for _ in range(n)]
    return {"r": r, "lo": lo, "hi": hi, "p": T.emp_p(null, r, "less"), "n": len(d), "d": d}


def peak_months(idx, commodity, months):
    s = idx[commodity].dropna()
    s = s[s.groupby(s.index.year).transform("count") >= 10]
    top = s.groupby(s.index.year).idxmax().dt.month
    k = int(top.isin(months).sum())
    return {"k": k, "n": len(top), "p": T.binom_p(k, len(top), len(months) / 12, "greater"),
            "profile": (s - s.groupby(s.index.year).transform("mean")).groupby(s.index.month).mean()}


# ------------------------------------------------------------------ page

def build():
    rain = monsoon_rain()
    en = oni()
    idx, raw = prices()

    food = food_year_change(idx, STAPLES, min_k=4)
    onion = food_year_change(idx, ["Onions"])
    pulse = food_year_change(idx, PULSES)
    # Food inflation relative to its own 5-year neighbourhood: removes slow swings in general inflation.
    food_rel = food - food.rolling(5, center=True, min_periods=3).median()
    t_food, t_onion, t_pulse = corr_test(rain, food, "food"), corr_test(rain, onion, "onion"), corr_test(rain, pulse, "pulse")
    t_food_rel = corr_test(rain, food_rel, "food-rel")
    t_enso = corr_test(en, rain, "enso")
    on_pk = peak_months(idx, "Onions", [9, 10, 11, 12])
    to_pk = peak_months(idx, "Tomatoes", [6, 7, 8])

    fam = {"food": t_food["p"], "onion": t_onion["p"], "pulse": t_pulse["p"], "enso": t_enso["p"], "onion-season": on_pk["p"], "tomato-season": to_pk["p"]}
    adj = P.holm_family(fam)
    neg = lambda t: t["r"] < 0
    v = {"food": P.verdict(t_food["p"], adj["food"], t_food["r"] <= -0.3) if neg(t_food) else "not supported",
         "onion": P.verdict(t_onion["p"], adj["onion"], t_onion["r"] <= -0.3) if neg(t_onion) else "not supported",
         "pulse": P.verdict(t_pulse["p"], adj["pulse"], t_pulse["r"] <= -0.3) if neg(t_pulse) else "not supported",
         "enso": P.verdict(t_enso["p"], adj["enso"], t_enso["r"] <= -0.3) if neg(t_enso) else "not supported",
         "onion-season": P.verdict(on_pk["p"], adj["onion-season"], on_pk["k"] >= on_pk["n"] / 2),
         "tomato-season": P.verdict(to_pk["p"], adj["tomato-season"], to_pk["k"] >= to_pk["n"] / 2)}
    dry = rain[rain < -0.1].index
    dry_food = food.reindex(dry).dropna()
    wet_food = food.reindex(rain[rain >= -0.1].index).dropna()
    rng_ = f"{food.index.min()}–{food.index.max()}"
    ci = lambda t: f"correlation {t['r']:+.2f} (95% range {t['lo']:+.2f} to {t['hi']:+.2f})"
    # Standards: when a correlation's interval includes zero, the honest word is "uncertain", not "no".
    LEADC = lambda k, t: ("Uncertain" if v[k] == "not supported" and t["lo"] < 0 < t["hi"] else P.LEAD[v[k]])
    claims = [
        P.claim("mo-food", "A weak monsoon pushes up food prices",
                f"{LEADC('food', t_food)}: across {t_food['n']} monsoons, rain and the next year's change in staple-food prices show {ci(t_food)}. "
                f"After dry monsoons (10%+ below normal) staples rose {np.expm1(dry_food.mean()):+.0%} on average vs {np.expm1(wet_food.mean()):+.0%} otherwise.",
                f"{len(STAPLES)} staples, WFP retail prices {rng_}; years shuffled, one-sided {P.fmt_p(t_food['p'])}. Against each year's 5-year neighbourhood: {t_food_rel['r']:+.2f}.",
                v["food"], "Rain and food prices", None, {"kind": "corr", "value": t_food["r"], "lo": t_food["lo"], "hi": t_food["hi"]}),
        P.claim("mo-onion", "Onion prices spike after a bad monsoon",
                f"{LEADC('onion', t_onion)}: {ci(t_onion)} between monsoon rain and the next year's onion price change.",
                f"{t_onion['n']} years; one-sided {P.fmt_p(t_onion['p'])}.", v["onion"], "Rain and food prices", None,
                {"kind": "corr", "value": t_onion["r"], "lo": t_onion["lo"], "hi": t_onion["hi"]}),
        P.claim("mo-pulse", "Dal (pulse) prices rise after a weak monsoon",
                f"{LEADC('pulse', t_pulse)}: {ci(t_pulse)} between monsoon rain and the next year's lentil price change.",
                f"{t_pulse['n']} years; one-sided {P.fmt_p(t_pulse['p'])}.", v["pulse"], "Rain and food prices", None,
                {"kind": "corr", "value": t_pulse["r"], "lo": t_pulse["lo"], "hi": t_pulse["hi"]}),
        P.claim("mo-enso", "El Niño brings a weak monsoon",
                f"{LEADC('enso', t_enso)}: {ci(t_enso)} between the June–August Niño index and monsoon rain since {int(t_enso['d'].index.min())}.",
                f"{t_enso['n']} years; one-sided {P.fmt_p(t_enso['p'])}.", v["enso"], "El Niño and the monsoon", None,
                {"kind": "corr", "value": t_enso["r"], "lo": t_enso["lo"], "hi": t_enso["hi"]}),
        P.claim("mo-onion-season", "Onion prices peak every autumn",
                f"{P.LEAD[v['onion-season']]}: onions hit their yearly high in September–December in {on_pk['k']} of {on_pk['n']} years.",
                f"Against a 4-in-12 chance each year ({P.fmt_p(on_pk['p'])}).", v["onion-season"], "The price calendar", None,
                {"kind": "p", "value": on_pk["p"], "adj": adj["onion-season"]}),
        P.claim("mo-tomato-season", "Tomato prices peak in the monsoon months",
                f"{P.LEAD[v['tomato-season']]}: tomatoes hit their yearly high in June–August in {to_pk['k']} of {to_pk['n']} years.",
                f"Against a 3-in-12 chance each year ({P.fmt_p(to_pk['p'])}).", v["tomato-season"], "The price calendar", None,
                {"kind": "p", "value": to_pk["p"], "adj": adj["tomato-season"]}),
    ]

    panels = []
    last_rain_y = int(rain.index.max())
    latest = idx.dropna(how="all").index.max()
    yoy = {c: float(np.expm1(idx.loc[latest, c] - idx.loc[latest - pd.DateOffset(years=1), c]))
           for c in ("Onions", "Tomatoes", "Rice", "Lentils (masur)") if c in idx and np.isfinite(idx.loc[latest, c]) and (latest - pd.DateOffset(years=1)) in idx.index and np.isfinite(idx.loc[latest - pd.DateOffset(years=1), c])}
    tiles = [{"value": f"{rain.iloc[-1]:+.0%}", "label": f"Monsoon {last_rain_y} rain vs the 1971–2020 normal (ERA5)"},
             {"value": f"{en.iloc[-1]:+.1f}", "label": f"Niño index, Jun–Aug {int(en.index.max())} (above +0.5 = El Niño)"}]
    tiles += [{"value": f"{x:+.0%}", "label": f"{c} price, {latest:%b %Y} vs a year earlier"} for c, x in yoy.items()]
    panels.append(P.current(P.tiles("Latest readings", "Rain is a reanalysis estimate, not IMD's official figure; prices are WFP's market averages.", tiles, wide=True)))
    d = t_food["d"]
    panels.append(P.key(P.chart(
        "Rain and food prices",
        "Each dot is a monsoon: rain vs normal (across) against the change in staple-food prices over the following 12 months (up). "
        "A weak-monsoon effect would slope down from left to right.",
        [P.points(P.ys(d["x"].values), P.ys(np.expm1(d["y"].values)), "Monsoon year", "--accent", size=9, text=[str(y) for y in d.index],
                  hover="%{text}: rain %{x:+.0%}, prices %{y:+.0%}<extra></extra>")],
        {"xaxis": {"tickformat": "+.0%", "title": {"text": "monsoon rain vs normal"}}, "yaxis": {"tickformat": "+.0%", "title": {"text": "staple prices, next 12 months"}}, "showlegend": False},
        [P.vline(0, "--muted", "dot"), P.hline(0, "--muted", "dot")])))
    de = t_enso["d"]
    panels.append(P.key(P.chart(
        "El Niño and the monsoon",
        "Each dot is a year: June–August Niño index (across; right = El Niño) against monsoon rain vs normal (up).",
        [P.points(P.ys(de["x"].values), P.ys(de["y"].values), "Year", "--c4", size=7, text=None, hover="Niño %{x:+.1f}, rain %{y:+.0%}<extra></extra>")],
        {"xaxis": {"title": {"text": "Niño index (Jun–Aug)"}}, "yaxis": {"tickformat": "+.0%", "title": {"text": "monsoon rain vs normal"}}, "showlegend": False},
        [P.vline(0.5, "--muted", "dot"), P.hline(0, "--muted", "dot")])))
    panels.append(P.key(P.chart(
        "The price calendar",
        "Average price by month relative to that year's average (onions and tomatoes), all years pooled.",
        [P.line(MONTHS, P.ys(np.expm1(on_pk["profile"].values)), "Onions", "--accent", mode="lines+markers", marker={"size": 6}),
         P.line(MONTHS, P.ys(np.expm1(to_pk["profile"].values)), "Tomatoes", "--accent-2", mode="lines+markers", marker={"size": 6})],
        {"yaxis": {"tickformat": "+.0%"}}, [P.hline(0, "--line", "solid")])))
    panels.append(P.support(P.chart(
        "Monsoon rain since 1950",
        "June–September rain at 22 points across India vs the 1971–2020 normal (ERA5 reanalysis). IMD calls ±10% 'normal'.",
        [P.bars(P.xs(rain.index), P.ys(rain.values), "Rain vs normal", ["--accent-2" if x < -0.1 else "--accent" for x in rain.values], hover="%{x}: %{y:+.0%}<extra></extra>")],
        {"yaxis": {"tickformat": "+.0%"}, "showlegend": False}, [P.hline(-0.1, "--muted", "dash"), P.hline(0.1, "--muted", "dash")], wide=True)))
    names_t = {"food": "Rain → staple prices", "onion": "Rain → onion prices", "pulse": "Rain → pulse prices", "enso": "El Niño → rain",
               "onion-season": "Onion autumn peak", "tomato-season": "Tomato monsoon peak"}
    panels.append(P.tests_table(names_t, fam, adj, v))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Rain:</b> daily ERA5 precipitation (Open-Meteo) summed over June–September at 22 points spread across India, as a % departure from the 1971–2020 average. It tracks IMD's all-India figure but isn't identical.</li>
<li><b>Prices:</b> WFP retail prices from many Indian markets. Markets join and leave the panel, so each market's own price level is removed before averaging (a fixed-effects index). A 'food year' runs October to September, after the monsoon.</li>
<li><b>Rain → prices:</b> correlation between rain and the next food year's average log price change; 95% bootstrap range; p-value from shuffling years. General inflation also swings over time, so a version against each year's 5-year neighbourhood is shown too.</li>
<li><b>Seasons:</b> in which month each year's price peaked, against the chance that a random month falls in the window.</li>
<li>Holm correction across {len(fam)} tests. Correlation claims use the size of the correlation (≤ −0.3) and the corrected p-value.</li></ul>""", wide=True)))

    holds = [c for c in claims if c["verdict"] == "supported"]
    parts = []
    parts.append(("Weak monsoons do lift food prices" if v["food"] == "supported" else
                  "Weak monsoons only loosely track food prices" if v["food"] == "mixed" else "Monsoon rain barely predicts next year's food prices")
                 + f" ({t_food['r']:+.2f}).")
    if v["enso"] in ("supported", "mixed"):
        parts.append(f"El Niño years do tend to bring weaker monsoons ({t_enso['r']:+.2f}).")
    seas = [n for k, n in (("onion-season", "onions peak in autumn"), ("tomato-season", "tomatoes peak in the monsoon")) if v[k] == "supported"]
    if seas:
        parts.append("The price calendar is more reliable than the rain: " + " and ".join(seas) + ".")
    takeaway = " ".join(parts)
    evidence = f"{len(raw):,} market prices and {len(rain)} monsoons; {len(holds)} of {len(claims)} claims hold up after correcting for {len(fam)} tests."
    now = [P.now_item(f"Monsoon {last_rain_y}", f"{rain.iloc[-1]:+.0%}", "Rain vs the 1971–2020 normal (ERA5 estimate).", "medium", "India")]
    now += [P.now_item(f"{c} price vs a year ago", f"{x:+.0%}", f"{latest:%b %Y}, WFP market average.", "low", "India") for c, x in list(yoy.items())[:2]]
    return {"title": "Monsoon to Plate", "question": "Do weak monsoons really push up food prices?",
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://open-meteo.com/en/docs/historical-weather-api'>ERA5 rainfall via Open-Meteo</a>; "
                       "<a href='https://data.humdata.org/dataset/wfp-food-prices-for-india'>WFP food prices (HDX)</a>; <a href='https://psl.noaa.gov/data/correlation/oni.data'>NOAA ONI</a>.",
            "gaps": "IMD's official rainfall and Agmarknet mandi prices need a data.gov.in key, so a reanalysis and WFP's market prices stand in. Prices are nominal (not adjusted for overall inflation).",
            "panels": panels, "claims": claims, "now": now}
