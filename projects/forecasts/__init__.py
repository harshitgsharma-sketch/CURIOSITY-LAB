"""Across dashboards · Forecast Ledger: predictions made before the data exist, scored when they arrive, and
backtested ('hindcast') as if they had been made every past year with only the data available then.

Pre-registered in research/PREREGISTRATION.md (idea 2). The ledger (forecasts/ledger.json) is append-only.
"""
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy import stats as st

from shared import forecast as F
from shared import page as P
from shared import sources as S

Z = F.Z80
ROUND2 = ("udaipur-rain-v2", "udaipur-first40", "udaipur-onset", "udaipur-lakes")      # registered 2026-12-29/30 (round 2)


# ------------------------------------------------------------------ observed series (one value per period)

def ipl_seasons():
    from projects.cricket import analysis as A
    from projects.cricket import data as CD
    M = A.prepare(CD.load())
    s = M[(M["comp"] == "IPL") & M["decided"]]
    toss = s.groupby("year")["toss_won"].agg(["mean", "size"])
    c = s[s["clean_limited"]].groupby("year")["chase_won"].agg(["mean", "size"])
    last_match = M.loc[M["comp"] == "IPL", "date"].max()
    now = datetime.now(timezone.utc)
    complete = [y for y in toss.index if y < now.year or (now.month, now.day) >= (6, 15)]
    return toss.loc[complete], c.loc[complete]


def quakes_year():
    from projects.earth import catalogue, decluster
    q = catalogue(5.0)
    last = int(q["time"].dt.year.max()) - 1
    m6 = q[(q["mag"] >= 6.0) & (q["time"].dt.year <= last)].reset_index(drop=True)
    m6 = m6[decluster(m6)]
    return m6["time"].dt.year.value_counts().reindex(range(int(q["time"].dt.year.min()), last + 1), fill_value=0).sort_index().astype(float)


def udaipur_rain():
    from projects.monsoon import UDAIPUR, point_rain
    mm, _ = point_rain([UDAIPUR], "udaipur")
    return mm.astype(float)


def udaipur_lakes():
    """F4: average Oct–Nov fill of Fateh Sagar, Udai Sagar, Jaisamand and Rajsamand (years with at least three lakes seen)."""
    from projects.lakes import data as LD, panel_frame, rain_departure
    df = panel_frame(LD.lakes(), rain_departure()[0])
    g = df.groupby("year")["post"].agg(["mean", "size"])
    return g.loc[g["size"] >= 3, "mean"].astype(float)


def _udaipur_daily():
    from projects.heat import data as HD
    return HD.era5()


def udaipur_first40():
    """F1: day of the year ERA5 at Udaipur first reaches 40 °C; 182 (30 June) if it doesn't by then. Complete Jan–Jun years only."""
    from projects.heat import complete_years
    df = _udaipur_daily()
    yrs = complete_years(df, "tmax", range(1, 7))
    hot = df[(df["tmax"] >= 40) & (df.index.month <= 6)]
    first = hot.groupby(hot.index.year).apply(lambda g: g.index.min().dayofyear)
    return first.reindex(yrs).fillna(182).astype(float)


def onset_day(rain, year):
    """F2: first day from 1 June with >= 1 mm whose 5-day total >= 25 mm and no 10-day spell under 5 mm in the next 30 days;
    day 243 (31 August) if none. rain: daily Series."""
    r = rain[(rain.index >= f"{year}-06-01") & (rain.index <= f"{year}-10-31")].fillna(0)
    v = r.values
    last = int(np.flatnonzero(r.index <= pd.Timestamp(f"{year}-08-31"))[-1])
    for i in range(last + 1):
        if v[i] >= 1 and v[i:i + 5].sum() >= 25:
            nxt = v[i + 1:i + 31]
            spells = [nxt[j:j + 10].sum() for j in range(0, len(nxt) - 9)]
            if spells and min(spells) >= 5:
                return float(r.index[i].dayofyear)
    return float(pd.Timestamp(f"{year}-08-31").dayofyear)


