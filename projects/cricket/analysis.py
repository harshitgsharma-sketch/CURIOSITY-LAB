"""The tests behind 'Luck or Skill?'. Each function returns plain numbers; __init__.py turns them into pages.

Every test compares the observed number with what chance would give, uses only information
available before each match (Elo), and uses seeded randomness.
"""
import numpy as np
import pandas as pd

from shared import stats as T

from . import geo

COMPS = ["Tests", "ODIs", "T20Is", "IPL"]
FULL_MEMBERS = ["Australia", "Bangladesh", "England", "India", "Ireland", "New Zealand", "Pakistan",
                "South Africa", "Sri Lanka", "West Indies", "Zimbabwe"]  # Afghanistan is withheld by Cricsheet
BIG = {"Tests": 50, "ODIs": 50, "T20Is": 30, "IPL": 30}
CLOSE = {"ODIs": (20, 12), "T20Is": (10, 6), "IPL": (10, 6)}  # (max runs margin, max balls to spare)


# ------------------------------------------------------------------ prep

def prepare(d):
    M = d["matches"].copy()
    for c in ("team1", "team2", "winner", "toss_winner", "bat_first", "eliminator"):
        M[c] = M[c].map(lambda x: geo.team(x) if isinstance(x, str) else x)
    M["city"] = M["city"].fillna(M["venue"].map(geo.city_from_venue))
    M["home"] = M.apply(geo.home_side, axis=1)
    M["win_team"] = M["winner"].fillna(M["eliminator"])           # tie decided by super over counts
    M["decided"] = M["win_team"].notna()
    M["full"] = M["team1"].isin(FULL_MEMBERS) & M["team2"].isin(FULL_MEMBERS)
    M["chase_won"] = np.where(M["decided"], M["win_team"] != M["bat_first"], np.nan)
    M["toss_won"] = np.where(M["decided"], M["win_team"] == M["toss_winner"], np.nan)
    M["clean_limited"] = (M["comp"] != "Tests") & M["method"].isna() & (M["n_innings"] >= 2)
    return M


# ------------------------------------------------------------------ elo (no look-ahead)

def elo(M, k=20, ipl_regress=1 / 3):
    """Pre-match probability that team1 wins, from ratings updated only after each match."""
    p1 = np.full(len(M), np.nan)
    for comp in COMPS:
        idx = np.flatnonzero(M["comp"].values == comp)
        r, season = {}, None
        rows = M.iloc[idx][["year", "team1", "team2", "decided", "win_team", "result"]].to_dict("records")
        for i, row in zip(idx, rows):
            if comp == "IPL" and row["year"] != season:
                season = row["year"]
                r = {t: 1500 + (v - 1500) * (1 - ipl_regress) for t, v in r.items()}
            a, b = r.get(row["team1"], 1500.0), r.get(row["team2"], 1500.0)
            e = 1 / (1 + 10 ** ((b - a) / 400))
            p1[i] = e
            if row["decided"]:
                s = 1.0 if row["win_team"] == row["team1"] else 0.0
            elif row["result"] == "draw":
                s = 0.5
            else:
                continue
            r[row["team1"]], r[row["team2"]] = a + k * (s - e), b - k * (s - e)
    return p1


# ------------------------------------------------------------------ 1. toss

def toss(M):
    out = {}
    for comp in COMPS:
        s = M[(M["comp"] == comp) & M["decided"] & M["toss_winner"].notna()]
        k, n = int(s["toss_won"].sum()), len(s)
        by = {}
        for dec in ("bat", "field"):
            q = s[s["toss_decision"] == dec]
            by[dec] = (int(q["toss_won"].sum()), len(q))
        bf = int((s["win_team"] == s["bat_first"]).sum())
        allm = M[(M["comp"] == comp) & M["toss_winner"].notna()]
        out[comp] = {"k": k, "n": n, "rate": k / n, "ci": T.binom_ci(k, n), "p": T.binom_p(k, n), "by": by,
                     "bat_first_rate": bf / n, "field_share": by["field"][1] / n,
                     "draw_share": float((allm["result"] == "draw").mean())}
    pooled_k = sum(v["k"] for v in out.values())
    pooled_n = sum(v["n"] for v in out.values())
    adj = T.holm([out[c]["p"] for c in COMPS])
    for c, a in zip(COMPS, adj):
        out[c]["adj"] = a
    return out, {"k": pooled_k, "n": pooled_n, "rate": pooled_k / pooled_n, "p": T.binom_p(pooled_k, pooled_n),
                 "ci": T.binom_ci(pooled_k, pooled_n)}


