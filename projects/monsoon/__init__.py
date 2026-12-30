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

from . import official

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


UDAIPUR = (24.58, 73.71)
RAJASTHAN = [(24.58, 73.71), (26.91, 75.79), (26.24, 73.02), (28.02, 73.31), (25.18, 75.83), (26.45, 74.64), (25.75, 71.39), (26.91, 70.91),
             (27.20, 77.49), (24.88, 74.62)]   # Udaipur, Jaipur, Jodhpur, Bikaner, Kota, Ajmer, Barmer, Jaisalmer, Bharatpur, Chittorgarh


def point_rain(points, name, first=1950):
    """June–September rain totals (mm) at the given points, 1950 on (ERA5 via Open-Meteo)."""
    last = pd.Timestamp.utcnow().year - (1 if pd.Timestamp.utcnow().month < 10 else 0)
    lat = ",".join(str(a) for a, _ in points)
    lon = ",".join(str(b) for _, b in points)
    url = (f"https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date={first}-06-01&end_date={last}-09-30"
           f"&daily=precipitation_sum&timezone=Asia%2FKolkata")
    data = json.loads(S.get(url, f"openmeteo_{name}_{first}_{last}.json", max_age=30 * S.DAY, timeout=300))
    data = data if isinstance(data, list) else [data]
    tot = []
    for d in data:
        x = pd.Series(d["daily"]["precipitation_sum"], index=pd.to_datetime(d["daily"]["time"]), dtype=float)
        x = x[x.index.month.isin([6, 7, 8, 9])]
        tot.append(x.groupby(x.index.year).sum())
    mm = pd.concat(tot, axis=1).mean(axis=1)
    return mm, mm / mm.loc[1971:2020].mean() - 1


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


def cpi_log():
    """India's consumer price index (World Bank FP.CPI.TOTL, annual), as log CPI interpolated to months (each year's value
    placed at 1 July; straight lines in logs between, last slope carried one year forward). Pre-registered R2."""
    raw = json.loads(S.get("https://api.worldbank.org/v2/country/IND/indicator/FP.CPI.TOTL?format=json&per_page=200",
                           "worldbank_cpi_ind.json", max_age=30 * S.DAY))
    a = pd.Series({int(r["date"]): float(r["value"]) for r in raw[1] if r.get("value") is not None}).sort_index()
    S.log("World Bank consumer prices, India (annual)", int(a.index.max()))
    la = np.log(a)
    months = pd.date_range(f"{a.index.min()}-01-01", f"{a.index.max() + 1}-12-01", freq="MS")
    t = np.array([d.year + (d.month - 7) / 12 for d in months])
    out = np.interp(t, la.index.values.astype(float), la.values)
    slope = la.iloc[-1] - la.iloc[-2]
    out = np.where(t > la.index.max(), la.iloc[-1] + slope * (t - la.index.max()), out)
    return pd.Series(out, index=months)