def udaipur_onset():
    from projects.heat import complete_years
    df = _udaipur_daily()
    yrs = [y for y in complete_years(df, "rain", [6, 7, 8, 9, 10])]
    return pd.Series({y: onset_day(df["rain"], y) for y in yrs}, dtype=float)


def oni_mam():
    raw = S.get("https://psl.noaa.gov/data/correlation/oni.data", "noaa_oni.txt", max_age=30 * S.DAY).decode()
    vals = {}
    for line in raw.splitlines()[1:]:
        p = line.split()
        if len(p) == 13 and p[0].isdigit():
            v = [float(x) for x in p[1:]]
            if all(x > -90 for x in v[2:5]):
                vals[int(p[0])] = float(np.mean(v[2:5]))     # March–May: known before the monsoon starts
    return pd.Series(vals)


def satellites_year():
    from projects.orbit import satcat
    df = satcat()
    last = int(df["launch"].max().year) - 1
    s = df[df["OBJECT_TYPE"] == "PAY"]["launch"].dt.year.value_counts().sort_index()
    return s.loc[1990:last].astype(float)


def udaipur_interest():
    from projects.hype import data as HD
    v = HD.article("Udaipur")
    df = pd.DataFrame({"v": v})
    df["ty"] = df.index.year - (df.index.month < 4)              # tourist year: April to March
    df["peak"] = df.index.month.isin([10, 11, 12, 1, 2, 3])
    g = df.groupby(["ty", "peak"])["v"].agg(["mean", "count"]).unstack()
    ok = (g[("count", True)] >= 170) & (g[("count", False)] >= 170)
    return (g[("mean", True)] / g[("mean", False)])[ok].astype(float)


def reelection():
    from projects.incumbency import data as ID
    df = ID.load()
    inc = df[df["Incumbent"] & (df["Year"] >= 1967) & df["Year"].isin(df.groupby("Year").size().loc[lambda x: x > 500].index)]
    return inc.groupby("Year")["won"].mean().astype(float)


# ------------------------------------------------------------------ methods (each sees only `past`)

def lognormal_all(past):
    """A2: log-normal predictive interval from every period so far, with the t-quantile and sqrt(1 + 1/n) for estimating
    the mean and spread (the climatology's middle-80% range is too narrow for Udaipur's swings)."""
    x = np.log(np.maximum(past.values.astype(float), 1))
    n = len(x)
    m, sd = float(x.mean()), float(x.std(ddof=1))
    q = float(st.t.ppf(0.9, n - 1)) * sd * np.sqrt(1 + 1 / n)
    return float(np.exp(m)), float(np.exp(m - q)), float(np.exp(m + q))


def binomial_half(n_games):
    def f(past):
        n = n_games(past)
        sd = np.sqrt(0.25 / n)
        return 0.5, 0.5 - Z * sd, 0.5 + Z * sd
    return f


def trailing_mean(k, games=None):
    """Trailing k-period mean; spread = between-period SD of the trailing window, inflated for estimating the mean."""
    def f(past):
        w = past.iloc[-k:]
        sd = np.std(past.iloc[-max(k, 8):], ddof=1) * np.sqrt(1 + 1 / len(w))
        return float(w.mean()), float(w.mean() - Z * sd), float(w.mean() + Z * sd)
    return f


def long_run_mean(past):
    sd = np.std(past, ddof=1) * np.sqrt(1 + 1 / len(past))
    return float(past.mean()), float(past.mean() - Z * sd), float(past.mean() + Z * sd)


def negbin(window=30):
    def f(past):
        w = past.iloc[-window:]
        m, v = float(w.mean()), float(w.var(ddof=1))
        if v <= m:
            return float(m), float(st.poisson.ppf(0.1, m)), float(st.poisson.ppf(0.9, m))
        r = m * m / (v - m)
        p = r / (r + m)
        return m, float(st.nbinom.ppf(0.1, r, p)), float(st.nbinom.ppf(0.9, r, p))
    return f