# ------------------------------------------------------------------ 2. home advantage

def home(M, since=None):
    out = {}
    for comp in COMPS:
        s = M[(M["comp"] == comp) & M["decided"] & M["home"].isin(["team1", "team2"])]
        if since:
            s = s[s["year"] >= since]
        home_team = np.where(s["home"] == "team1", s["team1"], s["team2"])
        won = (s["win_team"].values == home_team)
        k, n = int(won.sum()), len(s)
        allc = M[M["comp"] == comp]
        out[comp] = {"k": k, "n": n, "rate": k / n if n else np.nan, "ci": T.binom_ci(k, n), "p": T.binom_p(k, n),
                     "neutral": int((allc["home"] == "neutral").sum()), "unknown": int(allc["home"].isna().sum()),
                     "total": len(allc)}
    adj = T.holm([out[c]["p"] for c in COMPS])
    for c, a in zip(COMPS, adj):
        out[c]["adj"] = a
    return out


def home_elo(M, p1):
    """Pre-registered R3: home wins against the home side's pre-match Elo probability (ratings carry no home term),
    pooled over formats. Removes the worry that strong teams simply play more home games."""
    s = M.assign(p1=p1)
    s = s[s["decided"] & s["home"].isin(["team1", "team2"]) & s["p1"].notna()]
    is1 = (s["home"] == "team1").values
    home_team = np.where(is1, s["team1"], s["team2"])
    q = np.where(is1, s["p1"], 1 - s["p1"])
    won = (s["win_team"].values == home_team).astype(float)
    k, e, z, p = T.poisson_binomial_z(won, q)
    by = {c: (float(won[(s["comp"] == c).values].mean()), float(q[(s["comp"] == c).values].mean())) for c in COMPS if (s["comp"] == c).any()}
    return {"n": len(s), "rate": float(won.mean()), "expected": float(q.mean()), "excess": float((k - e) / len(s)), "z": z, "p": p, "by": by}


def home_by_team(M, comp, teams, min_n=10):
    """Each team's win% at home vs away (decided, non-neutral matches)."""
    s = M[(M["comp"] == comp) & M["decided"] & M["home"].isin(["team1", "team2"])]
    rows = []
    for t in teams:
        h = s[((s["home"] == "team1") & (s["team1"] == t)) | ((s["home"] == "team2") & (s["team2"] == t))]
        a = s[((s["home"] == "team1") & (s["team2"] == t)) | ((s["home"] == "team2") & (s["team1"] == t))]
        if len(h) >= min_n and len(a) >= min_n:
            rows.append({"team": t, "home_n": len(h), "home_rate": float((h["win_team"] == t).mean()),
                         "away_n": len(a), "away_rate": float((a["win_team"] == t).mean())})
    df = pd.DataFrame(rows)
    if len(df):
        df["gap"] = df["home_rate"] - df["away_rate"]
        pos = int((df["gap"] > 0).sum())
        sign_p = T.binom_p(pos, len(df))
    else:
        pos, sign_p = 0, np.nan
    return df, pos, sign_p


# ------------------------------------------------------------------ 3. luck share

def _team_seasons(s):
    """Team-season records from matches s (decided or drawn). Returns (keys, idx1, idx2, n games, draws)."""
    key1 = s["team1"] + "|" + s["year"].astype(str)
    key2 = s["team2"] + "|" + s["year"].astype(str)
    keys, inv = np.unique(np.concatenate([key1.values, key2.values]), return_inverse=True)
    i1, i2 = inv[: len(s)], inv[len(s):]
    return keys, i1, i2


