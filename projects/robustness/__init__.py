"""Across dashboards · Robustness: how fragile is each verdict, and when did it become true?

Multiverse: each headline claim re-tested along every reasonable combination of analysis choices (specification curves).
Time machine: the published test re-run on windows ending in each year (no look-ahead) and on rolling eras.
Pre-registered in research/PREREGISTRATION.md (ideas 4 and 5).
"""
import numpy as np
import pandas as pd

from shared import multiverse as MV
from shared import page as P
from shared import sources as S
from shared import stats as T

N_HOT = 200      # permutations per hot-hand specification (p resolution 0.005 is enough to place it either side of 0.05)


class Data:
    """Lazy loaders so each dashboard's cached data is read once."""
    _c = {}

    @classmethod
    def get(cls, key):
        if key not in cls._c:
            cls._c[key] = getattr(cls, "_" + key)()
        return cls._c[key]

    @staticmethod
    def _cricket():
        from projects.cricket import analysis as A
        from projects.cricket import data as CD
        d = CD.load()
        return {"M": A.prepare(d), "B": d["bat"], "bands": d["bands"]}

    @staticmethod
    def _innings():
        c = Data.get("cricket")
        B, M = c["B"], c["M"]
        b = B[~((B["balls"] == 0) & ~B["out"])].merge(M[["mid", "date"]], on="mid")
        b["career"] = b["pid"] + "|" + b["comp"]
        b = b.sort_values(["career", "date", "inn"]).reset_index(drop=True)
        b["n_inn"] = b.groupby("career")["runs"].transform("size")
        b["q80"] = b.groupby("career")["runs"].transform(lambda x: x.quantile(0.8))
        b["blk"] = b["career"] + "|" + b["date"].dt.year.astype(str)
        return b

    @staticmethod
    def _incumbency():
        from projects.incumbency import data as ID
        df = ID.load()
        return df[df["Year"].isin(df.groupby("Year").size().loc[lambda x: x > 500].index)]

    @staticmethod
    def _incumbency_all():
        from projects.incumbency import data as ID
        return ID.load()

    @staticmethod
    def _delhi():
        from projects.breathe import data as BD
        return BD.load()

    @staticmethod
    def _births():
        from projects.body import births
        return births()

    @staticmethod
    def _quakes():
        from projects.earth import catalogue
        return catalogue(5.0)

    @staticmethod
    def _songs():
        from projects.pop import load
        _, songs = load()
        songs["dur"] = songs["spotify_track_duration_ms"] / 60000
        return songs

    @staticmethod
    def _words():
        from projects import words as Wd
        ws = list(dict.fromkeys(Wd.EMOTION + Wd.CONTROL + Wd.SELF + Wd.GROUP + Wd.SWEAR + Wd.WAR + Wd.OK + Wd.LOCAL))
        return Wd.ngrams(ws)

    @staticmethod
    def _weather():
        from projects.heat import data as HD
        return HD.era5()

    @staticmethod
    def _food():
        from projects import monsoon as Mo
        idx, raw = Mo.prices()
        rjm = raw[raw["admin1"] == "Rajasthan"]
        rj_idx = rjm.assign(rel=rjm["lp"] - rjm.groupby("key")["lp"].transform("mean")).groupby(["commodity", "date"])["rel"].mean().unstack(0).sort_index()
        return {"rain": Mo.monsoon_rain(), "idx": idx, "rj_rain": Mo.point_rain(Mo.RAJASTHAN, "rajasthan")[1], "rj_idx": rj_idx}


def _years(s, v, col="year"):
    if v.get("start") is not None:
        s = s[s[col] >= v["start"]]
    if v.get("end") is not None:
        s = s[s[col] <= v["end"]]
    return s


# ------------------------------------------------------------------ cricket

def toss_fn(v):
    M = Data.get("cricket")["M"]
    s = M[M["comp"].isin(v["formats"]) & M["decided"] & M["toss_winner"].notna()]
    if v["peers"]:
        s = s[s["full"] | (s["comp"] == "IPL")]
    if v["clean"]:
        s = s[s["method"].isna()]
    s = _years(s, dict(v, start=max(v.get("start") or 0, v["since"])))
    k, n = int(s["toss_won"].sum()), len(s)
    return None if n < 40 else {"effect": k / n - 0.5, "p": T.binom_p(k, n)}


def home_fn(v):
    M = Data.get("cricket")["M"]
    s = M[M["comp"].isin(v["formats"]) & M["decided"] & M["home"].isin(["team1", "team2"])]
    if v["peers"]:
        s = s[s["full"] | (s["comp"] == "IPL")]
    s = _years(s, dict(v, start=max(v.get("start") or 0, v["since"])))
    home_team = np.where(s["home"] == "team1", s["team1"], s["team2"])
    k, n = int((s["win_team"].values == home_team).sum()), len(s)
    return None if n < 40 else {"effect": k / n - 0.5, "p": T.binom_p(k, n)}


def chase_fn(v):
    from projects.cricket import geo
    M = Data.get("cricket")["M"]
    s = M[(M["comp"] == "IPL") & M["decided"] & M["clean_limited"]]
    if v["neutral"] == "drop":
        s = s[~s["year"].isin(list(geo.IPL_NEUTRAL_SEASONS))]
    if v["ties"] == "drop":
        s = s[s["result"] != "tie"]
    s = _years(s, dict(v, start=max(v.get("start") or 0, v["since"])))
    k, n = int(s["chase_won"].sum()), len(s)
    return None if n < 40 else {"effect": k / n - 0.5, "p": T.binom_p(k, n)}