def deflate(idx, lcpi):
    """Real (CPI-adjusted) log price index: subtract log CPI month by month."""
    return idx.sub(lcpi.reindex(idx.index), axis=0)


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
    return {"r": r, "lo": lo, "hi": hi, "p": T.emp_p(null, r, "less"), "n": len(d), "d": d, "null": null}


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

    # Nominal results are kept for the evidence lines; the tests use prices relative to overall inflation (pre-registered R2).
    lcpi = cpi_log()
    nom = {k: corr_test(rain, food_year_change(idx, cols, min_k=mk), "nom-" + k)
           for k, cols, mk in (("food", STAPLES, 4), ("onion", ["Onions"], 1), ("pulse", PULSES, 1))}
    idx_r = deflate(idx, lcpi)
    food = food_year_change(idx_r, STAPLES, min_k=4)
    onion = food_year_change(idx_r, ["Onions"])
    pulse = food_year_change(idx_r, PULSES)
    # Food inflation relative to its own 5-year neighbourhood: removes slow swings in general inflation.
    food_rel = food - food.rolling(5, center=True, min_periods=3).median()
    t_food, t_onion, t_pulse = corr_test(rain, food, "food"), corr_test(rain, onion, "onion"), corr_test(rain, pulse, "pulse")
    t_food_rel = corr_test(rain, food_rel, "food-rel")
    t_enso = corr_test(en, rain, "enso")
    # ---- Udaipur & Rajasthan
    ud_mm, ud = point_rain([UDAIPUR], "udaipur")
    rj_mm, rj = point_rain(RAJASTHAN, "rajasthan")
    r_ud, p_ud = T.block_trend(ud.values, seed=T.seed_for("monsoon", "udaipur-trend"))
    ud_slope = float(np.polyfit(ud.index.values, ud_mm.values, 1)[0]) * 10      # mm per decade
    t_ud_enso = corr_test(en, ud, "udaipur-enso")
    rjm = raw[raw["admin1"] == "Rajasthan"]
    rj_idx = rjm.assign(rel=rjm["lp"] - rjm.groupby("key")["lp"].transform("mean")).groupby(["commodity", "date"])["rel"].mean().unstack(0).sort_index()
    nom["rj"] = corr_test(rj, food_year_change(rj_idx, STAPLES, min_k=3), "nom-rajasthan-food")
    rj_food = food_year_change(deflate(rj_idx, lcpi), STAPLES, min_k=3)
    t_rj = corr_test(rj, rj_food, "rajasthan-food")
    dry_years = [int(y) for y in ud.index if ud[y] < -0.2]
    latest_rj = rjm["date"].max()
    rj_now = rjm[rjm["date"] == latest_rj]
    rj_prev = rjm[rjm["date"] == latest_rj - pd.DateOffset(years=1)]
    def mkt_price(df_, c):
        x = df_[(df_["commodity"] == c) & (df_["unit"] == "KG")]
        return float(np.exp(x["lp"]).median()) if len(x) else np.nan
    rj_prices = {c: (mkt_price(rj_now, c), mkt_price(rj_prev, c)) for c in ("Onions", "Tomatoes", "Potatoes", "Rice", "Wheat flour", "Lentils (moong)")}
    rj_prices = {c: v_ for c, v_ in rj_prices.items() if np.isfinite(v_[0])}
    ud_mkt = rjm[rjm["market"] == "Udaipur"]
    ud_last = ud_mkt["date"].max() if len(ud_mkt) else None
    on_pk = peak_months(idx, "Onions", [9, 10, 11, 12])
    to_pk = peak_months(idx, "Tomatoes", [6, 7, 8])

    fam = {"food": t_food["p"], "onion": t_onion["p"], "pulse": t_pulse["p"], "enso": t_enso["p"], "onion-season": on_pk["p"], "tomato-season": to_pk["p"],
           "ud-trend": p_ud, "ud-enso": t_ud_enso["p"], "rj-food": t_rj["p"]}
    adj = P.holm_family(fam)
    neg = lambda t: t["r"] < 0
    v = {"food": P.verdict(t_food["p"], adj["food"], t_food["r"] <= -0.3) if neg(t_food) else "not supported",
         "onion": P.verdict(t_onion["p"], adj["onion"], t_onion["r"] <= -0.3) if neg(t_onion) else "not supported",
         "pulse": P.verdict(t_pulse["p"], adj["pulse"], t_pulse["r"] <= -0.3) if neg(t_pulse) else "not supported",
         "enso": P.verdict(t_enso["p"], adj["enso"], t_enso["r"] <= -0.3) if neg(t_enso) else "not supported",
         "onion-season": P.verdict(on_pk["p"], adj["onion-season"], on_pk["k"] >= on_pk["n"] / 2),
         "tomato-season": P.verdict(to_pk["p"], adj["tomato-season"], to_pk["k"] >= to_pk["n"] / 2),
         "ud-trend": P.verdict(p_ud, adj["ud-trend"], r_ud <= -0.3) if r_ud < 0 else "not supported",
         "ud-enso": P.verdict(t_ud_enso["p"], adj["ud-enso"], t_ud_enso["r"] <= -0.3) if t_ud_enso["r"] < 0 else "not supported",
         "rj-food": P.verdict(t_rj["p"], adj["rj-food"], t_rj["r"] <= -0.3) if t_rj["r"] < 0 else "not supported"}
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
                f"{len(STAPLES)} staples, WFP retail prices {rng_}, relative to overall consumer prices; years shuffled, one-sided {P.fmt_p(t_food['p'])}. "
                f"Against each year's 5-year neighbourhood: {t_food_rel['r']:+.2f}. Before adjusting for inflation: {nom['food']['r']:+.2f}.",
                v["food"], "Rain and food prices", None, {"kind": "corr", "value": t_food["r"], "lo": t_food["lo"], "hi": t_food["hi"]}, null=P.null_world(t_food["null"], t_food["r"], "less", "correlation between the two, in a world where they are unrelated")),
        P.claim("mo-onion", "Onion prices spike after a bad monsoon",
                f"{LEADC('onion', t_onion)}: {ci(t_onion)} between monsoon rain and the next year's onion price change.",
                f"{t_onion['n']} years, prices relative to overall consumer prices; one-sided {P.fmt_p(t_onion['p'])}. Before adjusting for inflation: {nom['onion']['r']:+.2f}.", v["onion"], "Rain and food prices", None,
                {"kind": "corr", "value": t_onion["r"], "lo": t_onion["lo"], "hi": t_onion["hi"]}, null=P.null_world(t_onion["null"], t_onion["r"], "less", "correlation between the two, in a world where they are unrelated")),
        P.claim("mo-pulse", "Dal (pulse) prices rise after a weak monsoon",
                f"{LEADC('pulse', t_pulse)}: {ci(t_pulse)} between monsoon rain and the next year's lentil price change.",
                f"{t_pulse['n']} years, prices relative to overall consumer prices; one-sided {P.fmt_p(t_pulse['p'])}. Before adjusting for inflation: {nom['pulse']['r']:+.2f}.", v["pulse"], "Rain and food prices", None,
                {"kind": "corr", "value": t_pulse["r"], "lo": t_pulse["lo"], "hi": t_pulse["hi"]}, null=P.null_world(t_pulse["null"], t_pulse["r"], "less", "correlation between the two, in a world where they are unrelated")),
        P.claim("mo-enso", "El Niño brings a weak monsoon",
                f"{LEADC('enso', t_enso)}: {ci(t_enso)} between the June–August Niño index and monsoon rain since {int(t_enso['d'].index.min())}.",
                f"{t_enso['n']} years; one-sided {P.fmt_p(t_enso['p'])}.", v["enso"], "El Niño and the monsoon", None,
                {"kind": "corr", "value": t_enso["r"], "lo": t_enso["lo"], "hi": t_enso["hi"]}, null=P.null_world(t_enso["null"], t_enso["r"], "less", "correlation between the two, in a world where they are unrelated")),
        P.claim("mo-onion-season", "Onion prices peak every autumn",
                f"{P.LEAD[v['onion-season']]}: onions hit their yearly high in September–December in {on_pk['k']} of {on_pk['n']} years.",
                f"Against a 4-in-12 chance each year ({P.fmt_p(on_pk['p'])}).", v["onion-season"], "The price calendar", None,
                {"kind": "p", "value": on_pk["p"], "adj": adj["onion-season"]},
                null=P.coin_world(on_pk["k"], on_pk["n"], 4 / 12, "greater", "years in which onions peaked in September–December")),
        P.claim("mo-tomato-season", "Tomato prices peak in the monsoon months",
                f"{P.LEAD[v['tomato-season']]}: tomatoes hit their yearly high in June–August in {to_pk['k']} of {to_pk['n']} years.",
                f"Against a 3-in-12 chance each year ({P.fmt_p(to_pk['p'])}).", v["tomato-season"], "The price calendar", None,
                {"kind": "p", "value": to_pk["p"], "adj": adj["tomato-season"]},
                null=P.coin_world(to_pk["k"], to_pk["n"], 3 / 12, "greater", "years in which tomatoes peaked in June–August")),
    ]

    claims += [
        P.claim("mo-ud-trend", "Udaipur's monsoon is drying up",
                (f"{'No' if r_ud >= 0 else P.LEAD[v['ud-trend']] if v['ud-trend'] != 'not supported' else 'Not proven'}: Udaipur's June–September rain has "
                 f"{'risen' if ud_slope > 0 else 'fallen'} by about {abs(ud_slope):.0f} mm a decade since 1950 (normal is {ud_mm.loc[1971:2020].mean():.0f} mm), "
                 f"a rank trend of {r_ud:+.2f} — small next to the swings from one year to the next."),
                f"ERA5 rain at Udaipur, 1950–{int(ud.index.max())}; 5-year blocks shuffled, {P.fmt_p(p_ud)}.",
                v["ud-trend"], "Udaipur's monsoon, year by year", None, {"kind": "p", "value": p_ud, "adj": adj["ud-trend"]}, tags=["udaipur"]),
        P.claim("mo-ud-enso", "El Niño means a dry monsoon in Udaipur",
                f"{LEADC('ud-enso', t_ud_enso)}: {ci(t_ud_enso)} between the Jun–Aug Niño index and Udaipur's monsoon rain.",
                f"{t_ud_enso['n']} years; one-sided {P.fmt_p(t_ud_enso['p'])}.", v["ud-enso"], "Udaipur's monsoon, year by year", None,
                {"kind": "corr", "value": t_ud_enso["r"], "lo": t_ud_enso["lo"], "hi": t_ud_enso["hi"]}, tags=["udaipur"], null=P.null_world(t_ud_enso["null"], t_ud_enso["r"], "less", "correlation between the two, in a world where they are unrelated")),
        P.claim("mo-rj-food", "A weak monsoon raises food prices in Rajasthan's markets",
                f"{LEADC('rj-food', t_rj)}: {ci(t_rj)} between Rajasthan's monsoon rain and the next year's change in staple prices in Rajasthan markets.",
                f"{t_rj['n']} years, WFP markets in Rajasthan (Jaipur, Jodhpur, Kota, Udaipur and others), prices relative to overall consumer prices; one-sided {P.fmt_p(t_rj['p'])}. "
                f"Before adjusting for inflation: {nom['rj']['r']:+.2f}.",
                v["rj-food"], "Rajasthan's rain and Rajasthan's prices", None, {"kind": "corr", "value": t_rj["r"], "lo": t_rj["lo"], "hi": t_rj["hi"]}, tags=["rajasthan"], null=P.null_world(t_rj["null"], t_rj["r"], "less", "correlation between the two, in a world where they are unrelated")),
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
        "Each dot is a monsoon: rain vs normal (across) against the change in staple-food prices over the following 12 months, after overall inflation (up). "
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
    yr_ud = list(ud.index)
    panels.append(P.local(P.chart(
        "Udaipur's monsoon, year by year",
        f"June–September rain at Udaipur vs its 1971–2020 normal ({ud_mm.loc[1971:2020].mean():.0f} mm). Orange: 20%+ short — the kind of year the lakes struggle to fill. "
        "Reanalysis estimate (ERA5), not the city rain gauge.",
        [P.bars(yr_ud, P.ys(ud.values), "Rain vs normal", ["--accent-2" if x < -0.2 else "--accent" for x in ud.values],
                hover="%{x}: %{y:+.0%} vs normal<extra></extra>")],
        {"yaxis": {"tickformat": "+.0%"}, "showlegend": False}, [P.hline(0, "--line", "solid")], wide=True)))
    dr = t_rj["d"]
    panels.append(P.local(P.chart(
        "Rajasthan's rain and Rajasthan's prices",
        "Each dot is a monsoon: rain across ten Rajasthan points vs normal (across) and the change in staple prices in Rajasthan's markets over the next 12 months (up).",
        [P.points(P.ys(dr["x"].values), P.ys(np.expm1(dr["y"].values)), "Year", "--c4", size=9, text=[str(y) for y in dr.index],
                  hover="%{text}: rain %{x:+.0%}, prices %{y:+.0%}<extra></extra>")],
        {"xaxis": {"tickformat": "+.0%", "title": {"text": "Rajasthan monsoon vs normal"}}, "yaxis": {"tickformat": "+.0%", "title": {"text": "Rajasthan staple prices, next 12 months"}},
         "showlegend": False}, [P.vline(0, "--muted", "dot"), P.hline(0, "--muted", "dot")])))
    if rj_prices:
        panels.append(P.local(P.table(
            f"Rajasthan market prices, {latest_rj:%b %Y}",
            "Median retail price per kg across WFP's Rajasthan markets, and the change from a year earlier. "
            + (f"Udaipur's own series in this dataset stops in {ud_last:%b %Y}." if ud_last is not None else ""),
            ["Food", "₹ per kg", "A year earlier", "Change"],
            [[c, f"{a:.0f}", f"{b:.0f}" if np.isfinite(b) else "–", f"{a / b - 1:+.0%}" if np.isfinite(b) and b > 0 else "–"] for c, (a, b) in rj_prices.items()])))
    off_panels, off_now, off_notes = official.panels(ud_mm, rj_mm, food, corr_test)
    panels += off_panels
    names_t = {"food": "Rain → staple prices", "onion": "Rain → onion prices", "pulse": "Rain → pulse prices", "enso": "El Niño → rain",
               "onion-season": "Onion autumn peak", "tomato-season": "Tomato monsoon peak", "ud-trend": "Udaipur monsoon drying",
               "ud-enso": "El Niño → Udaipur rain", "rj-food": "Rajasthan rain → Rajasthan prices"}
    panels.append(P.tests_table(names_t, fam, adj, v))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Rain:</b> daily ERA5 precipitation (Open-Meteo) summed over June–September at 22 points spread across India, as a % departure from the 1971–2020 average. It tracks IMD's all-India figure but isn't identical.</li>
<li><b>Prices:</b> WFP retail prices from many Indian markets. Markets join and leave the panel, so each market's own price level is removed before averaging (a fixed-effects index). A 'food year' runs October to September, after the monsoon. Prices are divided by India's consumer price index (World Bank, annual, interpolated to months), so the tests ask whether food got dearer <i>relative to everything else</i>; nominal results are in each claim's evidence line.</li>
<li><b>Rain → prices:</b> correlation between rain and the next food year's average log price change; 95% bootstrap range; p-value from shuffling years. General inflation also swings over time, so a version against each year's 5-year neighbourhood is shown too.</li>
<li><b>Seasons:</b> in which month each year's price peaked, against the chance that a random month falls in the window.</li>
<li>Holm correction across {len(fam)} tests. Correlation claims use the size of the correlation (≤ −0.3) and the corrected p-value.</li>{"".join(off_notes)}</ul>""", wide=True)))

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
    last_ud = int(ud.index.max())
    local_html = (f"<p>Udaipur's {last_ud} monsoon came in at <b>{ud.iloc[-1]:+.0%}</b> against normal "
                  f"({ud_mm.iloc[-1]:.0f} mm vs {ud_mm.loc[1971:2020].mean():.0f} mm). Since 1950, {len(dry_years)} monsoons fell 20%+ short — most recently "
                  f"{', '.join(str(y) for y in dry_years[-3:])}.</p><ul>"
                  f"<li><b>Is the monsoon failing Udaipur?</b> {'Not on the evidence' if v['ud-trend'] != 'supported' else 'Yes'}: the long-run trend is {ud_slope:+.0f} mm a decade, far smaller than ordinary year-to-year swings.</li>"
                  f"<li><b>Should you watch El Niño?</b> {'Yes' if v['ud-enso'] in ('supported', 'mixed') else 'It helps only a little'} — El Niño summers {'tend to be' if t_ud_enso['r'] < 0 else 'are not reliably'} drier here (correlation {t_ud_enso['r']:+.2f}).</li>"
                  f"<li><b>Will a dry year raise your food bill?</b> " + {"supported": f"Yes: Rajasthan's staple prices rise after weak monsoons (correlation {t_rj['r']:+.2f}). ",
                     "mixed": f"Probably: in Rajasthan's own markets, staples tend to get dearer after a weak monsoon (correlation {t_rj['r']:+.2f}), but the link misses the bar once all nine tests on this page are counted. ",
                     }.get(v["rj-food"], f"Not reliably: Rajasthan's market prices track the rain only loosely ({t_rj['r']:+.2f}). ") +
                  f"The calendar is a surer guide — onions usually peak in autumn and tomatoes in the monsoon.</li></ul>")
    story = P.story("Every summer Udaipur watches the sky: a good monsoon fills Pichola and Fateh Sagar, and a weak one is supposed to make dal and onions dearer. Does the data agree?",
                    local_html, f"Udaipur's {last_ud} monsoon: {ud.iloc[-1]:+.0%} vs normal. " + ("Weak monsoons probably lift Rajasthan's food prices, but not provably." if v["rj-food"] == "mixed"
                    else "Weak monsoons lift Rajasthan's food prices." if v["rj-food"] == "supported" else "Weak monsoons don't reliably lift Rajasthan's food prices."))
    now = [P.now_item(f"Udaipur monsoon {last_ud}", f"{ud.iloc[-1]:+.0%}", f"{ud_mm.iloc[-1]:.0f} mm vs a normal {ud_mm.loc[1971:2020].mean():.0f} mm (ERA5 estimate).",
                      "medium", place="udaipur")] + [dict(n, place="india") for n in now]
    if "Onions" in rj_prices:
        a, b = rj_prices["Onions"]
        now.append(P.now_item(f"Onions in Rajasthan markets, {latest_rj:%b %Y}", f"₹{a:.0f}/kg", (f"{a / b - 1:+.0%} on a year earlier. " if np.isfinite(b) else "")
                              + "Onions usually peak in autumn.", "medium", place="rajasthan"))
    return {"title": "Monsoon to Plate", "question": "Do weak monsoons really push up food prices?", "story": story,
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://open-meteo.com/en/docs/historical-weather-api'>ERA5 rainfall via Open-Meteo</a>; "
                       "<a href='https://data.humdata.org/dataset/wfp-food-prices-for-india'>WFP food prices (HDX)</a>; <a href='https://psl.noaa.gov/data/correlation/oni.data'>NOAA ONI</a>.",
            "gaps": "IMD's official rainfall and Agmarknet mandi prices need a data.gov.in key, so a reanalysis and WFP's market prices stand in. The consumer price index used to remove inflation is annual (interpolated to months).",
            "panels": panels, "claims": claims, "now": now}