def luck(M, comp, n_sim=2000, min_games=5, seed_label="luck"):
    """Variance decomposition of team-season win% (wins + half draws), peers only.

    Null: replay the real schedule with every decided match a coin flip (draws stay draws).
    Luck share = average null variance / observed variance (deviations from 0.5)."""
    s = M[(M["comp"] == comp) & (M["decided"] | (M["result"] == "draw"))]
    if comp != "IPL":
        s = s[s["full"]]
    keys, i1, i2 = _team_seasons(s)
    nk = len(keys)
    games = np.bincount(i1, minlength=nk) + np.bincount(i2, minlength=nk)
    draw = (s["result"] == "draw").values
    t1win = (s["win_team"] == s["team1"]).values.astype(float)
    pts1 = np.where(draw, 0.5, t1win)
    pts = np.bincount(i1, weights=pts1, minlength=nk) + np.bincount(i2, weights=1 - pts1, minlength=nk)
    keep = games >= min_games
    wp = pts[keep] / games[keep]
    obs = float(np.mean((wp - 0.5) ** 2))
    rng = np.random.default_rng(T.seed_for(seed_label, comp))
    nulls = np.empty(n_sim)
    dec = ~draw
    for j in range(n_sim):
        f = np.where(dec, rng.random(len(s)) < 0.5, 0.5).astype(float)
        p = np.bincount(i1, weights=f, minlength=nk) + np.bincount(i2, weights=1 - f, minlength=nk)
        nulls[j] = np.mean((p[keep] / games[keep] - 0.5) ** 2)
    share, p = T.luck_share(obs, nulls)
    # Interval: resample whole seasons (keeps each season's schedule intact).
    years = np.array([int(k.split("|")[1]) for k in keys])[keep]
    dec_n = (np.bincount(i1, weights=dec.astype(float), minlength=nk) + np.bincount(i2, weights=dec.astype(float), minlength=nk))[keep]
    exp_var = dec_n * 0.25 / games[keep] ** 2   # coin-flip variance of each team-season's win%
    dev = (wp - 0.5) ** 2
    uy = np.unique(years)
    by_year = {y: (dev[years == y].sum(), exp_var[years == y].sum(), (years == y).sum()) for y in uy}

    def share_of(sample):
        a = sum(by_year[y][0] for y in sample)
        b = sum(by_year[y][1] for y in sample)
        return min(b / a, 1.5) if a > 0 else np.nan

    lo, hi = T.bootstrap_stat(list(uy), share_of, n=2000, seed=T.seed_for(seed_label, comp, "ci"))
    per_season = {int(y): {"share": by_year[y][1] / by_year[y][0] if by_year[y][0] > 0 else np.nan,
                           "teams": int(by_year[y][2])} for y in uy}
    sd_obs, sd_luck = np.sqrt(obs), np.sqrt(np.mean(nulls))
    return {"share": share, "lo": min(lo, 1.0), "hi": min(hi, 1.0), "p": p, "obs_sd": sd_obs, "luck_sd": sd_luck,
            "talent_sd": float(np.sqrt(max(obs - np.mean(nulls), 0))), "team_seasons": int(keep.sum()),
            "matches": len(s), "per_season": per_season, "games_per": float(np.median(games[keep]))}


def season_luck_ci(M, year, n_sim=4000, seed_label="ipl-season"):
    """Luck share for a single IPL season, with a simulation interval (one season is noisy)."""
    s = M[(M["comp"] == "IPL") & (M["year"] == year) & M["decided"]]
    keys, i1, i2 = _team_seasons(s)
    nk = len(keys)
    games = np.bincount(i1, minlength=nk) + np.bincount(i2, minlength=nk)
    t1 = (s["win_team"] == s["team1"]).values.astype(float)
    wp = (np.bincount(i1, weights=t1, minlength=nk) + np.bincount(i2, weights=1 - t1, minlength=nk)) / games
    obs = np.mean((wp - 0.5) ** 2)
    rng = np.random.default_rng(T.seed_for(seed_label, year))
    nulls = []
    for _ in range(n_sim):
        f = (rng.random(len(s)) < 0.5).astype(float)
        p = (np.bincount(i1, weights=f, minlength=nk) + np.bincount(i2, weights=1 - f, minlength=nk)) / games
        nulls.append(np.mean((p - 0.5) ** 2))
    nulls = np.array(nulls)
    share = np.mean(nulls) / obs if obs > 0 else np.nan
    # Range: where would a pure-luck season's observed spread fall? Express as the luck-share range
    # consistent with the observed spread (5th–95th percentile of the null spread).
    return {"share": float(min(share, 1.0)), "raw": float(share), "p": T.emp_p(nulls, obs), "teams": nk,
            "lo": float(min(np.percentile(nulls, 5) / obs, 1.0)), "hi": float(min(np.percentile(nulls, 95) / obs, 1.0))}