def poisson(window=30):
    def f(past):
        m = float(past.iloc[-window:].mean())
        return m, float(st.poisson.ppf(0.1, m)), float(st.poisson.ppf(0.9, m))
    return f


def climatology(window=30):
    def f(past):
        w = past.iloc[-window:]
        return float(w.median()), float(w.quantile(0.1)), float(w.quantile(0.9))
    return f


def with_oni(oni, window=30):
    """Rain regressed on March–May ONI over the trailing window; interval from residual quantiles."""
    def f(past):
        w = past.iloc[-window:]
        x = oni.reindex(w.index)
        ok = x.notna()
        yr = int(past.index[-1]) + 1
        if ok.sum() < 15 or yr not in oni.index:
            return None
        b = np.polyfit(x[ok].values, w[ok].values, 1)
        res = w[ok].values - np.polyval(b, x[ok].values)
        pt = float(np.polyval(b, oni[yr]))
        return pt, pt + float(np.quantile(res, 0.1)), pt + float(np.quantile(res, 0.9))
    return f


def loglinear(k=5):
    """Exponential trend over the last k periods; interval from the method's own past one-step log errors."""
    def point(past, to=None):
        w = past.iloc[-k:]
        b = np.polyfit(w.index.values.astype(float), np.log(np.maximum(w.values, 1)), 1)
        return float(np.exp(np.polyval(b, float(to if to is not None else past.index[-1] + 1))))

    def f(past, to=None):
        errs = []
        for i in range(k + 3, len(past)):
            errs.append(np.log(max(past.iloc[i], 1)) - np.log(point(past.iloc[:i])))
        h = 1 if to is None else int(to) - int(past.index[-1])
        sd = (np.std(errs[-15:], ddof=1) if len(errs) >= 5 else 0.3) * np.sqrt(h)   # a forecast further ahead is less certain
        pt = point(past, to)
        return pt, pt * float(np.exp(-Z * sd)), pt * float(np.exp(Z * sd))
    return f


def last_value(past):
    ch = np.diff(np.log(np.maximum(past.values, 1)))[-15:]
    sd = np.std(ch, ddof=1)
    pt = float(past.iloc[-1])
    return pt, pt * float(np.exp(-Z * sd)), pt * float(np.exp(Z * sd))


# ------------------------------------------------------------------ targets

