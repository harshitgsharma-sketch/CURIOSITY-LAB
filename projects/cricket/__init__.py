"""Dashboard 1 · Luck or Skill? Popular cricket beliefs tested against chance with Cricsheet ball-by-ball data."""
import numpy as np
import pandas as pd

from shared import page as P
from shared import stats as T

from . import analysis as A
from . import data, geo

SEG = {"Tests": "Tests", "ODIs": "ODIs", "T20Is": "T20Is", "IPL": "IPL"}
COMP_COLOR = {"Tests": "--accent", "ODIs": "--accent-2", "T20Is": "--c3", "IPL": "--c4"}


def _pct(x, nd=0):
    return P.pct(x, nd)


def _pts(x):
    """Signed percentage points."""
    return f"{100 * x:+.1f} pts"


def _verdict(p, adj, effect_ok=True):
    """Holds up = passes after Holm correction AND the effect is big enough to matter;
    Partly holds = passes only before correction, or real but tiny; else Doesn't hold."""
    if not np.isfinite(p):
        return "descriptive"
    if adj < 0.05:
        return "supported" if effect_ok else "mixed"
    return "mixed" if p < 0.05 else "not supported"


def _share_verdict(lo, hi, bar=0.5):
    """For a luck share with an interval: Holds up (mostly luck) if the whole interval is above the bar."""
    if lo > bar:
        return "supported"
    if hi < bar:
        return "not supported"
    return "mixed"


LEAD = {"supported": "Yes", "mixed": "Probably, but not proven", "not supported": "No", "descriptive": "Can't tell"}