def hot_fn(v):
    from projects.cricket.analysis import BIG
    b = Data.get("innings")
    b = b[b["comp"].isin(v["formats"]) & (b["n_inn"] >= v["min_inn"])].reset_index(drop=True)
    if v["thr"] == "standard":
        high = b["runs"].values >= b["comp"].map(BIG).values
    elif v["thr"] == "high":
        high = b["runs"].values >= b["comp"].map({"Tests": 100, "ODIs": 100, "T20Is": 50, "IPL": 50}).values
    else:
        high = b["runs"].values >= np.maximum(b["q80"].values, 1)
    r = T.streak_excess(b["runs"].values.astype(float), b["career"].values, high, b["blk"].values, n=N_HOT,
                        seed=T.seed_for("mv-hot", *v["formats"], v["thr"], v["min_inn"]))
    return {"effect": r["excess"], "p": r["p"]}


def nineties_fn(v):
    from projects.cricket import analysis as A
    c = Data.get("cricket")
    r = A.nineties_per_ball(c["B"], c["bands"], comps=v["comps"], fit_bands=v["fit"], deg=v["deg"])
    return {"effect": r["ratio"] - 1, "p": r["p"]}


# ------------------------------------------------------------------ incumbency

BIG15 = ["Uttar_Pradesh", "Bihar", "West_Bengal", "Maharashtra", "Andhra_Pradesh", "Madhya_Pradesh", "Tamil_Nadu", "Gujarat", "Karnataka",
         "Rajasthan", "Odisha", "Kerala", "Haryana", "Assam", "Punjab"]


def lose_fn(v):
    df = Data.get("incumbency")
    inc = df[df["Incumbent"]]
    inc = inc[inc["Year"] >= max(v["since"], v.get("start") or 0)]
    if v.get("end"):
        inc = inc[inc["Year"] <= v["end"]]
    if v["states"] == "big15":
        inc = inc[inc["State_Name"].astype(str).isin(BIG15)]
    k, n = int(inc["won"].sum()), len(inc)
    return None if n < 100 else {"effect": k / n - 0.5, "p": T.binom_p(k, n, 0.5, "less")}


def turncoat_fn(v):
    from projects.incumbency import stratified_gap
    df = Data.get("incumbency")
    inc = df[df["Incumbent"] & (df["Year"] >= v["since"])]
    strata = {"state-election": inc["State_Name"].astype(str) + "|" + inc["Year"].astype(str), "election": inc["Year"].astype(str),
              "none": pd.Series("all", index=inc.index)}[v["strata"]]
    r = stratified_gap(inc["won"], inc["Turncoat"], strata, n=1000, seed=T.seed_for("mv-turn", v["strata"], v["since"]))
    return {"effect": r["gap"], "p": r["p"]}


def held_fn(v):
    from projects.incumbency import stratified_gap
    df = Data.get("incumbency")
    g = df[df["Year"] >= v["since"]]
    name = g["Constituency_Name"].astype(str)
    if v["seat"] == "normalised":
        name = name.str.upper().str.strip()
    g = g.assign(seat=g["State_Name"].astype(str) + "|" + name, party=g["Party"].astype(str))
    held = g[g["won"]][["seat", "Assembly_No", "party", "pid"]].rename(columns={"pid": "mp"})
    held["Assembly_No"] = held["Assembly_No"] + 1
    nxt = g.merge(held, on=["seat", "Assembly_No", "party"], how="inner").drop_duplicates(["seat", "Assembly_No", "party"])
    nxt["same_mp"] = nxt["pid"] == nxt["mp"]
    st = {"party-state-election": nxt["party"] + "|" + nxt["State_Name"].astype(str) + "|" + nxt["Year"].astype(str),
          "party-election": nxt["party"] + "|" + nxt["Year"].astype(str),
          "state-election": nxt["State_Name"].astype(str) + "|" + nxt["Year"].astype(str)}[v["strata"]]
    r = stratified_gap(nxt["won"], nxt["same_mp"], st, n=1000, seed=T.seed_for("mv-held", v["strata"], v["since"], v["seat"]))
    return {"effect": r["gap"], "p": r["p"]}


# ------------------------------------------------------------------ other dashboards

def diwali_fn(v):
    from projects.breathe import DIWALI
    s = Data.get("delhi")
    h0 = v["hour"]

    def wmean(d):
        w = s[(s.index >= d + pd.Timedelta(hours=h0)) & (s.index < d + pd.Timedelta(hours=h0 + 24))]
        return w.mean() if len(w) >= v["min_hours"] else np.nan

    lr = []
    for d in map(pd.Timestamp, DIWALI):
        on = wmean(d)
        a, b = v["ref"]
        ref = [wmean(d + pd.Timedelta(days=k)) for k in list(range(-b, -a + 1)) + list(range(a, b + 1))]
        ref = [x for x in ref if np.isfinite(x)]
        if np.isfinite(on) and len(ref) >= max(4, len(range(a, b + 1))):
            lr.append(np.log(on / np.mean(ref)))
    if len(lr) < 4:
        return None
    lr = np.array(lr)
    return {"effect": float(np.expm1(lr.mean())), "p": T.binom_p(int((lr > 0).sum()), len(lr), alternative="greater")}


def food_fn(v):
    from projects import monsoon as Mo
    d = Data.get("food")
    cols = {"staples": Mo.STAPLES, "cereals": ["Rice", "Wheat", "Wheat flour"],
            "no vegetables": [c for c in Mo.STAPLES if c not in ("Onions", "Potatoes", "Tomatoes")]}[v["basket"]]
    k = max(1, int(np.ceil(len(cols) * v["min_share"])))
    where = v.get("where", "india")
    food = Mo.food_year_change(d["idx"] if where == "india" else d["rj_idx"], cols, min_k=k)
    if v["inflation"] == "relative":
        food = food - food.rolling(5, center=True, min_periods=3).median()
    t = Mo.corr_test(d["rain"] if where == "india" else d["rj_rain"], food, f"mv-{where}-{v['basket']}-{v['min_share']}-{v['inflation']}", n=3000)
    return {"effect": t["r"], "p": t["p"]}