# ------------------------------------------------------------------ 4. hot hand

BIG_HIGH = {"Tests": 100, "ODIs": 100, "T20Is": 50, "IPL": 50}     # pre-registered R7 alternative thresholds


def hot_hand(B, M, comps, n_perm=1000, min_inn=20, block="player", big=None):
    """After a big score, does a batter's next innings beat his own average?

    comps: one competition or a list (pooled; each batter-format is its own career).
    Statistic: mean of (next innings runs − the batter's mean in that format) following a big score
    (50+ in Tests/ODIs, 30+ in T20s). Null: shuffle each batter's innings order (block='player'),
    or only within each batter-year (block='player-year', which keeps form that drifts over a career)."""
    comps = [comps] if isinstance(comps, str) else list(comps)
    b = B[B["comp"].isin(comps) & ~((B["balls"] == 0) & ~B["out"])].merge(M[["mid", "date"]], on="mid")
    b["career"] = b["pid"] + "|" + b["comp"]
    b = b.sort_values(["career", "date", "inn"]).reset_index(drop=True)
    cnt = b.groupby("career")["runs"].transform("size")
    b = b[cnt >= min_inn].reset_index(drop=True)
    runs = b["runs"].values.astype(float)
    car = b["career"].values
    resid = runs - b.groupby("career")["runs"].transform("mean").values
    if big == "own":      # each batter's own top 20% of innings in that format (R7)
        thr = b.groupby("career")["runs"].transform(lambda x: x.quantile(0.8)).values
        thr = np.maximum(thr, 1.0)
    else:
        thr = b["comp"].map(big or BIG).values
    same_next = np.r_[car[1:] == car[:-1], False]
    blocks = pd.factorize(car if block == "player" else (b["career"] + "|" + b["date"].dt.year.astype(str)).values)[0]

    def stat(r, res):
        big = (r >= thr) & same_next
        nxt = np.r_[res[1:], 0.0]
        return float(nxt[big].mean()), int(big.sum())

    obs, n_big = stat(runs, resid)
    rng = np.random.default_rng(T.seed_for("hot", *comps, block, *([] if big is None else [str(big)[:8]])))
    null = np.empty(n_perm)
    for j in range(n_perm):
        o = T.shuffle_within(blocks, rng)
        null[j] = stat(runs[o], resid[o])[0]
    return {"effect": obs, "n_big": n_big, "players": int(b["pid"].nunique()), "innings": len(b),
            "null_mean": float(null.mean()), "null_lo": float(np.percentile(null, 2.5)), "null_hi": float(np.percentile(null, 97.5)),
            "excess": float(obs - null.mean()), "p": T.emp_p(null, obs, "greater"), "avg": float(runs.mean()), "block": block}


# ------------------------------------------------------------------ 5. chasing

def chasing(M, comp, n_perm=4000, peers=False):
    s = M[(M["comp"] == comp) & M["decided"] & M["clean_limited"]]
    if peers:
        s = s[s["full"]]
    k, n = int(s["chase_won"].sum()), len(s)
    seasons = s.groupby("year")["chase_won"].agg(["mean", "size"])
    seasons = seasons[seasons["size"] >= 10]
    s = s[s["year"].isin(seasons.index)]
    y, x = s["chase_won"].values.astype(float), s["year"].values.astype(float)

    def slope(xx):
        xc = xx - xx.mean()
        return float((xc * (y - y.mean())).sum() / (xc ** 2).sum()) * 10  # change per decade

    obs = slope(x)
    rng = np.random.default_rng(T.seed_for("chase", comp))
    years = seasons.index.values
    null = np.empty(n_perm)
    for j in range(n_perm):
        perm = dict(zip(years, rng.permutation(years)))  # shuffle whole seasons
        null[j] = slope(np.vectorize(perm.get)(s["year"].values).astype(float))
    return {"k": k, "n": n, "rate": k / n, "ci": T.binom_ci(k, n), "p": T.binom_p(k, n),
            "seasons": seasons, "trend": obs, "trend_p": T.emp_p(null, obs, "two"),
            "last_year": int(years[-1]), "last_rate": float(seasons["mean"].iloc[-1]), "last_n": int(seasons["size"].iloc[-1]),
            "last_ci": T.binom_ci(int(round(seasons["mean"].iloc[-1] * seasons["size"].iloc[-1])), int(seasons["size"].iloc[-1]))}