def build():
    d = data.load()
    M = A.prepare(d)
    B = d["bat"]
    p1 = A.elo(M)
    last_year = int(M["year"].max())
    ipl_last = int(M.loc[M["comp"] == "IPL", "year"].max())

    # ------------------------------------------------------------ run every test
    toss, toss_all = A.toss(M)
    home = A.home(M)
    home_recent = A.home(M, since=last_year - 2)
    hk = sum(home[c]["k"] for c in A.COMPS)
    hn = sum(home[c]["n"] for c in A.COMPS)
    home_pool = {"k": hk, "n": hn, "rate": hk / hn, "p": T.binom_p(hk, hn), "ci": T.binom_ci(hk, hn)}
    home_adj = A.home_elo(M, p1)          # pre-registered R3: this test, not the raw 50% one, goes into the Holm family
    team_tables = {c: A.home_by_team(M, c, A.FULL_MEMBERS if c != "IPL" else sorted(geo.IPL_HOME), min_n=10) for c in A.COMPS}
    luck = {c: A.luck(M, c) for c in A.COMPS}
    ipl_season = A.season_luck_ci(M, ipl_last)
    hot_pool = A.hot_hand(B, M, A.COMPS, block="player-year")       # fair null: keeps form that drifts over a career
    hot_career = A.hot_hand(B, M, A.COMPS, block="player")          # first build's null, kept as a comparison
    # Pre-registered R7: other definitions of a 'big' score. cr-hot moves up only if every alternative passes after Holm.
    hot_alt = {"100 / 50": A.hot_hand(B, M, A.COMPS, n_perm=500, block="player-year", big=A.BIG_HIGH),
               "own top 20%": A.hot_hand(B, M, A.COMPS, n_perm=500, block="player-year", big="own")}
    hot_alt_adj = dict(zip(hot_alt, T.holm([r["p"] for r in hot_alt.values()])))
    hot = {c: A.hot_hand(B, M, c, n_perm=500, block="player-year") for c in A.COMPS}
    chase = {c: A.chasing(M, c) for c in ("T20Is", "IPL")}
    nin = A.nineties(B)                       # per run reached (first build)
    ninb = A.nineties_per_ball(B, d["bands"])  # per ball faced (primary: batters slow down near 100)
    persist = A.clutch_persistence(M)
    clutch = A.clutch(M, p1)
    clus_test = A.clustering(d["balls"], B, "Tests")
    clus_lim = A.clustering(d["balls"], B, ["ODIs", "T20Is", "IPL"])
    clus = {c: A.clustering(d["balls"], B, c, n_boot=100) for c in A.COMPS}
    imp = A.impact_player(M)

    # ------------------------------------------------------------ Rajasthan Royals and Jaipur
    RR = "Rajasthan Royals"
    rr = M[(M["comp"] == "IPL") & ((M["team1"] == RR) | (M["team2"] == RR)) & M["decided"]]
    rr_home = ((rr["home"] == "team1") & (rr["team1"] == RR)) | ((rr["home"] == "team2") & (rr["team2"] == RR))
    rr_away = rr["home"].isin(["team1", "team2"]) & ~rr_home
    rr_won = rr["win_team"] == RR
    rh_k, rh_n, ra_k, ra_n = int(rr_won[rr_home].sum()), int(rr_home.sum()), int(rr_won[rr_away].sum()), int(rr_away.sum())
    rr_gap, p_rr_home = T.two_prop(rh_k, rh_n, ra_k, ra_n)
    ipl_clean = M[(M["comp"] == "IPL") & M["decided"] & M["clean_limited"]]
    jp = ipl_clean[ipl_clean["city"] == "Jaipur"]
    rest = ipl_clean[ipl_clean["city"] != "Jaipur"]
    jp_k, jp_n, rs_k, rs_n = int(jp["chase_won"].sum()), len(jp), int(rest["chase_won"].sum()), len(rest)
    jp_gap, p_jp = T.two_prop(jp_k, jp_n, rs_k, rs_n)
    ipl_dec = M[(M["comp"] == "IPL") & M["decided"]]
    recs = pd.concat([ipl_dec.assign(team=ipl_dec["team1"]), ipl_dec.assign(team=ipl_dec["team2"])])
    recs["w"] = recs["win_team"] == recs["team"]
    tbl = recs.groupby(["year", "team"])["w"].agg(["sum", "size"]).reset_index()
    tbl["pct"] = tbl["sum"] / tbl["size"]
    tbl["rank"] = tbl.groupby("year")["pct"].rank(ascending=False, method="min")
    tbl["teams"] = tbl.groupby("year")["team"].transform("size")
    rr_seasons = tbl[tbl["team"] == RR].set_index("year")
    rr_all_k, rr_all_n = int(rr_won.sum()), len(rr)

    # ------------------------------------------------------------ one family of primary tests → Holm
    fam = {
        "toss": toss_all["p"], "home": home_adj["p"], "hot": hot_pool["p"], "chase-ipl": chase["IPL"]["p"],
        "chase-t20i": chase["T20Is"]["p"], "chase-trend": chase["IPL"]["trend_p"], "nineties": ninb["p"],
        "clutch": clutch["p"], "cluster-tests": clus_test["p"], "cluster-limited": clus_lim["p"], "impact": imp["p"],
        "rr-home": p_rr_home, "jaipur-chase": p_jp,
    }
    adj = dict(zip(fam, T.holm(list(fam.values()))))
    hot_adj = dict(zip(A.COMPS, T.holm([hot[c]["p"] for c in A.COMPS])))

    # ------------------------------------------------------------ claims
    claims = []
    tb = toss["Tests"]
    toss_edge = toss_all["rate"] - 0.5
    v_toss = _verdict(toss_all["p"], adj["toss"], abs(toss_edge) >= 0.02)
    toss_take = ("Barely: toss winners win " + _pct(toss_all["rate"], 1) + " of decided matches, close to a coin flip."
                 if abs(toss_edge) < 0.02 else
                 f"Toss winners win {_pct(toss_all['rate'], 1)} of decided matches.")
    if tb["p"] < 0.05:
        toss_take += f" Tests are the exception to watch: {_pct(tb['rate'], 1)} ({P.fmt_p(tb['p'])}, {P.survives(tb['p'], tb['adj'])})."
    claims.append(P.claim("cr-toss", "Winning the toss wins the match", toss_take,
                          f"{toss_all['k']:,} of {toss_all['n']:,} decided men's matches vs a 50% base rate ({_pts(toss_edge)}; {P.fmt_p(toss_all['p'])}).",
                          v_toss, "Does winning the toss win the match?", None,
                          {"kind": "p", "value": toss_all["p"], "adj": adj["toss"]},
                          null=P.coin_world(toss_all["k"], toss_all["n"], 0.5, "two", "matches won by the toss winner")))

    v_home = _verdict(home_adj["p"], adj["home"], home_adj["excess"] >= 0.03) if home_adj["excess"] > 0 else "not supported"
    tt_odi = team_tables["ODIs"]
    claims.append(P.claim("cr-home", "Teams win more at home",
                          f"{'Yes' if v_home == 'supported' else 'Only weakly' if home_adj['excess'] > 0 else 'No'}: home sides win {_pct(home_pool['rate'])} of decided matches "
                          f"(Tests {_pct(home['Tests']['rate'])}, ODIs {_pct(home['ODIs']['rate'])}, T20Is {_pct(home['T20Is']['rate'])}, IPL {_pct(home['IPL']['rate'])}); "
                          f"allowing for team strength, they win {_pts(home_adj['excess'])} more often than their Elo ratings predict.",
                          f"{home_adj['n']:,} decided matches with a home side: {_pct(home_adj['rate'])} won vs {_pct(home_adj['expected'])} expected from pre-match Elo "
                          f"(z = {home_adj['z']:.1f}, {P.fmt_p(home_adj['p'])}; pre-registered R3). Raw rate vs 50%: {P.fmt_p(home_pool['p'])}. "
                          f"In ODIs {tt_odi[1]} of {len(tt_odi[0])} full members do better at home than away.",
                          v_home, "Home advantage by format", None, {"kind": "p", "value": home_adj["p"], "adj": adj["home"]},
                          null=P.coin_world(home_pool["k"], home_pool["n"], 0.5, "two", "matches won by the home side")))

    for c in A.COMPS:
        L = luck[c]
        v = _share_verdict(L["lo"], L["hi"])
        word = {"supported": "Mostly luck", "mixed": "About half luck", "not supported": "Mostly skill"}[v]
        claims.append(P.claim(f"cr-luck-{c.lower()}", f"{c}: a season's win records are mostly luck" if c != "IPL" else "The IPL table is mostly luck",
                              f"{word}: chance alone explains about {_pct(L['share'])} of the spread in {'team-season' if c != 'IPL' else 'IPL team'} win records "
                              f"(95% range {_pct(L['lo'])}–{_pct(L['hi'])}).",
                              f"{L['team_seasons']} team-seasons{' between full members' if c != 'IPL' else ''}, median {L['games_per']:.0f} matches each; "
                              f"spread of win% {_pct(L['obs_sd'])} vs {_pct(L['luck_sd'])} from coin flips alone.",
                              v, "How much of winning is luck?", SEG[c],
                              {"kind": "share", "value": L["share"], "lo": L["lo"], "hi": L["hi"], "label": "luck share"}, tags=["headline"]))

    v_hot = _verdict(hot_pool["p"], adj["hot"], hot_pool["excess"] >= 2)
    if v_hot == "not supported" and all(a < 0.05 for a in hot_alt_adj.values()):
        v_hot = "mixed"
    hot_alt_txt = "; ".join(f"{k}: {r['excess']:+.1f} runs ({P.fmt_p(r['p'])})" for k, r in hot_alt.items())
    claims.append(P.claim("cr-hot", "Batters have a hot hand",
                          (f"A tiny one at most: after a big score the next innings is {hot_pool['excess']:+.1f} runs above what shuffling a batter's innings gives."
                           if hot_pool["excess"] > 0 else "No: after a big score the next innings is no better than chance predicts."),
                          f"{hot_pool['n_big']:,} big scores by {hot_pool['players']:,} batters across all formats; {P.fmt_p(hot_pool['p'])}, {P.survives(hot_pool['p'], adj['hot'])}. "
                          f"Other definitions of a big score (pre-registered R7) — {hot_alt_txt}.",
                          v_hot, "The hot hand: does a big score predict the next one?", None,
                          {"kind": "p", "value": hot_pool["p"], "adj": adj["hot"]}))

    ci_, ct_ = chase["IPL"], chase["T20Is"]
    claims.append(P.claim("cr-chase-ipl", "Chasing is an advantage in the IPL",
                          f"{'Yes' if ci_['p'] < 0.05 else 'No'}: chasing sides win {_pct(ci_['rate'], 1)} of decided IPL games ({_pts(ci_['rate'] - 0.5)} over a coin flip).",
                          f"{ci_['k']} of {ci_['n']} decided games without rain revisions; {P.fmt_p(ci_['p'])}, {P.survives(ci_['p'], adj['chase-ipl'])}.",
                          _verdict(ci_["p"], adj["chase-ipl"], ci_["rate"] - 0.5 >= 0.02), "Chasing win rate by season", "IPL",
                          {"kind": "p", "value": ci_["p"], "adj": adj["chase-ipl"]},
                          null=P.coin_world(ci_["k"], ci_["n"], 0.5, "two", "IPL games won by the chasing side")))
    claims.append(P.claim("cr-chase-t20i", "Chasing is an advantage in T20 internationals",
                          f"{'Yes' if ct_['p'] < 0.05 else 'No'}: chasing sides win {_pct(ct_['rate'], 1)} of decided men's T20Is.",
                          f"{ct_['k']:,} of {ct_['n']:,} decided games; {P.fmt_p(ct_['p'])}.",
                          _verdict(ct_["p"], adj["chase-t20i"], ct_["rate"] - 0.5 >= 0.02), "Chasing win rate by season", "T20Is",
                          {"kind": "p", "value": ct_["p"], "adj": adj["chase-t20i"]},
                          null=P.coin_world(ct_["k"], ct_["n"], 0.5, "two", "T20Is won by the chasing side")))
    claims.append(P.claim("cr-chase-trend", "The IPL's chasing edge has grown over the years",
                          f"{'Yes' if ci_['trend_p'] < 0.05 else 'No clear trend'}: the chase win rate moved {_pts(ci_['trend'])} per decade.",
                          f"Season-block permutation over {len(ci_['seasons'])} seasons; {P.fmt_p(ci_['trend_p'])}.",
                          _verdict(ci_["trend_p"], adj["chase-trend"]), "Chasing win rate by season", "IPL",
                          {"kind": "p", "value": ci_["trend_p"], "adj": adj["chase-trend"]}))
    claims.append(P.claim("cr-dew", "Dew makes chasing easier in night games",
                          "Can't be tested here: Cricsheet doesn't record start times or day/night status.",
                          "Needs match start times (or a day/night flag) to compare evening and afternoon games.",
                          "descriptive", "Chasing win rate by season", "IPL"))

    v_nin = _verdict(ninb["p"], adj["nineties"], ninb["ratio"] >= 1.1)
    if ninb["ratio"] > 1 and ninb["p"] < 0.05:
        nin_take = f"Per ball faced, batters in the 90s get out {_pct(ninb['ratio'] - 1)} more often than the smooth curve predicts."
    elif ninb["ratio"] > 1:
        nin_take = (f"No real sign of it: per ball faced, the 90s are {_pct(ninb['ratio'] - 1)} riskier than the smooth curve, within chance. "
                    f"Per run they look safer ({_pct(1 - nin['ratio'])} fewer dismissals) because batters slow down.")
    else:
        nin_take = (f"No: per ball faced, batters in the 90s get out {_pct(1 - ninb['ratio'])} less often than the smooth curve predicts; "
                    "the riskiest stretch comes just after reaching 100.")
    claims.append(P.claim("cr-nineties", "Batters get nervous in the nineties", nin_take,
                          f"{ninb['obs']:.0f} dismissals in {ninb['balls_90']:,.0f} balls faced on 90–99 vs {ninb['exp']:.0f} expected (Tests and ODIs); "
                          f"{P.fmt_p(ninb['p'])}; the 90s rank {ninb['rank']} of {ninb['n_bands']} score bands.",
                          v_nin, "The nervous nineties, per ball faced", None, {"kind": "p", "value": ninb["p"], "adj": adj["nineties"]}))

    cc = clutch["close"]
    claims.append(P.claim("cr-clutch", "Stronger teams win the close ones",
                          f"No: in close finishes the stronger side wins {_pct(cc['rate'])}, near a coin flip and below the {_pct(cc['exp_rate'])} their ratings predict."
                          if cc["rate"] < cc["exp_rate"] else
                          f"In close finishes the stronger side wins {_pct(cc['rate'])} vs {_pct(cc['exp_rate'])} predicted.",
                          f"{cc['n']:,} close limited-overs finishes; favourite judged by pre-match Elo; {P.fmt_p(clutch['p'])} for 'better than predicted'. "
                          f"An IPL team's close-finish record doesn't carry to the next season (correlation {persist['r']:+.2f}, 95% range {persist['lo']:+.2f} to {persist['hi']:+.2f}).",
                          _verdict(clutch["p"], adj["clutch"]), "Clutch: who wins close finishes?", None,
                          {"kind": "p", "value": clutch["p"], "adj": adj["clutch"]}))

    def clus_claim(cid, label, R, key, seg):
        up = R["rr"] > 1
        v = _verdict(R["p"], adj[key], up and R["rr"] >= 1.05) if up else ("not supported" if R["p"] >= 0.05 or not up else "not supported")
        take = (f"Yes, modestly: a wicket is {_pct(R['rr'] - 1)} more likely in the 6 balls after a wicket than at the same stage otherwise."
                if up and R["p"] < 0.05 else
                f"No — the reverse: the 6 balls after a wicket are {_pct(1 - R['rr'])} safer than the same stage otherwise; new batters play themselves in."
                if not up and R["p"] < 0.05 else "No: wickets are no more likely just after a wicket.")
        return P.claim(cid, f"{label}: one wicket brings another", take,
                       f"Risk ratio {R['rr']:.2f} (95% range {R['lo']:.2f}–{R['hi']:.2f}) over {R['balls']:,} balls, matched on over and wickets down; {P.fmt_p(R['p'])}.",
                       v, "Do wickets come in clusters?", seg, {"kind": "p", "value": R["p"], "adj": adj[key]})

    claims.append(clus_claim("cr-cluster-tests", "Tests", clus_test, "cluster-tests", "Tests"))
    claims.append(clus_claim("cr-cluster-limited", "ODIs and T20s", clus_lim, "cluster-limited", None))

    v_imp = _verdict(imp["p"], adj["impact"], imp["did"] >= 5)
    claims.append(P.claim("cr-impact", "The Impact Player rule inflated IPL scores",
                          f"{LEAD[v_imp]}: first-innings totals rose {imp['raw_jump']:+.0f} runs from {imp['years'][0]}–{imp['rule'] - 1} to {imp['rule']}–{imp['years'][-1]}, "
                          f"{imp['did']:+.0f} more than in T20 internationals over the same years.",
                          f"Season-level comparison against T20Is between full members; {imp['n_null']} possible splits of the seasons; {P.fmt_p(imp['p'])}.",
                          v_imp, "The Impact Player rule and IPL scores", "IPL",
                          {"kind": "p", "value": imp["p"], "adj": adj["impact"]}))

    v_rr = _verdict(p_rr_home, adj["rr-home"], rr_gap >= 0.08) if rr_gap > 0 else "not supported"
    v_jp = _verdict(p_jp, adj["jaipur-chase"], jp_gap >= 0.05) if jp_gap > 0 else "not supported"
    claims.append(P.claim("cr-rr-home", "Rajasthan Royals are much stronger at home",
                          f"{('Not proven' if v_rr == 'not supported' else LEAD[v_rr]) if rr_gap > 0 else 'No'}: RR won {_pct(rh_k / rh_n)} of home games (Jaipur, and Guwahati in recent seasons) vs {_pct(ra_k / ra_n)} away "
                          f"({_pts(rr_gap)}).",
                          f"{rh_n} home and {ra_n} away decided games, 2008–{ipl_last}; two-proportion test {P.fmt_p(p_rr_home)}. Neutral seasons (2009, 2020–22) left out.",
                          v_rr, "Rajasthan Royals, season by season", "IPL", {"kind": "p", "value": p_rr_home, "adj": adj["rr-home"]}, tags=["rajasthan"]))
    claims.append(P.claim("cr-jaipur-chase", "Chasing is easier at Jaipur's Sawai Mansingh Stadium",
                          f"{('Not proven' if v_jp == 'not supported' else LEAD[v_jp]) if jp_gap > 0 else 'No'}: chasing sides won {_pct(jp_k / jp_n)} of IPL games in Jaipur vs {_pct(rs_k / rs_n)} at other grounds ({_pts(jp_gap)}).",
                          f"{jp_n} decided games in Jaipur without rain revisions; two-proportion test {P.fmt_p(p_jp)}.",
                          v_jp, "Rajasthan Royals, season by season", "IPL", {"kind": "p", "value": p_jp, "adj": adj["jaipur-chase"]}, tags=["rajasthan"]))

    # ------------------------------------------------------------ panels
    panels = []
    yrs_rr = list(rr_seasons.index)
    panels.append(P.local(P.chart(
        "Rajasthan Royals, season by season",
        f"RR's share of decided games won each IPL season (bar labels: finishing position by win rate). Dashed: 50%. With the IPL table about {_pct(luck['IPL']['share'])} luck, "
        "a single season says little about how good a team really is.",
        [P.bars(yrs_rr, P.ys(rr_seasons["pct"].values), "Win rate", ["--accent-2" if x >= 0.5 else "--accent" for x in rr_seasons["pct"].values],
                text=[f"#{int(r_)}" for r_ in rr_seasons["rank"]], hover="%{x}: %{y:.0%}<extra></extra>")],
        {"yaxis": {"tickformat": ".0%", "range": [0, 1]}, "xaxis": {"dtick": 2}, "showlegend": False}, [P.hline(0.5, "--muted", "dash")], wide=True)))
    panels.append(P.local(P.tiles(
        "Jaipur and the Royals in numbers", "Decided IPL games only; rain-revised games left out of the chasing figures.",
        [{"value": _pct(rh_k / rh_n), "label": f"RR home win rate ({rh_n} games)"}, {"value": _pct(ra_k / ra_n), "label": f"RR away win rate ({ra_n} games)"},
         {"value": _pct(jp_k / jp_n), "label": f"Chasing sides' win rate in Jaipur ({jp_n} games)"}, {"value": _pct(rr_all_k / rr_all_n), "label": f"RR overall, 2008–{ipl_last}"}])))
    # Now
    rec = home_recent
    rk = sum(rec[c]["k"] for c in ("Tests", "ODIs", "T20Is"))
    rn = sum(rec[c]["n"] for c in ("Tests", "ODIs", "T20Is"))
    recent_toss = M[(M["year"] >= last_year - 1) & M["decided"] & M["toss_winner"].notna()]
    rt_k, rt_n = int(recent_toss["toss_won"].sum()), len(recent_toss)
    ipl_now = M[(M["comp"] == "IPL") & (M["year"] == ipl_last)]
    imp_last = float(imp["ipl"].loc[ipl_last, "mean"]) if ipl_last in imp["ipl"].index else np.nan
    now_tiles = [
        {"value": ("≈ all luck" if ipl_season["p"] > 0.05 else _pct(ipl_season["share"])), "label": f"IPL {ipl_last}: final table vs coin flips ({ipl_season['teams']} teams, {P.fmt_p(ipl_season['p'])})"},
        {"value": _pct(rk / rn), "label": f"Home win rate in internationals {last_year - 2}–{last_year} ({rn:,} decided)"},
        {"value": _pct(rt_k / rt_n, 1), "label": f"Toss winners' win rate {last_year - 1}–{last_year} ({rt_n:,} matches)"},
        {"value": _pct(ci_["last_rate"]), "label": f"IPL {ci_['last_year']}: chasing sides' win rate ({ci_['last_n']} games)"},
        {"value": f"{imp_last:.0f}", "label": f"IPL {ipl_last}: average first-innings total"},
    ]
    panels.append(P.current(P.tiles("Latest readings", f"From the newest data (to {M['date'].max():%d %b %Y}). One season is a small sample: see the trust labels on the Now page.", now_tiles, wide=True)))

    # Key 1: luck share
    comps = A.COMPS
    lshare = [luck[c]["share"] for c in comps]
    panels.append(P.key(P.chart(
        "How much of winning is luck?",
        "Share of the spread in team win records that coin flips alone would produce, keeping the real fixture list. "
        "100% means the table looks exactly like a lottery; bars show the 95% range from resampling whole seasons. "
        "Internationals use matches between the 11 full members in Cricsheet; IPL uses every season since 2008.",
        [P.bars(comps, P.ys(lshare), "Luck share", [COMP_COLOR[c] for c in comps],
                text=[_pct(v) for v in lshare],
                err=([max(luck[c]["share"] - luck[c]["lo"], 0) for c in comps], [max(luck[c]["hi"] - luck[c]["share"], 0) for c in comps]),
                hover="%{x}: %{y:.0%} luck<extra></extra>")],
        {"yaxis": {"title": {"text": "share of spread due to chance"}, "tickformat": ".0%", "range": [0, 1.12]}, "showlegend": False},
        [P.hline(0.5, "--muted", "dash")], annotations=[P.label(3.45, 0.5, "half luck", "--muted", "right")])))

    # Key 2: toss
    tr = [toss[c]["rate"] for c in comps]
    panels.append(P.key(P.chart(
        "Does winning the toss win the match?",
        f"Toss winners' share of decided matches, with 95% Wilson intervals; dashed line = 50% coin flip. "
        f"Tests: {P.fmt_p(toss['Tests']['p'])} (Holm-adjusted {P.fmt_p(toss['Tests']['adj']).replace('p ', '')}); "
        f"ODIs {P.fmt_p(toss['ODIs']['p'])}; T20Is {P.fmt_p(toss['T20Is']['p'])}; IPL {P.fmt_p(toss['IPL']['p'])}.",
        [P.bars(comps, P.ys(tr), "Toss winner won", [COMP_COLOR[c] for c in comps], text=[_pct(v, 1) for v in tr],
                err=([toss[c]["rate"] - toss[c]["ci"][0] for c in comps], [toss[c]["ci"][1] - toss[c]["rate"] for c in comps]),
                hover="%{x}: %{y:.1%}<extra></extra>")],
        {"yaxis": {"tickformat": ".0%", "range": [0.4, 0.62], "title": {"text": "toss winner's win rate"}}, "showlegend": False},
        [P.hline(0.5, "--muted", "dash")])))

    # Key 3: home
    hr = [home[c]["rate"] for c in comps]
    panels.append(P.key(P.chart(
        "Home advantage by format",
        "Home sides' share of decided matches where one team was at home (95% intervals). Neutral venues are left out; "
        "for the IPL, a team's home ground, excluding seasons played away from home grounds (2009, 2020–2022).",
        [P.bars(comps, P.ys(hr), "Home side won", [COMP_COLOR[c] for c in comps], text=[_pct(v) for v in hr],
                err=([home[c]["rate"] - home[c]["ci"][0] for c in comps], [home[c]["ci"][1] - home[c]["rate"] for c in comps]),
                hover="%{x}: %{y:.1%}<extra></extra>")],
        {"yaxis": {"tickformat": ".0%", "range": [0.4, 0.72], "title": {"text": "home side's win rate"}}, "showlegend": False},
        [P.hline(0.5, "--muted", "dash")])))

    # Key 4: hot hand
    ex = [hot[c]["effect"] for c in comps]
    panels.append(P.key(P.chart(
        "The hot hand: does a big score predict the next one?",
        "After a big score (50+ in Tests/ODIs, 30+ in T20s), how far the next innings lands above (+) or below (−) that batter's own average. "
        "Grey bars: the 95% range when each batter's innings within a year are shuffled into random order — what 'no hot hand' looks like. "
        "It sits below zero because a big score is removed from the pool the next innings is drawn from. Batters with 20+ innings in the format.",
        [{"type": "bar", "x": comps, "y": P.ys([hot[c]["null_hi"] - hot[c]["null_lo"] for c in comps]), "base": P.ys([hot[c]["null_lo"] for c in comps]),
          "name": "No hot hand (95% range)", "marker": {"color": "--muted@0.3"}, "hoverinfo": "skip", "width": 0.5},
         P.points(comps, P.ys(ex), "Actual", "--accent", size=11,
                  hover="%{x}: %{y:+.1f} runs<extra></extra>")],
        {"yaxis": {"title": {"text": "runs vs own average, next innings"}, "zeroline": True}, "barmode": "overlay"},
        [P.hline(0, "--line", "solid")])))

    # Key 5: nineties per ball
    nb = ninb["bands"]
    panels.append(P.key(P.chart(
        "The nervous nineties, per ball faced",
        f"Dismissals per 100 balls faced at each score band (Tests and ODIs), against a smooth curve fitted with that band left out. "
        f"90–99: {ninb['obs']:.0f} dismissals vs {ninb['exp']:.0f} expected ({ninb['ratio']:.2f}×, {P.fmt_p(ninb['p'])}).",
        [P.bars([b["band"] for b in nb], P.ys([100 * b["rate"] for b in nb], 3), "Actual",
                ["--accent-2" if b["lo"] == 90 else "--accent" for b in nb], hover="%{x}: %{y:.2f} per 100 balls<extra></extra>"),
         P.line([b["band"] for b in nb], P.ys([100 * b["fit_rate"] for b in nb], 3), "Smooth curve (each band left out)", "--ink", width=1.5, dash="dot", mode="lines+markers", marker={"size": 5})],
        {"yaxis": {"title": {"text": "dismissals per 100 balls"}}, "xaxis": {"title": {"text": "batter's score band"}}})))

    # Support: nineties per run
    r, dm = nin["reached"], nin["dismissed"]
    s_axis = np.arange(20, 171)
    haz = dm[s_axis] / np.maximum(r[s_axis], 1)
    panels.append(P.support(P.chart(
        "The nervous nineties, per run",
        f"Chance of getting out at each score among batters who reached it (Tests and ODIs) — the first build's measure. Batters slow down near 100, "
        f"so per run the 90s look safe even if each ball is as risky as usual. The line is a smooth curve fitted without the 90s. "
        f"Observed in the 90s: {nin['obs']:.0f} dismissals vs {nin['exp']:.0f} expected ({nin['ratio']:.2f}×).",
        [P.points(P.ys(s_axis), P.ys(haz, 5), "Out at this score", "--accent", size=5, hover="%{x} runs: %{y:.2%}<extra></extra>"),
         P.line(P.ys(nin["curve_s"]), P.ys(nin["curve"], 5), "Smooth curve (fitted without 90–99)", "--accent-2", width=2)],
        {"xaxis": {"title": {"text": "batter's score"}}, "yaxis": {"title": {"text": "chance of getting out at this score"}, "tickformat": ".1%"}},
        [P.vrect(89.5, 99.5, "--muted@0.15")], annotations=[P.label(94.5, 1, "90s", "--muted", "center", "top", "paper")])))

    # Key 6: chasing
    traces = []
    for c in ("IPL", "T20Is"):
        se = chase[c]["seasons"]
        traces.append(P.line(P.xs(se.index), P.ys(se["mean"]), f"{c} ({_pct(chase[c]['rate'], 1)} overall)", COMP_COLOR[c], mode="lines+markers",
                             marker={"size": 6}, hover=c + " %{x}: %{y:.0%}<extra></extra>"))
    panels.append(P.key(P.chart(
        "Chasing win rate by season",
        f"Share of decided games won by the side batting second (games with DLS target changes excluded). "
        f"IPL trend {_pts(ci_['trend'])} per decade ({P.fmt_p(ci_['trend_p'])}, seasons shuffled as blocks). "
        "Day/night and dew can't be separated: Cricsheet has no start times.",
        traces, {"yaxis": {"tickformat": ".0%", "title": {"text": "chasing side won"}}, "xaxis": {"dtick": 2}},
        [P.hline(0.5, "--muted", "dash")], wide=True)))

    # Key 7: clutch
    co = clutch["other"]
    panels.append(P.key(P.chart(
        "Clutch: who wins close finishes?",
        "How often the stronger side (higher Elo rating before the match) wins, against how often its rating says it should. "
        "Close finishes: T20 by ≤10 runs or ≤6 balls to spare, ODI ≤20 runs or ≤12 balls, plus ties. Pairings within 5 points of 50/50 left out.",
        [P.bars(["Close finishes", "All other games"], P.ys([cc["exp_rate"], co["exp_rate"]]), "Predicted by rating", "--muted@0.5",
                hover="%{x}: predicted %{y:.0%}<extra></extra>"),
         P.bars(["Close finishes", "All other games"], P.ys([cc["rate"], co["rate"]]), "Actual", "--accent", text=[_pct(cc["rate"]), _pct(co["rate"])],
                err=([cc["rate"] - cc["ci"][0], co["rate"] - co["ci"][0]], [cc["ci"][1] - cc["rate"], co["ci"][1] - co["rate"]]),
                hover="%{x}: actual %{y:.0%}<extra></extra>")],
        {"yaxis": {"tickformat": ".0%", "range": [0, 0.85], "title": {"text": "stronger side won"}}},
        [P.hline(0.5, "--muted", "dash")])))
    panels.append(P.support(P.chart(
        "Is 'clutch' a repeatable team skill?",
        f"Each dot is an IPL team: its close-finish win rate one season (across) and the next season (up), teams with 3+ close finishes. "
        f"A real skill would line up; correlation {persist['r']:+.2f} (95% range {persist['lo']:+.2f} to {persist['hi']:+.2f}, {persist['pairs']} team pairs).",
        [P.points(P.ys(persist["x"]), P.ys(persist["y"]), "Team-season", "--c4", size=7, hover="this season %{x:.0%} → next %{y:.0%}<extra></extra>")],
        {"xaxis": {"tickformat": ".0%", "title": {"text": "close-finish win rate, season N"}},
         "yaxis": {"tickformat": ".0%", "title": {"text": "season N+1"}}, "showlegend": False},
        [P.hline(0.5, "--muted", "dash"), P.vline(0.5, "--muted", "dash")]), "IPL"))

    # Key 8: wicket clustering
    traces = []
    for c in comps:
        bs = clus[c]["by_since"]
        bs = bs[bs.index <= 36]
        traces.append(P.line(P.xs(bs.index), P.ys(bs["mean"] / clus[c]["base"]), c, COMP_COLOR[c], mode="lines",
                             hover=c + ", %{x} balls since: %{y:.2f}×<extra></extra>"))
    panels.append(P.key(P.chart(
        "Do wickets come in clusters?",
        "Wicket rate by legal balls since the last wicket, relative to each format's usual rate (1 = normal). "
        f"Matched on over and wickets down, the 6 balls after a wicket have risk ratio {clus_test['rr']:.2f} in Tests and {clus_lim['rr']:.2f} in limited-overs cricket.",
        traces, {"xaxis": {"title": {"text": "legal balls since the last wicket"}}, "yaxis": {"title": {"text": "wicket rate vs normal"}}},
        [P.hline(1, "--muted", "dash"), P.vrect(-0.5, 5.5, "--muted@0.12")], wide=True)))

    # Key 9: impact player
    ii, t2 = imp["ipl"], imp["t20"]
    panels.append(P.key(P.chart(
        "The Impact Player rule and IPL scores",
        f"Average first-innings total in full 20-over innings: IPL vs T20 internationals between full members. Rule from {imp['rule']} (shaded). "
        f"The IPL's lead over T20Is grew by {imp['did']:+.0f} runs ({P.fmt_p(imp['p'])}, all {imp['n_null']} ways of splitting the seasons).",
        [P.line(P.xs(ii.index), P.ys(ii["mean"], 1), "IPL", COMP_COLOR["IPL"], mode="lines+markers", marker={"size": 6}),
         P.line(P.xs(t2.index), P.ys(t2["mean"], 1), "T20Is (full members)", COMP_COLOR["T20Is"], mode="lines+markers", marker={"size": 6})],
        {"yaxis": {"title": {"text": "first-innings runs"}}, "xaxis": {"dtick": 1}},
        [P.vrect(imp["rule"] - 0.5, max(imp["years"]) + 0.5, "--muted@0.12")])))

    # Support: luck per IPL season
    ps = luck["IPL"]["per_season"]
    yrs = sorted(ps)
    panels.append(P.support(P.chart(
        "IPL luck share, season by season",
        "Each season alone (8–10 teams, 14+ games each) is a small sample, so single seasons swing widely; values above 100% "
        "mean that season's table was even flatter than coin flips would usually give. Read the pooled figure, not one year.",
        [P.bars(yrs, P.ys([min(ps[y]["share"], 1.6) for y in yrs]), "Luck share", COMP_COLOR["IPL"],
                hover="%{x}: %{y:.0%}<extra></extra>")],
        {"yaxis": {"tickformat": ".0%", "title": {"text": "luck share"}}, "xaxis": {"dtick": 2}, "showlegend": False},
        [P.hline(1, "--muted", "dash"), P.hline(luck["IPL"]["share"], COMP_COLOR["IPL"], "dot")]), "IPL"))

    # Support: toss decisions
    rows = []
    for c in comps:
        t = toss[c]
        (kb, nb), (kf, nf) = t["by"]["bat"], t["by"]["field"]
        rows.append([c, f"{t['field_share']:.0%}", f"{kb / nb:.1%}" if nb else "–", f"{kf / nf:.1%}" if nf else "–",
                     f"{t['bat_first_rate']:.1%}", f"{t['draw_share']:.0%}" if c == "Tests" else "–"])
    panels.append(P.support(P.table(
        "Bat or bowl after winning the toss?",
        "How often toss winners chose to field, and how each choice worked out (share of decided matches won by the toss winner). "
        "'Side batting first won' ignores the toss entirely.",
        ["Format", "Chose to field", "Won after batting", "Won after fielding", "Side batting first won", "Draws"], rows)))

    # Support: home by team
    for c in ("Tests", "ODIs", "IPL"):
        df, pos, sp = team_tables[c]
        if not len(df):
            continue
        df = df.sort_values("gap", ascending=False)
        panels.append(P.support(P.table(
            f"Home vs away, team by team ({c})",
            f"{pos} of {len(df)} teams win more often at home than away (sign test {P.fmt_p(sp)}). "
            "Comparing each team with itself removes differences in team strength.",
            ["Team", "Home win %", "Away win %", "Gap", "Matches (home/away)"],
            [[r.team, f"{r.home_rate:.0%}", f"{r.away_rate:.0%}", f"{100 * r.gap:+.0f} pts", f"{r.home_n}/{r.away_n}"] for r in df.itertuples()]), c))

    # Support: India
    ind_rows = []
    for c in ("Tests", "ODIs", "T20Is"):
        df = team_tables[c][0]
        r_ = df[df["team"] == "India"]
        if len(r_):
            r_ = r_.iloc[0]
            ind_rows.append([c, f"{r_['home_rate']:.0%} ({r_['home_n']})", f"{r_['away_rate']:.0%} ({r_['away_n']})", f"{100 * r_['gap']:+.0f} pts"])
    if ind_rows:
        panels.append(P.support(P.table("India at home and away", "India's win rate in decided men's internationals since Cricsheet coverage begins (matches in brackets).",
                                        ["Format", "Home", "Away", "Gap"], ind_rows)))

    # Support: nineties placebo
    bands = nin["bands"]
    panels.append(P.support(P.chart(
        "Is the 90s band unusual? Every band tested the same way",
        f"Observed ÷ expected dismissals for each 10-run band, each fitted with that band left out. The 90s rank "
        f"{nin['rank']} of {nin['n_bands']} from the top. A real 'nervous nineties' would stick out above 1.",
        [P.bars([b["band"] for b in bands], P.ys([b["ratio"] for b in bands], 3), "Observed ÷ expected",
                ["--accent-2" if b["lo"] == 90 else "--accent" for b in bands], hover="%{x}: %{y:.2f}×<extra></extra>")],
        {"yaxis": {"title": {"text": "observed ÷ expected"}}, "showlegend": False}, [P.hline(1, "--muted", "dash")])))

    # Method: all tests with correction
    names = {"toss": "Toss winner wins (all formats)", "home": "Home side beats its Elo expectation", "hot": "Hot hand (all formats)",
             "chase-ipl": "Chasing edge, IPL", "chase-t20i": "Chasing edge, T20Is", "chase-trend": "IPL chasing trend",
             "nineties": "Nervous nineties", "clutch": "Favourites beat rating in close finishes", "cluster-tests": "Wicket clusters, Tests",
             "cluster-limited": "Wicket clusters, limited overs", "impact": "Impact Player scoring jump",
             "rr-home": "Rajasthan Royals home edge", "jaipur-chase": "Chasing edge in Jaipur"}
    verdict_of = {c["id"].replace("cr-", ""): c["verdict"] for c in claims}
    panels.append(P.method(P.table(
        "Every test on this page, corrected for multiple testing",
        "Eleven tests on one page: by chance alone one could pass at p < 0.05. The Holm correction raises the bar so the page as a whole stays honest. "
        "Luck shares are estimates with intervals, not tests, so they are not in this list.",
        ["Test", "p-value", "Holm-adjusted", "Verdict"],
        [[names[k], P.fmt_p(fam[k]), P.fmt_p(adj[k]).replace("p ", ""), P.vpill(verdict_of.get(k, "descriptive"))] for k in fam]), None))
    hot_rows = [[c, f"{hot[c]['effect']:+.1f}", f"{hot[c]['null_mean']:+.1f}", f"{hot[c]['excess']:+.1f}", P.fmt_p(hot[c]["p"]),
                 P.fmt_p(hot_adj[c]).replace("p ", ""), f"{hot[c]['n_big']:,}"] for c in comps]
    hot_rows.append(["All (career shuffle, first build)", f"{hot_career['effect']:+.1f}", f"{hot_career['null_mean']:+.1f}", f"{hot_career['excess']:+.1f}",
                     P.fmt_p(hot_career["p"]), "–", f"{hot_career['n_big']:,}"])
    hot_rows.append(["All (season shuffle, used)", f"{hot_pool['effect']:+.1f}", f"{hot_pool['null_mean']:+.1f}", f"{hot_pool['excess']:+.1f}",
                     P.fmt_p(hot_pool["p"]), P.fmt_p(adj["hot"]).replace("p ", ""), f"{hot_pool['n_big']:,}"])
    panels.append(P.method(P.table(
        "Hot hand by format",
        "Runs above own average in the innings after a big score: actual, what shuffling gives, and the difference. Innings are shuffled within each batter's calendar year, "
        "so a batter's rise and decline over a career isn't mistaken for a hot hand (the first build shuffled whole careers). Holm-corrected across the four formats.",
        ["Format", "Actual", "Shuffled", "Excess", "p", "Holm-adj.", "Big scores"], hot_rows)))
    cov = []
    for c in comps:
        sub = M[M["comp"] == c]
        cov.append([c, f"{len(sub):,}", f"{sub['date'].min():%b %Y}–{sub['date'].max():%b %Y}", f"{(sub['result'] == 'no result').sum()}",
                    f"{home[c]['neutral']:,}", f"{home[c]['unknown']}"])
    panels.append(P.method(P.table(
        "Data coverage",
        "Men's matches parsed from Cricsheet. Cricsheet withholds all matches involving Afghanistan's men's team, so Afghanistan is missing throughout.",
        ["Format", "Matches", "Span", "No result", "Neutral venue", "Venue not mapped"], cov)))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Toss and home:</b> share of decided matches (ties settled by a super over count for the super-over winner; draws and no-results left out) compared with a 50% base rate by an exact binomial test. Home is mapped from the city (and venue where a city name is shared); IPL home grounds come from each franchise's base city.</li>