def targets():
    toss, chase = ipl_seasons()
    oni = oni_mam()
    rain = udaipur_rain()
    T = []
    n_toss = lambda past: float(toss["size"].reindex(past.index).iloc[-1])
    n_chase = lambda past: float(chase["size"].reindex(past.index).iloc[-1])
    T.append({"id": "ipl-toss", "starts": "03-15", "name": "IPL: share of matches won by the toss winner", "obs": toss["mean"], "fmt": "{:.1%}",
              "method": binomial_half(n_toss), "method_name": "50% ± coin-flip spread for a season of the last season's length",
              "bench": None, "pred": "coverage between 70% and 90%", "check": lambda h: 0.7 <= h["coverage"] <= 0.9, "period_word": "season",
              "resolves": lambda p: f"{p}-06-15"})
    T.append({"id": "ipl-chase", "starts": "03-15", "name": "IPL: share of games won by the chasing side", "obs": chase["mean"], "fmt": "{:.1%}",
              "method": trailing_mean(5), "method_name": "average of the last 5 seasons ± season-to-season spread",
              "bench": long_run_mean, "pred": "no skill over the long-run average (skill ≤ 0)", "check": lambda h: not (h["skill"] > 0 and h["skill_p"] < 0.05),
              "period_word": "season", "resolves": lambda p: f"{p}-06-15"})
    T.append({"id": "quakes-m6", "starts": "01-01", "name": "Independent M6+ earthquakes worldwide in a year", "obs": quakes_year(), "fmt": "{:.0f}",
              "method": negbin(), "method_name": "negative binomial fitted to the last 30 years (allows for clustered years)",
              "bench": poisson(), "pred": "negative-binomial coverage closer to 80% than Poisson's",
              "check": lambda h: abs(h["coverage"] - 0.8) < abs(h["b_coverage"] - 0.8), "period_word": "year",
              "resolves": lambda p: f"{int(p) + 1}-01-15"})
    T.append({"id": "udaipur-rain", "starts": "06-01", "name": "Udaipur June–September rain (mm)", "obs": rain, "fmt": "{:.0f} mm",
              "method": climatology(), "method_name": "middle 80% of the last 30 monsoons", "bench": None,
              "pred": "coverage between 70% and 90%", "check": lambda h: 0.7 <= h["coverage"] <= 0.9, "period_word": "monsoon",
              "resolves": lambda p: f"{p}-10-15", "local": True})
    T.append({"id": "udaipur-rain-v2", "starts": "06-01", "name": "Udaipur June–September rain (mm), round-2 method", "obs": rain, "fmt": "{:.0f} mm",
              "method": lognormal_all, "method_name": "log-normal range from every monsoon since 1950, widened for small samples (round 2)", "bench": climatology(),
              "pred": "coverage between 70% and 90%", "check": lambda h: 0.7 <= h["coverage"] <= 0.9, "period_word": "monsoon", "min_hist": 30,
              "resolves": lambda p: f"{p}-10-15", "local": True})
    T.append({"id": "udaipur-first40", "starts": "01-01", "name": "Udaipur's first 40 °C day (day of the year)", "obs": udaipur_first40(), "fmt": "day {:.0f}",
              "method": climatology(), "method_name": "middle 80% of the last 30 years (ERA5; 182 = none by 30 June)", "bench": None,
              "pred": "coverage between 70% and 90%", "check": lambda h: 0.7 <= h["coverage"] <= 0.9, "period_word": "year", "min_hist": 30,
              "resolves": lambda p: f"{p}-07-15", "local": True})
    T.append({"id": "udaipur-onset", "starts": "06-01", "name": "Udaipur monsoon onset that sticks (day of the year)", "obs": udaipur_onset(), "fmt": "day {:.0f}",
              "method": climatology(), "method_name": "middle 80% of the last 30 monsoons (ERA5 rain; not IMD's declared date)", "bench": None,
              "pred": "coverage between 70% and 90%", "check": lambda h: 0.7 <= h["coverage"] <= 0.9, "period_word": "monsoon", "min_hist": 30,
              "resolves": lambda p: f"{p}-11-15", "local": True})
    T.append({"id": "udaipur-lakes", "starts": "10-01", "name": "Udaipur's four lakes: average October–November fill (% of full area)", "obs": udaipur_lakes(),
              "fmt": "{:.0%}", "method": climatology(), "method_name": "middle 80% of the last 30 years (JRC Landsat water area; resolves only once JRC publishes that October–November, its release now ends in 2021)", "bench": None,
              "pred": "coverage between 70% and 90%", "check": lambda h: 0.7 <= h["coverage"] <= 0.9, "period_word": "year", "min_hist": 10,
              "resolves": lambda p: f"{int(p) + 1}-12-31", "local": True})
    T.append({"id": "udaipur-rain-enso", "name": "Udaipur monsoon rain, using spring El Niño (March–May ONI)", "obs": rain.loc[1951:], "fmt": "{:.0f} mm",
              "method": with_oni(oni), "method_name": "regression on March–May Niño index over the last 30 monsoons",
              "bench": climatology(), "pred": "no skill over climatology (spring predictability barrier)",
              "check": lambda h: not (h["skill"] > 0 and h["skill_p"] < 0.05), "period_word": "monsoon", "hindcast_only": True, "local": True})
    T.append({"id": "satellites", "starts": "01-01", "name": "New satellites (payloads) launched in a year", "obs": satellites_year(), "fmt": "{:,.0f}",
              "method": loglinear(), "horizon": True, "method_name": "exponential trend over the last 5 years ± its own past errors",
              "bench": last_value, "pred": "skill over 'same as last year' (skill > 0)", "check": lambda h: h["skill"] > 0,
              "period_word": "year",
              "resolves": lambda p: f"{int(p) + 1}-02-01"})
    T.append({"id": "udaipur-interest", "starts": "04-01", "name": "Wikipedia interest in Udaipur: tourist season (Oct–Mar) vs the rest of the year", "obs": udaipur_interest(),
              "fmt": "{:.2f}×", "method": trailing_mean(4), "method_name": "average of the last 4 years ± year-to-year spread", "bench": None,
              "pred": "coverage between 70% and 90%", "check": lambda h: 0.7 <= h["coverage"] <= 0.9, "period_word": "tourist year", "plural": "tourist years (April–March)", "min_hist": 4,
              "resolves": lambda p: f"{int(p) + 1}-04-10", "local": True})
    T.append({"id": "reelection", "starts": "04-01", "name": "Sitting MPs' re-election rate at a Lok Sabha election", "obs": reelection(), "fmt": "{:.0%}",
              "method": trailing_mean(4), "method_name": "average of the last 4 elections ± election-to-election spread", "bench": long_run_mean,
              "pred": "descriptive (too few elections)", "check": None, "period_word": "election", "min_hist": 5,
              "resolves": lambda p: f"{p}-06-15", "descriptive": True})
    return T