def weekend_fn(v):
    s = Data.get("births")
    s = s[(s.index.year >= max(v["since"], v.get("start") or 0)) & (s.index.year <= (v.get("end") or v["until"]))]
    if len(s) < 400:
        return None
    s = s[s.index >= s.index[s.index.dayofweek == 0][0]]
    wk = pd.DataFrame({"v": s.values, "week": np.arange(len(s)) // 7, "dow": s.index.dayofweek})
    wk = wk[wk.groupby("week")["v"].transform("size") == 7]
    days = {"Sat+Sun": [5, 6], "Sunday": [6], "Saturday": [5]}[v["days"]]
    g = wk[wk["dow"].isin(days)].groupby("week")["v"].mean() / wk[wk["dow"] < 5].groupby("week")["v"].mean() - 1
    k = int((g < 0).sum())
    return {"effect": float(g.median()), "p": T.binom_p(k, len(g), alternative="greater")}


def moon_fn(v):
    from projects.earth import SYNODIC, decluster, moon_phase
    q = Data.get("quakes")
    q = q[(q["mag"] >= v["mag"]) & (q["time"].dt.year >= v["since"])].reset_index(drop=True)
    if v["declustered"]:
        q = q[decluster(q)].reset_index(drop=True)
    ph = moon_phase(q["time"])
    R, mu, p = T.rayleigh(4 * np.pi * ph)
    near = np.mean(np.minimum(np.abs(ph - 0.5), np.minimum(ph, 1 - ph)) * SYNODIC <= v["window"])
    base = 4 * v["window"] / SYNODIC
    return {"effect": float(near / base - 1), "p": p}


def shorter_fn(v):
    from projects.pop import era_gap
    songs = Data.get("songs")
    if v["chart"] == "top 40":
        songs = songs[songs["peak"] <= 40]
    last = int(songs.loc[songs["dur"].notna(), "year"].max())
    r = era_gap(songs, "dur", v["early"], (v["late"], last), n=3000)
    return {"effect": r["gap"], "p": r["p"]}


def self_fn(v):
    from projects import words as Wd
    df = Data.get("words")
    num = df[[w for w in v["self"] if w in df]].sum(axis=1)
    den = df[[w for w in v["group"] if w in df]].sum(axis=1)
    r = Wd.ratio_trend(num, den, v["start0"], Wd.END, T.seed_for("mv-self", v["start0"], len(v["self"]), len(v["group"])))
    return {"effect": r["r"], "p": r["p"]}


def heat_series(v):
    """Yearly mean of a daily weather variable over the chosen months; only years with 90%+ of those days present.
    Winters (months spanning the new year) are labelled by the January year."""
    df = Data.get("weather")
    x = (df["tmax"] - df["tmin"]) if v["var"] == "dtr" else df[v["var"]]
    months = v["months"]
    w = x[x.index.month.isin(months)]
    wraps = 12 in months and 1 in months
    yr = w.index.year + ((w.index.month >= 11) if wraps else 0)
    cnt = w.notna().groupby(yr).sum()
    need = 0.9 * 30.4 * len(months)
    agg = v.get("agg", "mean")
    if agg == "first":                       # first day of the year reaching a threshold (day of year)
        hot = w[w >= v["thr"]]
        s = hot.groupby(hot.index.year).apply(lambda q: q.index.min().dayofyear).reindex(cnt.index[cnt >= need])
    else:
        s = getattr(w.groupby(yr), agg)()[cnt >= need]
    s = s.dropna()
    s = s[(s.index >= max(v["start0"], v.get("start") or 0)) & (s.index <= (v.get("end") or 9999))]
    return s


def quake_trend_fn(v):
    from projects.earth import decluster, trend
    q = Data.get("quakes")
    last = int(q["time"].dt.year.max()) - 1
    m = q[(q["mag"] >= v["mag"]) & (q["time"].dt.year <= last)].reset_index(drop=True)
    if v["declustered"]:
        m = m[decluster(m)]
    yrs = range(v["since"], last + 1)
    c = m["time"].dt.year.value_counts().reindex(yrs, fill_value=0).sort_index()
    r = trend(c, n_perm=3000, seed=T.seed_for("mv-eq", v["mag"], v["declustered"], v["since"]))
    return {"effect": r["r"], "p": r["p"]}


def margin_fn(v):
    df = Data.get("incumbency")
    full = Data.get("incumbency_all")
    inc = df[df["Incumbent"] & (df["Year"] >= v["since"])]
    if v["states"] == "big15":
        inc = inc[inc["State_Name"].astype(str).isin(BIG15)]
    prev = full[full["won"]][["pid", "Assembly_No", "Margin_Percentage"]].rename(columns={"Margin_Percentage": "prev_margin"})
    prev["Assembly_No"] = prev["Assembly_No"] + 1
    im = inc.merge(prev.drop_duplicates(["pid", "Assembly_No"]), on=["pid", "Assembly_No"], how="left").dropna(subset=["prev_margin"])
    au = T.auroc(im["prev_margin"], im["won"])
    rng = np.random.default_rng(T.seed_for("mv-margin", v["since"], v["states"], v["strata"]))
    st = pd.factorize(im["Year"] if v["strata"] == "election" else np.zeros(len(im)))[0]
    null = [T.auroc(im["prev_margin"].values[T.shuffle_within(st, rng)], im["won"].values) for _ in range(1000)]
    return {"effect": au - 0.5, "p": T.emp_p(null, au, "greater")}


def heat_fn(v):
    s = heat_series(v)
    if len(s) < 12:
        return None
    r, p2 = T.block_trend(s.values, block=v["block"], seed=T.seed_for("mv-heat", v["var"], str(v["months"]), v["start0"], v["block"]))
    d = v["direction"]
    p1 = p2 / 2 if np.sign(r) == d else 1 - p2 / 2
    return {"effect": r, "p": float(min(max(p1, 1e-4), 1))}


# ------------------------------------------------------------------ the universes

AMJ, MJ, MAM = [4, 5, 6], [5, 6], [3, 4, 5]
ALL4 = ["Tests", "ODIs", "T20Is", "IPL"]
UNIVERSES = [
    {"id": "cr-toss", "dir": +1, "fmt": "+.3f", "fn": toss_fn, "time": {"years": range(2006, 2027), "start": 2002},
     "grid": {"formats": [("all four", ALL4), ("internationals", ["Tests", "ODIs", "T20Is"]), ("limited-overs", ["ODIs", "T20Is", "IPL"])],
              "since": [("all years", 0), ("2010 on", 2010), ("2016 on", 2016)], "peers": [("all teams", False), ("full members only", True)],
              "clean": [("rain games kept", False), ("rain games dropped", True)]}},
    {"id": "cr-home", "dir": +1, "fmt": "+.3f", "fn": home_fn, "time": {"years": range(2006, 2027), "start": 2002},
     "grid": {"formats": [("all four", ALL4), ("Tests", ["Tests"]), ("ODIs", ["ODIs"]), ("T20 (T20Is + IPL)", ["T20Is", "IPL"])],
              "since": [("all years", 0), ("2010 on", 2010), ("2016 on", 2016)], "peers": [("all teams", False), ("full members only", True)]}},
    {"id": "cr-chase-ipl", "dir": +1, "fmt": "+.3f", "fn": chase_fn, "time": {"years": range(2011, 2027), "start": 2008},
     "grid": {"since": [("2008 on", 2008), ("2013 on", 2013), ("2018 on", 2018)], "neutral": [("all seasons", "keep"), ("neutral-venue seasons dropped", "drop")],
              "ties": [("super-over ties kept", "keep"), ("ties dropped", "drop")]}},
    {"id": "cr-hot", "dir": +1, "fmt": "+.2f", "fn": hot_fn,
     "grid": {"thr": [("big = 50 (30 in T20)", "standard"), ("big = 100 (50 in T20)", "high"), ("big = top 20% of own innings", "relative")],
              "formats": [("all formats", ALL4), ("Tests + ODIs", ["Tests", "ODIs"]), ("T20Is + IPL", ["T20Is", "IPL"])],
              "min_inn": [("20+ innings", 20), ("40+ innings", 40)]}},
    {"id": "cr-nineties", "dir": +1, "fmt": "+.3f", "fn": nineties_fn,
     "grid": {"comps": [("Tests + ODIs", ("Tests", "ODIs")), ("Tests", ("Tests",)), ("ODIs", ("ODIs",))],
              "deg": [("curve degree 2", 2), ("curve degree 3", 3)], "fit": [("fit 20s–150s", range(2, 16)), ("fit 30s–120s", range(3, 13))]}},
    {"id": "in-lose", "dir": -1, "fmt": "+.3f", "fn": lose_fn, "time": {"years": [1977, 1980, 1984, 1989, 1991, 1996, 1998, 1999, 2004, 2009, 2014, 2019], "start": 1967, "window": 15},
     "grid": {"since": [("1967 on", 1967), ("1977 on", 1977), ("1991 on", 1991)], "states": [("all states", "all"), ("15 largest states", "big15")]}},
    {"id": "in-disadvantage", "dir": -1, "fmt": "+.3f", "fn": held_fn,
     "grid": {"strata": [("party-state-election", "party-state-election"), ("party-election", "party-election"), ("state-election", "state-election")],
              "since": [("1967 on", 1967), ("1991 on", 1991)], "seat": [("names normalised", "normalised"), ("names as written", "raw")]}},
    {"id": "in-turncoat", "dir": -1, "fmt": "+.3f", "fn": turncoat_fn,
     "grid": {"strata": [("state-election", "state-election"), ("election", "election"), ("no strata", "none")], "since": [("1967 on", 1967), ("1991 on", 1991)]}},
    {"id": "br-diwali", "dir": +1, "fmt": "+.0%", "fn": diwali_fn,
     "grid": {"ref": [("days 4–10 either side", (4, 10)), ("days 7–14", (7, 14)), ("days 2–7", (2, 7))],
              "hour": [("from 6 pm Diwali night", 18), ("Diwali calendar day", 0)], "min_hours": [("18+ hours", 18), ("12+ hours", 12)]}},
    {"id": "mo-food", "dir": -1, "fmt": "+.2f", "fn": food_fn,
     "grid": {"basket": [("12 staples", "staples"), ("cereals only", "cereals"), ("no vegetables", "no vegetables")],
              "min_share": [("1/3 of foods present", 0.34), ("any food present", 0.01)], "inflation": [("raw change", "raw"), ("vs 5-year neighbourhood", "relative")]}},
    {"id": "bc-weekend", "dir": -1, "fmt": "+.1%", "fn": weekend_fn, "time": {"years": range(1997, 2015), "start": 1994},
     "grid": {"days": [("Sat + Sun", "Sat+Sun"), ("Sunday only", "Sunday"), ("Saturday only", "Saturday")],
              "since": [("1994 on", 1994), ("2004 on", 2004)], "until": [("to 2014", 2014), ("to 2003", 2003)]}},
    {"id": "ea-moon", "dir": +1, "fmt": "+.1%", "fn": moon_fn,
     "grid": {"mag": [("M6+", 6.0), ("M6.5+", 6.5), ("M7+", 7.0)], "declustered": [("aftershocks removed", True), ("aftershocks kept", False)],
              "since": [("1975 on", 1975), ("2000 on", 2000)], "window": [("±2 days", 2), ("±1 day", 1), ("±3 days", 3)]}},
    {"id": "po-shorter", "dir": -1, "fmt": "+.2f", "fn": shorter_fn,
     "grid": {"early": [("2000–14 vs", (2000, 2014)), ("1990–2014 vs", (1990, 2014)), ("2005–14 vs", (2005, 2014))],
              "late": [("2015 on", 2015), ("2017 on", 2017)], "chart": [("all hits", "all"), ("top 40 only", "top 40")]}},
    {"id": "wo-self", "dir": +1, "fmt": "+.2f", "fn": self_fn,
     "grid": {"start0": [("from 1960", 1960), ("from 1900", 1900), ("from 1980", 1980)],
              "self": [("I, me, my, mine, myself", ["i", "me", "my", "mine", "myself"]), ("'I' only", ["i"])],
              "group": [("we, us, our, ours, ourselves", ["we", "us", "our", "ours", "ourselves"]), ("'we' only", ["we"])]}},
    {"id": "ht-summer", "dir": +1, "fmt": "+.2f", "fn": heat_fn, "time": {"years": range(1975, 2027), "start": 1950, "window": 20},
     "grid": {"months": [("April–June", AMJ), ("May–June", MJ), ("March–May", MAM)], "start0": [("from 1950", 1950), ("from 1961", 1961), ("from 1979", 1979)],
              "block": [("5-year blocks", 5), ("3-year blocks", 3), ("10-year blocks", 10)], "var": [("daily high", "tmax")], "direction": [("rising", +1)]}},
    {"id": "ht-nights", "dir": -1, "fmt": "+.2f", "fn": heat_fn, "time": {"years": range(1975, 2026), "start": 1950, "window": 20},
     "grid": {"months": [("whole year", list(range(1, 13))), ("March–June", [3, 4, 5, 6]), ("Nov–Feb", [11, 12, 1, 2])],
              "start0": [("from 1950", 1950), ("from 1961", 1961), ("from 1979", 1979)], "block": [("5-year blocks", 5), ("10-year blocks", 10)],
              "var": [("day–night gap", "dtr")], "direction": [("narrowing", -1)]}},
    {"id": "ht-early", "dir": -1, "fmt": "+.2f", "fn": heat_fn, "time": {"years": range(1975, 2027), "start": 1950, "window": 20},
     "grid": {"thr": [("first 40 °C day", 40.0), ("first 41 °C day", 41.0), ("first 39 °C day", 39.0)], "start0": [("from 1950", 1950), ("from 1961", 1961), ("from 1979", 1979)],
              "block": [("5-year blocks", 5), ("10-year blocks", 10)], "months": [("Jan–Jun", [1, 2, 3, 4, 5, 6])], "var": [("daily high", "tmax")],
              "agg": [("first day", "first")], "direction": [("earlier", -1)]}},
    {"id": "ht-humid", "dir": +1, "fmt": "+.2f", "fn": heat_fn, "time": {"years": range(1975, 2026), "start": 1950, "window": 20},
     "grid": {"agg": [("yearly maximum", "max"), ("yearly mean", "mean")], "months": [("whole year", list(range(1, 13))), ("May–September", [5, 6, 7, 8, 9])],
              "start0": [("from 1950", 1950), ("from 1961", 1961), ("from 1979", 1979)], "block": [("5-year blocks", 5), ("10-year blocks", 10)],
              "var": [("wet-bulb", "wb")], "direction": [("rising", +1)]}},
    {"id": "ea-trend", "dir": +1, "fmt": "+.2f", "fn": quake_trend_fn,
     "grid": {"mag": [("M6+", 6.0), ("M6.5+", 6.5), ("M7+", 7.0)], "declustered": [("aftershocks removed", True), ("aftershocks kept", False)],
              "since": [("1975 on", 1975), ("1990 on", 1990)]}},
    {"id": "mo-rj-food", "dir": -1, "fmt": "+.2f", "fn": food_fn,
     "grid": {"basket": [("12 staples", "staples"), ("cereals only", "cereals"), ("no vegetables", "no vegetables")],
              "min_share": [("1/4 of foods present", 0.25), ("any food present", 0.01)], "inflation": [("raw change", "raw"), ("vs 5-year neighbourhood", "relative")],
              "where": [("Rajasthan", "rajasthan")]}},
    {"id": "in-margin", "dir": +1, "fmt": "+.3f", "fn": margin_fn,
     "grid": {"since": [("1967 on", 1967), ("1977 on", 1977), ("1991 on", 1991)], "states": [("all states", "all"), ("15 largest states", "big15")],
              "strata": [("shuffled within election", "election"), ("shuffled overall", "none")]}},
    {"id": "ht-winter", "dir": +1, "fmt": "+.2f", "fn": heat_fn, "time": {"years": range(1975, 2027), "start": 1950, "window": 20},
     "grid": {"months": [("Dec–Feb", [12, 1, 2]), ("Nov–Feb", [11, 12, 1, 2])], "start0": [("from 1950", 1950), ("from 1961", 1961), ("from 1979", 1979)],
              "block": [("5-year blocks", 5), ("10-year blocks", 10)], "var": [("night-time low", "tmin")], "direction": [("rising", +1)]}},
]


def headline_values(u):
    return {k: opts[0][1] for k, opts in u["grid"].items()}


# ------------------------------------------------------------------ time-machine era tests (H5.1–H5.4)

def era_tests():
    M = Data.get("cricket")["M"]
    out = {}
    s = M[(M["comp"] == "IPL") & M["decided"] & M["clean_limited"]]
    g = np.where(s["year"] >= 2019, "late", "early")
    gap, p = T.permutation_gap(s["chase_won"].astype(float), g, "late", "early", n=10000, seed=T.seed_for("h5", "chase"))
    out["chase"] = {"gap": gap, "p": p / 2 if gap > 0 else 1 - p / 2, "early": float(s.loc[g == "early", "chase_won"].mean()),
                    "late": float(s.loc[g == "late", "chase_won"].mean()), "n": len(s)}
    s = M[(M["comp"] == "Tests") & M["decided"] & M["home"].isin(["team1", "team2"]) & (M["year"] >= 2002)]
    hw = (s["win_team"].values == np.where(s["home"] == "team1", s["team1"], s["team2"])).astype(float)
    g = np.where(s["year"] >= 2012, "late", "early")
    gap, p = T.permutation_gap(hw, g, "late", "early", n=10000, seed=T.seed_for("h5", "home"))
    out["home"] = {"gap": gap, "p": p / 2 if gap > 0 else 1 - p / 2, "early": float(hw[g == "early"].mean()), "late": float(hw[g == "late"].mean()), "n": len(s)}
    s = M[(M["comp"] == "ODIs") & M["decided"] & M["toss_winner"].notna() & (M["year"] >= 2002)]
    g = np.where(s["year"] >= 2012, "late", "early")
    gap, p = T.permutation_gap(s["toss_won"].astype(float), g, "late", "early", n=10000, seed=T.seed_for("h5", "toss"))
    out["toss"] = {"gap": gap, "p": p, "early": float(s.loc[g == "early", "toss_won"].mean()), "late": float(s.loc[g == "late", "toss_won"].mean()), "n": len(s)}
    df = Data.get("incumbency")
    inc = df[df["Incumbent"] & (df["Year"] >= 1967)]
    by = inc.groupby("Year")["won"].mean()
    r, p = T.block_trend(by.values, block=2, seed=T.seed_for("h5", "inc"))
    out["inc"] = {"r": r, "p": p, "series": by}
    return out


# ------------------------------------------------------------------ page

def build(ctx):
    claims_in = {c["id"]: c for c in ctx["claims"]}
    results, annotations, panels = {}, {}, []
    for u in UNIVERSES:
        c = claims_in.get(u["id"])
        if c is None:
            continue
        df = S.cached(f"mv_{u['id']}", [S.path("cricket_parsed.pkl")], lambda u=u: MV.run(u["grid"], u["fn"]), version=3) if u["id"] == "cr-hot" else MV.run(u["grid"], u["fn"])
        sm = MV.summary(df, c["verdict"], u["dir"])
        if sm is None:
            continue
        results[u["id"]] = {"df": df, "sum": sm, "claim": c, "u": u}
        ann = {"robust": {k: sm[k] for k in ("n_specs", "agree", "label", "median", "lo", "hi", "headline_pct", "favourable")}}
        if "time" in u:
            base = headline_values(u)
            base.pop("since", None)
            years = list(u["time"]["years"])
            fn = u["fn"]
            if u["fn"] in (toss_fn, home_fn, chase_fn):
                fn = lambda vv, f=u["fn"]: f(dict(vv, since=0))
            if u["fn"] is lose_fn:
                fn = lambda vv: lose_fn(dict(vv, since=0))
            if u["fn"] is weekend_fn:
                fn = lambda vv: weekend_fn(dict(vv, since=0, until=9999))
            if u["fn"] is heat_fn:
                fn = lambda vv, b=base: heat_fn(dict(vv, start0=0))
            ann["timeline"] = {"direction": u["dir"], "verdict": c["verdict"],
                               "expanding": MV.timeline(fn, base, years, "expanding", start=u["time"]["start"]),
                               "rolling": MV.timeline(fn, base, years, "rolling", window=u["time"].get("window", 8))}
        annotations[u["id"]] = ann

    # ---- summary table
    rows = []
    for cid, r in results.items():
        sm, c = r["sum"], r["claim"]
        tone = {"Robust": "good", "Somewhat robust": "warn", "Fragile": "bad"}[sm["label"]]
        rows.append([c["claim"], P.vpill(c["verdict"]), P.pill(sm["label"], tone), f"{sm['agree']:.0%} of {sm['n_specs']}",
                     f"{sm['headline_pct']:.0%}" if sm["headline_pct"] is not None else "–"])
    rows.sort(key=lambda x: x[3])
    panels.append(P.key(P.table(
        "How fragile is each verdict?",
        "For each claim: how many reasonable versions of the test agree with the published verdict (same direction and p < 0.05 for claims that hold; "
        "no significant effect the claimed way for claims that don't). Robust ≥ 80%; Fragile < 50%. 'Published choice' is where the dashboard's own version "
        "ranks among all versions' effects (90%+ would mean we picked a flattering one). The verdict pill is coloured by the dashboard's verdict.",
        ["Claim", "Verdict", "Robustness", "Versions agreeing", "Published choice rank"], rows, wide=True)))

    # ---- meta-claims H4.1–H4.3
    holds = [r for r in results.values() if r["claim"]["verdict"] == "supported"]
    partly = [r for r in results.values() if r["claim"]["verdict"] == "mixed"]
    fragile_holds = [r["claim"]["claim"] for r in holds if r["sum"]["label"] == "Fragile"]
    pcts = [r["sum"]["headline_pct"] for r in results.values() if r["sum"]["headline_pct"] is not None]
    med_pct = float(np.median(pcts)) if pcts else np.nan
    if len(holds) >= 5 and len(partly) >= 5:
        from scipy.stats import mannwhitneyu
        p42 = float(mannwhitneyu([r["sum"]["agree"] for r in holds], [r["sum"]["agree"] for r in partly], alternative="greater").pvalue)
        v42 = "supported" if p42 < 0.05 else "not supported"
    else:
        p42, v42 = np.nan, "descriptive"
    v41 = "supported" if holds and not fragile_holds else ("not supported" if fragile_holds else "descriptive")
    v43 = "supported" if 0.3 <= med_pct <= 0.7 else "not supported"

    # ---- era tests
    E = era_tests()
    fam = {"chase": E["chase"]["p"], "home": E["home"]["p"], "toss": E["toss"]["p"], "inc": E["inc"]["p"]}
    adj = P.holm_family(fam)
    ve = {"chase": P.verdict(E["chase"]["p"], adj["chase"], E["chase"]["gap"] >= 0.03) if E["chase"]["gap"] > 0 else "not supported",
          "home": P.verdict(E["home"]["p"], adj["home"], E["home"]["gap"] >= 0.03) if E["home"]["gap"] > 0 else "not supported",
          "toss": P.verdict(E["toss"]["p"], adj["toss"], abs(E["toss"]["gap"]) >= 0.03),
          "inc": P.verdict(E["inc"]["p"], adj["inc"], abs(E["inc"]["r"]) >= 0.3)}
    pct = P.pct
    claims = [
        P.claim("rb-holds", "Every 'Holds up' verdict survives other reasonable analysis choices",
                ("Yes: none of the " if v41 == "supported" else "No: ") + (f"{len(holds)} 'Holds up' claims re-tested is fragile; the weakest still agrees in "
                 f"{min(r['sum']['agree'] for r in holds):.0%} of versions." if v41 == "supported" else f"fragile: {', '.join(fragile_holds)}."),
                f"{sum(r['sum']['n_specs'] for r in results.values())} specifications across {len(results)} claims from {len(set(c.split('-')[0] for c in results))} dashboards.",
                v41, "How fragile is each verdict?", None, {"kind": "share", "value": float(np.mean([r['sum']['agree'] for r in holds])) if holds else 0,
                                                           "label": "average agreement"}, tags=["meta"]),
        P.claim("rb-partly", "'Partly holds' verdicts are more fragile than 'Holds up' ones",
                (f"Too few to test: {len(holds)} 'Holds up' and {len(partly)} 'Partly holds' claims were re-tested (5 of each needed)." if v42 == "descriptive" else
                 (lambda mh, mp: f"{'Yes' if v42 == 'supported' else ('Not clearly' if mh > mp else 'No')}: 'Holds up' claims agree in {mh:.0%} of versions (median), "
                  f"'Partly holds' in {mp:.0%}" + ("." if v42 == "supported" else f", but with {len(partly)} 'Partly holds' claims that gap could be chance ({P.fmt_p(p42)}).")
                  )(np.median([r['sum']['agree'] for r in holds]), np.median([r['sum']['agree'] for r in partly]))),
                "One-sided Mann–Whitney test on agreement shares (pre-registered H4.2).", v42, "How fragile is each verdict?", None,
                {"kind": "p", "value": p42} if np.isfinite(p42) else None, tags=["meta"]),
        P.claim("rb-favourable", "Our published analysis choices aren't cherry-picked",
                f"{'Yes' if v43 == 'supported' else 'No'}: across {len(pcts)} claims, the published version's effect ranks at the {med_pct:.0%} mark (median) among all versions; "
                f"30–70% is what unbiased choices give. {sum(r['sum']['favourable'] for r in results.values())} published versions sit in their curve's top 10%.",
                "Pre-registered rule (H4.3): median rank between 30% and 70%.", v43, "How fragile is each verdict?", None,
                {"kind": "share", "value": med_pct, "label": "median rank"}, tags=["meta"]),
        P.claim("rb-chase-era", "The IPL's chasing edge is bigger since 2019",
                f"{P.LEAD[ve['chase']] if ve['chase'] != 'not supported' else 'No'}: chasers won {pct(E['chase']['late'])} of decided games in 2019 on vs "
                f"{pct(E['chase']['early'])} in 2008–18.",
                f"{E['chase']['n']:,} games; era labels shuffled, one-sided {P.fmt_p(E['chase']['p'])}.", ve["chase"], "When did it become true?", "IPL",
                {"kind": "p", "value": E["chase"]["p"], "adj": adj["chase"]}),
        P.claim("rb-home-era", "Touring has got harder: Test home advantage is bigger since 2012",
                f"{P.LEAD[ve['home']] if ve['home'] != 'not supported' else 'No'}: home sides won {pct(E['home']['late'])} of decided Tests in 2012 on vs "
                f"{pct(E['home']['early'])} in 2002–11.",
                f"{E['home']['n']:,} Tests; era labels shuffled, one-sided {P.fmt_p(E['home']['p'])}.", ve["home"], "When did it become true?", "Tests",
                {"kind": "p", "value": E["home"]["p"], "adj": adj["home"]}),
        P.claim("rb-toss-era", "The toss matters more (or less) in ODIs than it used to",
                f"{P.LEAD[ve['toss']] if ve['toss'] != 'not supported' else 'No'}: toss winners won {pct(E['toss']['late'])} of decided ODIs in 2012 on vs "
                f"{pct(E['toss']['early'])} in 2002–11 (predicted in advance: no change).",
                f"{E['toss']['n']:,} ODIs; two-sided {P.fmt_p(E['toss']['p'])}.", ve["toss"], "When did it become true?", "ODIs",
                {"kind": "p", "value": E["toss"]["p"], "adj": adj["toss"]}),
        P.claim("rb-inc-trend", "Sitting MPs' re-election rate has been trending",
                f"{P.LEAD[ve['inc']] if ve['inc'] != 'not supported' else 'No'}: rank trend {E['inc']['r']:+.2f} across {len(E['inc']['series'])} elections "
                f"(predicted in advance: no trend).",
                f"Neighbouring elections shuffled in pairs, two-sided {P.fmt_p(E['inc']['p'])}.", ve["inc"], "When did it become true?", None,
                {"kind": "p", "value": E["inc"]["p"], "adj": adj["inc"]}, tags=["india"]),
    ]

    # ---- spec curves for every claim
    for cid, r in results.items():
        u, df, sm, c = r["u"], r["df"], r["sum"], r["claim"]
        choices = [k for k, opts in u["grid"].items() if len(opts) > 1]
        p_ = MV.curve_panel(P, f"Every version of: {c['claim']}", df, choices, u["dir"], u["fmt"],
                            f"Verdict on the dashboard: {P.VERDICT_WORD[c['verdict']]}. {sm['agree']:.0%} of {sm['n_specs']} versions agree ({sm['label'].lower()}).")
        panels.append(P.support(p_))
    # ---- time machine chart
    tm = [(cid, a["timeline"]) for cid, a in annotations.items() if "timeline" in a]
    traces = []
    cols = ["--accent", "--accent-2", "--c3", "--c4", "--c5", "--c6"]
    for i, (cid, tl) in enumerate(tm):
        ex = tl["expanding"]
        if not ex:
            continue
        name = claims_in[cid]["claim"]
        traces.append(P.line([e[0] for e in ex], P.ys([-np.log10(max(e[2], 1e-4)) * (1 if np.sign(e[1]) == tl["direction"] else -1) for e in ex]),
                             name[:48] + ("…" if len(name) > 48 else ""), cols[i % len(cols)], mode="lines+markers", marker={"size": 4}))
    panels.insert(1, P.key(P.chart(
        "When did it become true?",
        "Each line re-runs a claim's published test using only data up to that year. Up = evidence for the claim (−log10 p, so 1.3 is p = 0.05); "
        "below zero = the data point the other way. Lines that cross the dotted bar show when a claim first became provable. Uncorrected for multiple testing.",
        traces, {"yaxis": {"title": {"text": "evidence (−log10 p, signed)"}, "range": [-4.2, 4.2]}, "legend": {"orientation": "h", "y": -0.25}},
        [P.hline(1.3, "--muted", "dot"), P.hline(0, "--line", "solid"), P.hline(-1.3, "--muted", "dot")], wide=True, height=460)))
    names = {"chase": "IPL chasing edge bigger since 2019", "home": "Test home edge bigger since 2012", "toss": "ODI toss effect changed", "inc": "Re-election trend"}
    panels.append(P.tests_table(names, fam, adj, ve))
    panels.append(P.method(P.note("How the robustness checks work", """<ul>
<li><b>Specification curves</b> (Simonsohn, Simmons & Nelson 2020). For each claim we listed the choices a careful analyst could reasonably have made
differently — thresholds, eras, which teams or states, comparison windows, strata — and ran every combination with the dashboard's own test.</li>
<li><b>Agreement</b> counts a version as agreeing when it would give the same verdict direction: for claims that hold, the effect points the claimed
way with p &lt; 0.05; for claims that don't, it isn't significant the claimed way. Labels were fixed before any results: Robust ≥ 80%, Fragile &lt; 50%.</li>
<li><b>Published choice rank</b> guards against cherry-picking: if our published version usually sat near the top of its curve, we'd be choosing
flattering analyses. A median rank between 30% and 70% is what neutral choices give.</li>
<li><b>Time machine</b>: the published test re-run on data to each year (expanding) and on rolling 8-year eras (15 years for elections),
so you can see when a claim became provable — or stopped being true. Each point uses only data available at the time.</li>
<li>Multiverse p-values are not corrected for multiple testing: the point is the share that agree, not any single version.</li></ul>""", wide=True)))
    held = [c for c in claims if c["verdict"] == "supported"]
    lab = {k: sum(r["sum"]["label"] == k for r in results.values()) for k in ("Robust", "Somewhat robust", "Fragile")}
    takeaway = (f"Across {len(results)} re-tested claims, {lab['Robust']} are robust, {lab['Somewhat robust']} somewhat robust and {lab['Fragile']} fragile. "
                + ("Every 'Holds up' verdict survives other reasonable choices. " if v41 == "supported" else f"Fragile 'Holds up' verdicts: {', '.join(fragile_holds)}. ")
                + (f"Our published choices sit mid-curve (median rank {med_pct:.0%}), so they weren't cherry-picked." if v43 == "supported"
                   else f"Our published choices rank at {med_pct:.0%} on median — worth a second look."))
    return {"title": "Robustness & Time Machine", "question": "Would our verdicts survive someone else's reasonable choices — and when did they become true?",
            "kind": "cross",
            "story": P.story("Every analysis is a path through dozens of small choices. Here every reasonable path is walked, and every claim is replayed year by year.",
                             "<ul><li>Udaipur's own heat claims are re-tested here too: see the curves for summers, nights and winters.</li></ul>",
                             f"{lab['Robust']} of {len(results)} verdicts are robust to other reasonable choices."),
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway,
            "evidence": f"{sum(r['sum']['n_specs'] for r in results.values())} re-analyses of {len(results)} claims; 4 pre-registered era tests, Holm-corrected.",
            "sources": "Every dashboard's own cached data.", "panels": panels, "claims": claims, "now": [], "annotations": annotations}