<li><b>Luck share:</b> each team-season's win% (draws as half a win). The real fixture list is replayed 2,000 times with every decided match a coin flip; luck share = average simulated spread ÷ real spread. Internationals use only matches between full members so mismatches with associates don't masquerade as skill. Ranges come from resampling whole seasons.</li>
<li><b>Hot hand:</b> innings in date order per batter and format; statistic = mean runs above own average in the innings after a big score. Null = each batter's innings shuffled within each calendar year (1,000 times): this keeps every batter's own scores and slow changes in form across a career.</li>
<li><b>Chasing:</b> decided limited-overs games with no DLS revision. Trend = change in chase win rate per decade, tested by shuffling whole seasons (games within a season share conditions, so they aren't independent).</li>
<li><b>Nervous nineties:</b> dismissals per ball faced in each 10-run band; a smooth curve in log(score) fitted on the 20s–150s with the band left out gives the expected count (one-sided Poisson test). Every other band goes through the same procedure as a check. The per-run version (chance of getting out at each score reached) is shown too.</li>
<li><b>Clutch:</b> favourite = higher Elo before the match (ratings use only earlier matches; K = 20; IPL ratings regress a third to the mean each season). Compare wins with the sum of rating-based probabilities. Conditioning on a close margin by itself pulls results towards 50/50, so 'below predicted' is expected even with no choking; the claim needs favourites to beat the prediction.</li>
<li><b>Wicket clusters:</b> every legal ball with 1–9 wickets down; exposed = within 6 balls of the last wicket. Mantel–Haenszel risk ratio matched on format, over band and wickets down; interval from resampling whole innings.</li>
<li><b>Impact Player:</b> season averages of complete first innings, IPL minus T20Is between full members (same seasons, a control for the general scoring trend), {imp['years'][0]}–{imp['years'][-1]}; p-value from every possible split of the seasons.</li>
<li>All randomness is seeded; Holm correction across the {len(fam)} tests.</li></ul>""", wide=True)))

    # ------------------------------------------------------------ verdict + takeaway (generated from the numbers)
    lshare_i = luck["IPL"]
    vmap0 = {c["id"]: c["verdict"] for c in claims}
    order = sorted(comps, key=lambda c: -luck[c]["share"])
    holds = [c for c in claims if c["verdict"] == "supported"]
    status = "supported" if holds else ("mixed" if any(c["verdict"] == "mixed" for c in claims) else "not supported")
    intl = [luck[c]["share"] for c in ("Tests", "ODIs", "T20Is")]
    SHORT = {"cr-toss": "the toss deciding matches", "cr-nineties": "the nervous nineties", "cr-clutch": "clutch teams",
             "cr-hot": "the hot hand", "cr-chase-t20i": "a chasing edge in T20Is", "cr-chase-trend": "a growing IPL chasing edge",
             "cr-cluster-limited": "collapses in limited-overs cricket", "cr-impact": "the Impact Player effect", "cr-home": "home advantage",
             "cr-chase-ipl": "the IPL chasing edge", "cr-cluster-tests": "collapses in Tests"}
    fails = [SHORT.get(c["id"], c["claim"].lower()) for c in claims if c["verdict"] == "not supported"]
    partly = [SHORT.get(c["id"], c["claim"].lower()) for c in claims if c["verdict"] == "mixed" and not c["id"].startswith("cr-luck")]
    join = lambda xs: ", ".join(xs[:-1]) + " and " + xs[-1] if len(xs) > 1 else (xs[0] if xs else "")
    takeaway = (f"Luck matters more than fans think: chance alone explains about {_pct(lshare_i['share'])} of the spread in IPL tables "
                f"and {_pct(min(intl))}–{_pct(max(intl))} in internationals. "
                + (f"Home advantage is real ({_pct(home_pool['rate'])} home wins). " if vmap0["cr-home"] == "supported" else "")
                + (f"Not supported: {join(fails[:4])}" if fails else "")
                + (f"; only partly: {join(partly)}." if partly else "."))
    evidence = (f"{len(M):,} men's matches ({M['date'].min():%Y}–{M['date'].max():%Y}); "
                f"{len(holds)} of {len([c for c in claims if c['verdict'] != 'descriptive'])} testable claims hold up after correcting for {len(fam)} tests.")
    headline = "<ul>" + "".join(f"<li><b>{c['claim']}</b> — {P.VERDICT_WORD.get(c['verdict'], c['verdict'])}. {c['takeaway']} <span class='sub'>{c['evidence']}</span></li>" for c in claims) + "</ul>"

    trust = lambda v: {"supported": "high", "mixed": "medium"}.get(v, "low")
    vmap = {c["id"]: c["verdict"] for c in claims}
    rr_last = rr_seasons.iloc[-1]
    now = [
        P.now_item(f"Rajasthan Royals, IPL {int(rr_seasons.index[-1])}", f"{int(rr_last['sum'])}–{int(rr_last['size'] - rr_last['sum'])}",
                   f"Finished #{int(rr_last['rank'])} of {int(rr_last['teams'])} by win rate. Remember: the IPL table is about {_pct(lshare_i['share'])} luck.", "medium", "IPL",
                   place="rajasthan"),
        P.now_item(f"IPL {ipl_last}: how much of the table was luck", ("≈ all luck" if ipl_season["p"] > 0.05 else _pct(ipl_season["share"])),
                   f"One season of {ipl_season['teams']} teams; {'indistinguishable from coin flips' if ipl_season['p'] > 0.05 else 'more spread out than coin flips'} "
                   f"({P.fmt_p(ipl_season['p'])}). The long-run IPL figure is {_pct(lshare_i['share'])}.", "medium", "IPL"),
        P.now_item(f"Home win rate, internationals {last_year - 2}–{last_year}", _pct(rk / rn),
                   f"{rk:,} of {rn:,} decided matches with a home side. Long-run: {_pct(home_pool['rate'])}.", trust(vmap["cr-home"])),
        P.now_item(f"Toss winners' win rate, {last_year - 1}–{last_year}", _pct(rt_k / rt_n, 1),
                   f"{rt_k:,} of {rt_n:,} decided matches. The toss is close to a coin flip in every format tested.", trust(vmap["cr-toss"])),
        P.now_item(f"IPL {ci_['last_year']}: chasing sides won", _pct(ci_["last_rate"]),
                   f"{ci_['last_n']} decided games (95% range {_pct(ci_['last_ci'][0])}–{_pct(ci_['last_ci'][1])}). Long-run: {_pct(ci_['rate'], 1)}.",
                   trust(vmap["cr-chase-ipl"]), "IPL"),
        P.now_item(f"IPL {ipl_last}: average first-innings total", f"{imp_last:.0f}",
                   f"Up from {imp['ipl'].loc[[y for y in imp['ipl'].index if y < imp['rule']], 'mean'].mean():.0f} before the Impact Player rule ({imp['rule']}).",
                   trust(vmap["cr-impact"]), "IPL"),
    ]
    now = [dict(n, place=n.get("place") or "india") for n in now]
    ind = team_tables["Tests"][0]
    ind = ind[ind["team"] == "India"].iloc[0] if (ind["team"] == "India").any() else None
    local_html = (f"<p>If you follow the <b>Rajasthan Royals</b>: they won {_pct(rh_k / rh_n)} at home and {_pct(ra_k / ra_n)} away — "
                  f"{('a real home edge' if v_rr == 'supported' else 'a gap that could be luck' if v_rr != 'not supported' or rr_gap > 0 else 'no home edge')}. "
                  f"But the IPL table as a whole is about <b>{_pct(lshare_i['share'])} luck</b>, so a bad RR season is mostly bad luck, not proof the squad is weak.</p><ul>"
                  f"<li><b>At Sawai Mansingh:</b> chasing sides won {_pct(jp_k / jp_n)} in Jaipur vs {_pct(rs_k / rs_n)} elsewhere — "
                  f"{'chase if you win the toss' if v_jp == 'supported' else 'no reliable reason to prefer chasing there'}.</li>"
                  + (f"<li><b>Team India at home:</b> won {_pct(ind['home_rate'])} of decided home Tests vs {_pct(ind['away_rate'])} away — home advantage is real.</li>" if ind is not None else "")
                  + "<li><b>Before you blame the toss:</b> toss winners win about half the time in every format.</li></ul>")
    story = P.story("Udaipur cheers for the Rajasthan Royals and Team India. When they lose, was it skill, the toss, or plain luck?", local_html,
                    f"RR win {_pct(rh_k / rh_n)} at home vs {_pct(ra_k / ra_n)} away; the IPL table is about {_pct(lshare_i['share'])} luck.")
    return {
        "story": story,
        "title": "Luck or Skill?", "question": "Which popular cricket beliefs survive a fair test against chance?",
        "status": status, "headline": headline, "takeaway": takeaway, "evidence": evidence,
        "segments": comps, "segment_label": "Format",
        "sources": "<a href='https://cricsheet.org/downloads/'>Cricsheet</a> ball-by-ball data (Tests, ODIs, T20Is, IPL; men's), licensed ODC-By 1.0.",
        "gaps": "Afghanistan men's matches are withheld by Cricsheet. Women's cricket is a planned extension. No start times, so dew and day/night can't be tested.",
        "panels": panels, "claims": claims, "now": now,
    }