# ------------------------------------------------------------------ page

def build():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ledger = F.load()
    res = []
    for t in targets():
        obs = t["obs"].dropna().sort_index()
        rows, h = F.hindcast(obs, t["method"], t["bench"], min_hist=t.get("min_hist", 8))
        live = None
        if not t.get("hindcast_only"):
            last = int(obs.index[-1])
            # Resolve open forecasts whose period is now in the data.
            for e in ledger:
                if e["target"] == t["id"] and e.get("outcome") is None and int(e["period"]) in obs.index:
                    F.resolve(ledger, t["id"], e["period"], float(obs.loc[int(e["period"])]), today)
            # The forecast is for the first period after the data that has not started yet (never one under way).
            nxt = last + 1
            while f"{nxt}-{t['starts']}" <= today or (t["id"] == "reelection" and nxt % 5 != 4):
                nxt += 1
            f = t["method"](obs, to=nxt) if t.get("horizon") else t["method"](obs)
            if f is not None:
                entry = {"target": t["id"], "name": t["name"], "period": nxt, "made_on": today, "data_to": str(last), "method": t["method_name"],
                         "point": round(f[0], 6), "lo": round(f[1], 6), "hi": round(f[2], 6), "resolves_after": t["resolves"](nxt), "outcome": None}
                F.add(ledger, entry)
            live = next((e for e in ledger if e["target"] == t["id"] and int(e["period"]) == nxt), None)
        res.append({"t": t, "rows": rows, "h": h, "live": live})
    F.save(ledger)

    # ---- per-target verdicts on the pre-registered hindcast hypotheses
    testable = [r for r in res if r["h"] and r["t"]["check"] is not None]
    claims = []
    # The pooled round-1 claim keeps its round-1 targets; round-2 targets are judged on their own (PREREGISTRATION, deviations 2026-12-29).
    skip = ("udaipur-rain-enso",) + ROUND2
    pooled_rows = [x for r in testable for x in r["rows"] if r["t"]["id"] not in skip]
    n_targets = len([r for r in testable if r["t"]["id"] not in skip])
    k = int(sum(x["covered"] for x in pooled_rows))
    n = len(pooled_rows)
    pooled = k / n if n else np.nan
    p_pooled = float(st.binomtest(k, n, 0.8).pvalue) if n else np.nan
    v_pooled = "supported" if 0.7 <= pooled <= 0.9 else "not supported"
    claims.append(P.claim("fc-calibrated", "Our 80% forecast ranges are honest: they contain the outcome about 80% of the time",
                          f"{'Yes' if v_pooled == 'supported' else 'No'}: backtested across {n_targets} targets, the ranges caught the real outcome "
                          f"{P.pct(pooled)} of the time ({k} of {n}); 70–90% counts as honest.",
                          f"Each forecast made with only the data available at the time; exact binomial test against 80%, {P.fmt_p(p_pooled)}.",
                          v_pooled, "How often the ranges caught the outcome", None,
                          {"kind": "share", "value": pooled, "lo": st.beta.ppf(0.025, k, n - k + 1) if n else None,
                           "hi": st.beta.ppf(0.975, k + 1, n - k) if n else None, "label": "coverage"}, tags=["meta"]))
    for r in testable:
        t, h = r["t"], r["h"]
        ok = bool(t["check"](h))
        sk = f" Skill vs benchmark {h['skill']:+.0%} (sign test {P.fmt_p(h['skill_p'])})." if "skill" in h else ""
        claims.append(P.claim(f"fc-{t['id']}", f"Forecast check: {t['name']} — {t['pred']}",
                              f"{'As predicted' if ok else 'Not as predicted'}: backtest coverage {P.pct(h['coverage'])} over {h['n']} {t.get('plural', t['period_word'] + 's')}.{sk}"
                              + (f" Benchmark coverage {P.pct(h['b_coverage'])}." if "b_coverage" in h else ""),
                              f"Method: {t['method_name']}.", "supported" if ok else "not supported", "Every forecast, backtested", None,
                              {"kind": "share", "value": h["coverage"], "label": "coverage"}, tags=(["udaipur"] if t.get("local") else []) + ["meta"]))
    # ---- panels
    panels = []
    open_ = [e for e in ledger if e.get("outcome") is None]
    done = [e for e in ledger if e.get("outcome") is not None]
    fmt = {r["t"]["id"]: r["t"]["fmt"] for r in res}
    f_ = lambda tid, x: fmt.get(tid, "{:.2f}").format(x)
    panels.append(P.current(P.table(
        "Open forecasts",
        "Written down on the date shown, before the outcome existed. They are never edited; when the data arrive the site scores them automatically.",
        ["Forecast", "For", "Made on (data to)", "Best guess", "80% range", "Resolves after"],
        [[e["name"], str(e["period"]), f"{e['made_on']} ({e['data_to']})", f_(e["target"], e["point"]), f"{f_(e['target'], e['lo'])} – {f_(e['target'], e['hi'])}",
          e["resolves_after"]] for e in open_], wide=True)))
    if done:
        panels.append(P.current(P.table(
            "Scored forecasts", "Forecasts whose outcome has arrived.",
            ["Forecast", "For", "80% range", "Outcome", "Inside the range?", "Interval score"],
            [[e["name"], str(e["period"]), f"{f_(e['target'], e['lo'])} – {f_(e['target'], e['hi'])}", f_(e["target"], e["outcome"]),
              P.pill("Yes" if e["covered"] else "No", "good" if e["covered"] else "bad"), f"{e['score']:.3g}"] for e in done], wide=True)))
    cov_rows = [(r["t"]["name"], r["h"]["coverage"], r["h"]["n"]) for r in res if r["h"]]
    panels.append(P.key(P.chart(
        "How often the ranges caught the outcome",
        "Backtest: each method run as if in every past year with only the data available then. An honest 80% range catches the outcome about 80% of the time "
        "(dotted line); much more means the ranges are too wide, much less means overconfident.",
        [P.bars([c[0] for c in cov_rows], [c[1] for c in cov_rows], "Coverage", "--accent", horizontal=True, text=[f"{c[1]:.0%} of {c[2]}" for c in cov_rows])],
        {"xaxis": {"tickformat": ".0%", "range": [0, 1.08]}, "yaxis": {"autorange": "reversed"}, "showlegend": False, "margin": {"l": 330}},
        [P.vline(0.8, "--muted", "dot")], wide=True, height=360)))
    for r in res:
        if not r["rows"]:
            continue
        t, rows = r["t"], r["rows"]
        x = [int(q["period"]) for q in rows]
        tr = P.band(x, [q["lo"] for q in rows], [q["hi"] for q in rows], "80% range") + [
            P.line(x, [q["y"] for q in rows], "What happened", "--accent", mode="lines+markers", marker={"size": 5}),
            P.line(x, [q["point"] for q in rows], "Best guess", "--muted", dash="dot")]
        if r["live"]:
            e = r["live"]
            tr.append(P.points([int(e["period"])], [e["point"]], "Open forecast", "--accent-2", size=10, symbol="diamond",
                               err=([e["point"] - e["lo"]], [e["hi"] - e["point"]])))
        panels.append((P.local if t.get("local") else P.support)(P.chart(
            f"Every forecast, backtested: {t['name']}",
            f"Method: {t['method_name']}. " + (f"Backtest coverage {r['h']['coverage']:.0%} over {r['h']['n']} {t.get('plural', t['period_word'] + 's')}." if r["h"] else ""),
            tr, {"xaxis": {"tickformat": "d", "nticks": 8}, "margin": {"t": 48}, "legend": {"y": 1.22}})))
    panels.append(P.method(P.note("How forecasts are made and scored", """<ul>
<li><b>Written before the outcome.</b> Each forecast goes into <code>forecasts/ledger.json</code> (committed to the repository) with the date it was made and
the last data it used. Forecasts are never regenerated or edited; a forecast is only added for a period that hasn't started.</li>
<li><b>Backtests.</b> To judge a method today rather than in a year, it is also run as if it had been made in every past period with only the data
available then (no look-ahead).</li>
<li><b>Scores.</b> Coverage: how often the 80% range contained the outcome. Interval score (Gneiting &amp; Raftery 2007): the width of the range plus a penalty
for misses proportional to how far they missed; lower is better. Skill = 1 − method score ÷ benchmark score; a sign test asks whether the method beats the
benchmark in more periods than not.</li>
<li>What each forecast should achieve in its backtest was written down before any backtest ran (<code>research/PREREGISTRATION.md</code>, idea 2).</li></ul>""", wide=True)))
    held = [c for c in claims if c["verdict"] == "supported"]
    takeaway = (f"{len(open_)} forecasts are on the record for the coming year. In backtests our 80% ranges caught the outcome {P.pct(pooled)} of the time "
                + ("— honest ranges." if v_pooled == "supported" else "— not honest yet: see which targets miss.")
                + f" {len(held) - (1 if v_pooled == 'supported' else 0)} of {len(testable)} pre-registered backtest predictions came true.")
    now = [P.now_item(f"Open forecast: {e['name']} ({e['period']})", f_(e["target"], e["point"]),
                      f"80% range {f_(e['target'], e['lo'])} – {f_(e['target'], e['hi'])}; made {e['made_on']}.", "medium",
                      place="udaipur" if e["target"].startswith("udaipur") else None) for e in open_ if e["target"] in ("udaipur-rain", "ipl-toss", "udaipur-interest")]
    return {"title": "Forecast Ledger", "question": "If we predict before the data exist, how often are we right?", "kind": "cross",
            "story": P.story("Explaining the past is easy. Here we write down predictions before the outcome exists, and the site scores them automatically when it arrives.",
                             f"<ul><li>Udaipur's next monsoon and next tourist season are on the record below.</li></ul>",
                             f"{len(open_)} open forecasts, including Udaipur's next monsoon."),
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway,
            "evidence": f"{n} backtested forecasts across {n_targets} targets (plus an El Niño variant of the rain forecast); ledger has {len(ledger)} entries ({len(done)} scored).",
            "sources": "The dashboards' own data (Cricsheet, USGS, ERA5, NOAA ONI, CelesTrak, Wikimedia, TCPD).", "panels": panels, "claims": claims, "now": now}