# ------------------------------------------------------------------ 6. nervous nineties

def hazard_table(B, comps=("Tests", "ODIs"), max_s=200):
    b = B[B["comp"].isin(comps) & ~((B["balls"] == 0) & ~B["out"])]
    r = b["runs"].clip(upper=max_s).values
    out = b["out"].values
    reached = np.bincount(r, minlength=max_s + 1)[::-1].cumsum()[::-1]  # innings reaching each score
    dismissed = np.bincount(r[out], minlength=max_s + 1)
    return reached, dismissed


def _fit_expected(reached, dismissed, band, lo=20, hi=170, deg=3):
    """Smooth dismissal-rate curve fitted on scores lo..hi excluding the band; expected dismissals in band."""
    s = np.arange(len(reached))
    fit = (s >= lo) & (s <= hi) & ~((s >= band[0]) & (s <= band[1])) & (reached > 0)
    h = np.clip(dismissed[fit] / reached[fit], 1e-4, None)
    w = np.sqrt(reached[fit])
    xs = np.log(s[fit])
    coef = np.polyfit(xs, np.log(h / (1 - h)), deg, w=w)
    sb = np.arange(band[0], band[1] + 1)
    hb = 1 / (1 + np.exp(-np.polyval(coef, np.log(sb))))
    exp = float((reached[sb] * hb).sum())
    obs = float(dismissed[sb].sum())
    curve_s = np.arange(lo, hi + 1)
    curve = 1 / (1 + np.exp(-np.polyval(coef, np.log(curve_s))))
    return obs, exp, curve_s, curve


def nineties(B, comps=("Tests", "ODIs")):
    from scipy.stats import poisson
    reached, dismissed = hazard_table(B, comps)
    o, e, cs, cv = _fit_expected(reached, dismissed, (90, 99))
    p = float(poisson.sf(o - 1, e))  # one-sided: more dismissals than the smooth curve predicts
    bands = []
    for lo in range(40, 150, 10):
        ob, ex, _, _ = _fit_expected(reached, dismissed, (lo, lo + 9))
        bands.append({"band": f"{lo}s", "lo": lo, "obs": ob, "exp": ex, "ratio": ob / ex})
    ratios = np.array([x["ratio"] for x in bands])
    r90 = o / e
    rank = int((ratios >= r90 - 1e-12).sum())
    return {"obs": o, "exp": e, "ratio": r90, "p": p, "curve_s": cs, "curve": cv, "reached": reached, "dismissed": dismissed,
            "bands": bands, "rank": rank, "n_bands": len(bands), "innings_90": int(reached[90])}


# ------------------------------------------------------------------ 7. clutch

def close_flag(M):
    """Close finish in a clean limited-overs match (DLS games excluded)."""
    close = np.zeros(len(M), bool)
    for comp, (runs, balls) in CLOSE.items():
        m = (M["comp"] == comp) & M["clean_limited"]
        spare = M["overs_limit"] * 6 - M["inn2_balls"]
        c = ((M["by_runs"] <= runs) | ((M["by_wickets"].notna()) & (spare <= balls)) | (M["result"] == "tie"))
        close |= (m & c).values
    return close


def clutch(M, p1, comps=("ODIs", "T20Is", "IPL")):
    M = M.assign(p1=p1, close=close_flag(M))
    s = M[M["comp"].isin(comps) & M["clean_limited"] & M["decided"] & M["p1"].notna()]
    fav_is1 = s["p1"].values >= 0.5
    pf = np.where(fav_is1, s["p1"], 1 - s["p1"])
    fav = np.where(fav_is1, s["team1"], s["team2"])
    won = (s["win_team"].values == fav)
    clear = np.abs(s["p1"].values - 0.5) >= 0.05  # skip near coin-flip pairings
    res = {}
    for lab, m in (("close", s["close"].values & clear), ("other", ~s["close"].values & clear)):
        a, e, z, p = T.poisson_binomial_z(won[m], pf[m])
        res[lab] = {"n": int(m.sum()), "won": a, "exp": e, "rate": a / m.sum(), "exp_rate": e / m.sum(), "z": z,
                    "ci": T.binom_ci(int(a), int(m.sum()))}
    from scipy.stats import norm
    res["p"] = float(norm.sf(res["close"]["z"]))  # one-sided: favourites beat expectation in close games
    res["vs_coin_p"] = T.binom_p(int(res["close"]["won"]), res["close"]["n"])
    res["share_close"] = float(s["close"].mean())
    return res


# ------------------------------------------------------------------ 8. wicket clustering

OVER_BAND = {"Tests": (10, 15), "ODIs": (5, 9), "T20Is": (2, 9), "IPL": (2, 9)}  # (overs per band, last band)


def clustering(balls, B, comps, n_boot=300, window=6):
    """Is a wicket more likely in the `window` legal balls after a wicket than at the same stage of an
    innings (same format, same over band, same wickets down) when the last wicket fell longer ago?
    Pooled Mantel–Haenszel risk ratio; interval and p-value from resampling whole innings."""
    comps = [comps] if isinstance(comps, str) else list(comps)
    inn_comp = B.drop_duplicates("inn").set_index("inn")["comp"]
    inn_comp = inn_comp[inn_comp.isin(comps)]
    b = balls[np.isin(balls["inn"].values, inn_comp.index.values)]
    b = b[(b["wk_before"].values >= 1) & (b["wk_before"].values <= 9)]
    comp_of = inn_comp.reindex(b["inn"].values).values
    ob = np.zeros(len(b), np.int64)
    ci = np.zeros(len(b), np.int64)
    for k, c in enumerate(comps):
        m = comp_of == c
        per, last = OVER_BAND[c]
        ob[m] = np.minimum(b["over"].values[m] // per, last)
        ci[m] = k
    stratum = ci * 1000 + ob * 10 + b["wk_before"].values.astype(np.int64)
    _, stratum = np.unique(stratum, return_inverse=True)
    ex = b["since"].values < window
    exposed = ex.astype(np.int64)
    w = b["wicket"].values.astype(float)
    uinn, inn_i = np.unique(b["inn"].values, return_inverse=True)
    ns = int(stratum.max()) + 1
    cell = inn_i.astype(np.int64) * (ns * 2) + stratum * 2 + exposed
    size = len(uinn) * ns * 2
    ev = np.bincount(cell, weights=w, minlength=size).reshape(len(uinn), ns, 2)
    nn = np.bincount(cell, minlength=size).reshape(len(uinn), ns, 2).astype(float)

    def rr(weights):
        E = np.tensordot(weights, ev, axes=1)
        N = np.tensordot(weights, nn, axes=1)
        return T.mantel_haenszel_rr(E[:, 1], N[:, 1], E[:, 0], N[:, 0])

    est = rr(np.ones(len(uinn)))
    rng = np.random.default_rng(T.seed_for("cluster", *comps))
    boots = np.array([rr(rng.poisson(1.0, len(uinn)).astype(float)) for _ in range(n_boot)])
    lo, hi = np.percentile(boots, [2.5, 97.5])
    se = np.std(np.log(boots))
    from scipy.stats import norm
    p = float(2 * norm.sf(abs(np.log(est)) / se)) if se > 0 else np.nan
    since = np.minimum(b["since"].values, 60)
    by_since = pd.Series(w).groupby(since).agg(["mean", "size"])
    return {"rr": est, "lo": float(lo), "hi": float(hi), "p": p, "base": float(w[~ex].mean()), "after": float(w[ex].mean()),
            "balls": int(len(b)), "innings": int(len(uinn)), "by_since": by_since}


# ------------------------------------------------------------------ 9. impact player

def impact_player(M, start=2018, rule=2023):
    """IPL first-innings totals before vs after the 2023 Impact Player rule, against T20Is
    between full members in the same seasons (difference-in-differences, season-level)."""
    def totals(comp, peers):
        s = M[(M["comp"] == comp) & M["clean_limited"] & (M["overs_limit"] == 20) & (M["year"] >= start)]
        if peers:
            s = s[s["full"]]
        s = s[(s["inn1_balls"] >= 120) | (s["inn1_wkts"] >= 10)]
        return s.groupby("year")["inn1_runs"].agg(["mean", "size"])
    ipl, t20 = totals("IPL", False), totals("T20Is", True)
    yrs = sorted(set(ipl.index) & set(t20.index))
    yrs = [y for y in yrs if t20.loc[y, "size"] >= 8]
    diff = np.array([ipl.loc[y, "mean"] - t20.loc[y, "mean"] for y in yrs])
    post = np.array([y >= rule for y in yrs])

    def did(mask):
        return diff[mask].mean() - diff[~mask].mean()

    obs = did(post)
    from itertools import combinations
    k = int(post.sum())
    null = np.array([did(np.isin(np.arange(len(yrs)), c)) for c in combinations(range(len(yrs)), k)])
    raw_jump = ipl.loc[[y for y in ipl.index if y >= rule], "mean"].mean() - ipl.loc[[y for y in ipl.index if start <= y < rule], "mean"].mean()
    return {"ipl": ipl, "t20": t20, "years": yrs, "diff": diff, "did": float(obs), "p": T.emp_p(null, obs, "greater"),
            "n_null": len(null), "raw_jump": float(raw_jump), "rule": rule}


def nineties_per_ball(B, bands, comps=("Tests", "ODIs"), fit_bands=range(2, 16), deg=2):
    """Dismissals per ball faced in each 10-run band. Batters slow down near 100, so the per-run rate
    can fall while the per-ball risk doesn't; 'nerves' should show up per ball."""
    from scipy.stats import poisson
    m = (B["comp"].isin(comps) & ~((B["balls"] == 0) & ~B["out"])).values
    faced = bands[m].sum(axis=0).astype(float)
    outs = np.bincount(np.minimum(B.loc[m & B["out"].values, "runs"].values // 10, bands.shape[1] - 1), minlength=bands.shape[1]).astype(float)
    mid = np.arange(bands.shape[1]) * 10 + 5.0

    def fit(excl):
        k = np.array([b for b in fit_bands if b != excl and faced[b] > 0])
        h = outs[k] / faced[k]
        coef = np.polyfit(np.log(mid[k]), np.log(h), deg, w=np.sqrt(outs[k]))
        return lambda b: float(np.exp(np.polyval(coef, np.log(mid[b]))))

    res = []
    for b in fit_bands:
        f = fit(b)
        e = faced[b] * f(b)
        res.append({"band": f"{b * 10}s", "lo": b * 10, "obs": outs[b], "exp": e, "ratio": outs[b] / e,
                    "rate": outs[b] / faced[b], "fit_rate": f(b), "balls": faced[b]})
    r9 = next(x for x in res if x["lo"] == 90)
    ratios = np.array([x["ratio"] for x in res])
    return {"obs": r9["obs"], "exp": r9["exp"], "ratio": r9["ratio"], "p": float(poisson.sf(r9["obs"] - 1, r9["exp"])),
            "bands": res, "rank": int((ratios >= r9["ratio"] - 1e-12).sum()), "n_bands": len(res), "balls_90": r9["balls"]}


def clutch_persistence(M, comp="IPL", min_close=3, seed=21):
    """If 'clutch' were a team skill, a team's close-finish record in one season would predict the next.
    Correlation of team close-game win% in consecutive seasons, with a bootstrap interval."""
    s = M[(M["comp"] == comp) & M["decided"]].assign(close=close_flag(M)[(M["comp"] == comp) & M["decided"]])
    s = s[s["close"]]
    rows = []
    for (y, t), g in pd.concat([s.assign(team=s["team1"]), s.assign(team=s["team2"])]).groupby(["year", "team"]):
        rows.append({"year": y, "team": t, "n": len(g), "rate": float((g["win_team"] == t).mean())})
    df = pd.DataFrame(rows)
    df = df[df["n"] >= min_close]
    nxt = df.assign(year=df["year"] - 1)
    pair = df.merge(nxt, on=["year", "team"], suffixes=("", "_next"))
    r, lo, hi = T.bootstrap_corr(pair["rate"], pair["rate_next"], n=3000, seed=seed)
    return {"r": r, "lo": lo, "hi": hi, "pairs": len(pair), "x": pair["rate"].values, "y": pair["rate_next"].values}
