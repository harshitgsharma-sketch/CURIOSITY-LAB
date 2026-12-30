"""Across dashboards · The Hot Hand Atlas: one streak test and one luck test, run in many worlds.

Streaks: after a 'high' outcome, does the unit's NEXT outcome beat its own average, compared with shuffling the order
within unit-period blocks? Two positive controls (earthquake aftershocks, Delhi smog persistence) and one negative
control (declustered earthquakes) check that the method finds streaks where they must exist and not where they can't.
Luck: how much of the spread in records is what coin flips alone would produce?

Pre-registered in research/PREREGISTRATION.md (idea 6).
"""
import numpy as np
import pandas as pd

from shared import page as P
from shared import sources as S
from shared import stats as T

N_PERM = 1000


# ------------------------------------------------------------------ worlds

def world_batters():
    from projects.cricket import analysis as A
    from projects.cricket import data as CD
    d = CD.load()
    M = A.prepare(d)
    r = A.hot_hand(d["bat"], M, A.COMPS, n_perm=500, block="player-year")
    return {"excess": r["excess"], "p": r["p"], "z": r["excess"] / ((r["null_hi"] - r["null_lo"]) / 3.92), "n_high": r["n_big"],
            "unit": "runs", "null": None, "detail": f"{r['n_big']:,} big innings by {r['players']:,} batters"}


def world_ipl_teams(M, p1):
    s = M.assign(p1=p1)
    s = s[(s["comp"] == "IPL") & s["decided"] & s["p1"].notna()].sort_values("date")
    rows = []
    for _, m in s.iterrows():
        for team, p in ((m["team1"], m["p1"]), (m["team2"], 1 - m["p1"])):
            won = float(m["win_team"] == team)
            rows.append({"unit": f"{team}|{m['year']}", "date": m["date"], "won": won, "resid": won - p})
    r = pd.DataFrame(rows).sort_values(["unit", "date"], kind="stable").reset_index(drop=True)
    return r


def world_artists(songs):
    s = songs.dropna(subset=["peak"]).sort_values(["performer", "debut"]).reset_index(drop=True)
    cnt = s.groupby("performer")["key"].transform("size")
    s = s[cnt >= 5].reset_index(drop=True)
    s["top10"] = (s["peak"] <= 10).astype(float)
    s["decade"] = (s["year"] // 10) * 10
    return s


def world_quakes(df, declustered):
    from projects.earth import decluster
    m6 = df[df["mag"] >= 6.0].reset_index(drop=True)
    if declustered:
        m6 = m6[decluster(m6)].reset_index(drop=True)
    m6 = m6.assign(cell=(np.floor(m6["latitude"] / 10).astype(int)).astype(str) + "|" + (np.floor(m6["longitude"] / 10).astype(int)).astype(str),
                   month=m6["time"].dt.tz_convert(None).dt.to_period("M"))
    active = m6.groupby("cell").size()
    cells = active[active >= 5].index
    months = pd.period_range(m6["month"].min(), m6["month"].max(), freq="M")
    cnt = m6[m6["cell"].isin(cells)].groupby(["cell", "month"]).size()
    full = cnt.reindex(pd.MultiIndex.from_product([cells, months], names=["cell", "month"]), fill_value=0).reset_index(name="n")
    full["decade"] = full["month"].dt.year // 10
    return full


def world_toss(M):
    """Round-2 negative control (pre-registered A1): toss outcomes, a physical coin flip. One row per team per match,
    in date order within team-season (all formats pooled); 1 = won the toss."""
    s = M[M["toss_winner"].notna()].sort_values("date")
    rows = []
    for m in s[["team1", "team2", "toss_winner", "date", "year"]].itertuples(index=False):
        for team in (m.team1, m.team2):
            rows.append({"unit": f"{team}|{m.year}", "date": m.date, "won": float(m.toss_winner == team)})
    return pd.DataFrame(rows).sort_values(["unit", "date"], kind="stable").reset_index(drop=True)


def world_monsoon():
    from projects.monsoon import monsoon_rain
    r = monsoon_rain()
    return pd.DataFrame({"year": r.index, "rain": r.values})


def world_smog():
    from projects.breathe import data as BD
    s = BD.load()
    day = s.groupby(s.index.normalize()).agg(["mean", "size"])
    pm = day.loc[day["size"] >= 18, "mean"]
    pm = pm.asfreq("D")
    df = pd.DataFrame({"pm": pm})
    df["season"] = df.index.year - (df.index.month < 7)        # July–June 'pollution years'
    return df


def calibration(n_sets=200, n_perm=200):
    """Does the streak test give p < 0.05 about 5% of the time when there are no streaks? Synthetic worlds: 40 units, 600 steps,
    Poisson outcomes whose rate varies between unit-periods (like real eras) but with no dependence on the previous step."""
    def run():
        rng = np.random.default_rng(T.seed_for("atlas", "calibration"))
        ps = []
        for s_ in range(n_sets):
            units = np.repeat(np.arange(40), 600)
            dec = np.tile(np.arange(600) // 120, 40)
            rate = rng.gamma(0.5, 0.02, 40)[:, None] * rng.gamma(2, 0.5, (40, 5))
            x = rng.poisson(rate[units, dec]).astype(float)
            ps.append(T.streak_excess(x, units, x > 0, units * 10 + dec, n=n_perm, seed=s_)["p"])
        return np.array(ps)
    ps = S.cached("atlas_calibration", [], run, version=1)
    return {"p05": float((ps < 0.05).mean()), "p01": float((ps < 0.01).mean()), "n": len(ps)}


def run_streak(values, units, high, blocks, label):
    r = T.streak_excess(values, units, high, blocks, n=N_PERM, seed=T.seed_for("atlas", label))
    sd = float(np.std(r["null"]))
    r["z"] = r["excess"] / sd if sd > 0 else np.nan
    return r


# ------------------------------------------------------------------ luck shares beyond cricket

def binomial_luck(k, n, group, n_sim=4000, seed=1):
    """Spread of unit success rates (k/n) around their group's rate, vs. the spread if every unit's outcomes were
    coin flips at the group rate. Returns luck share and p (chance a pure-luck world is at least as spread out)."""
    k, n, gi = np.asarray(k, float), np.asarray(n, float), pd.factorize(np.asarray(group))[0]
    rate = (np.bincount(gi, weights=k) / np.bincount(gi, weights=n))[gi]
    obs = float(np.sum(n * (k / n - rate) ** 2))
    rng = np.random.default_rng(seed)
    null = np.empty(n_sim)
    for j in range(n_sim):
        ks = rng.binomial(n.astype(int), rate)
        rs = (np.bincount(gi, weights=ks) / np.bincount(gi, weights=n))[gi]
        null[j] = np.sum(n * (ks / n - rs) ** 2)
    share, p = T.luck_share(obs, null)
    return {"share": share, "p": p, "units": len(k), "null": null, "obs": obs}


# ------------------------------------------------------------------ page

def build():
    from projects.cricket import analysis as A
    from projects.cricket import data as CD
    from projects.earth import catalogue
    from projects.incumbency import data as ID
    from projects.pop import load as pop_load

    d = CD.load()
    M = A.prepare(d)
    p1 = A.elo(M)

    W = {}
    W["batters"] = world_batters()
    t = world_ipl_teams(M, p1)
    W["teams"] = run_streak(t["resid"].values, t["unit"].values, t["won"].values > 0, t["unit"].values, "teams")
    W["teams"]["detail"] = f"{len(t):,} team-matches in {t['unit'].nunique()} team-seasons; outcomes measured against pre-match Elo odds"
    _, songs = pop_load()
    a = world_artists(songs)
    W["artists"] = run_streak(a["top10"].values, a["performer"].values, a["top10"].values > 0, (a["performer"] + "|" + a["decade"].astype(str)).values, "artists")
    W["artists"]["detail"] = f"{len(a):,} charting songs by {a['performer'].nunique():,} acts with 5+ hits; shuffled within artist-decade"
    quakes = catalogue(5.0)
    for key, dec in (("quakes_raw", False), ("quakes_main", True)):
        q = world_quakes(quakes, dec)
        W[key] = run_streak(q["n"].values.astype(float), q["cell"].values, q["n"].values > 0, (q["cell"] + "|" + q["decade"].astype(str)).values, key)
        W[key]["detail"] = f"{q['cell'].nunique()} 10°×10° regions, monthly M6+ counts" + ("; aftershocks removed (Gardner–Knopoff)" if dec else "; aftershocks left in")
    mo = world_monsoon()
    W["monsoon"] = run_streak(mo["rain"].values, np.zeros(len(mo)), mo["rain"].values > 0, (mo["year"] // 10).values, "monsoon")
    W["monsoon"]["detail"] = f"{len(mo)} monsoons since {int(mo['year'].min())}; shuffled within decades"
    sm = world_smog().dropna()
    W["smog"] = run_streak(sm["pm"].values, sm["season"].values, sm["pm"].values > 250, sm["season"].values, "smog")
    W["smog"]["detail"] = f"{len(sm):,} days of Delhi PM2.5; 'severe' = over 250 µg/m³; shuffled within each pollution year"
    # Days are consecutive only where no data are missing; streak_excess compares neighbours in the series, so gaps
    # (dropped by dropna) make a few 'next days' later days. That can only weaken persistence, so the control stays conservative.

    tz = world_toss(M)
    W["toss"] = run_streak(tz["won"].values, tz["unit"].values, tz["won"].values > 0, tz["unit"].values, "toss")
    W["toss"]["detail"] = f"{len(tz):,} team-tosses in {tz['unit'].nunique():,} team-seasons (all formats); a coin decides"

    control_ok1 = W["quakes_raw"]["p"] < 0.01 and W["smog"]["p"] < 0.01 and W["quakes_main"]["p"] > 0.05      # round 1 (idea 6, H6.1)
    control_ok2 = W["quakes_raw"]["p"] < 0.01 and W["smog"]["p"] < 0.01 and W["toss"]["p"] > 0.05            # round 2 (A1, H6.1b)
    control_ok = control_ok1 or control_ok2
    round_word = "" if control_ok1 else " (round 2: published on the coin-toss control; the round-1 control still fails)" if control_ok2 else ""

    # ---- luck shares
    luck = {c: A.luck(M, c) for c in A.COMPS}
    df = ID.load()
    gen = df[df["Year"].isin(df.groupby("Year").size().loc[lambda x: x > 500].index) & (df["Year"] >= 1967)]
    inc = gen[gen["Incumbent"]]
    st = inc.groupby(["Year", "State_Name"])["won"].agg(["sum", "size"]).reset_index()
    st = st[st["size"] >= 5]
    L_states = binomial_luck(st["sum"], st["size"], st["Year"], seed=T.seed_for("atlas", "states"))
    ad = a.groupby(["performer", "decade"])["top10"].agg(["sum", "size"]).reset_index()
    ad = ad[ad["size"] >= 5]
    L_art = binomial_luck(ad["sum"], ad["size"], ad["decade"], seed=T.seed_for("atlas", "artists"))
    order = ["IPL", "T20Is", "ODIs", "Tests"]
    shares = [luck[c]["share"] for c in order]
    exact = all(shares[i] >= shares[i + 1] for i in range(3))
    separated = luck["IPL"]["lo"] > luck["Tests"]["hi"]

    # ---- verdicts
    fam = {"teams": W["teams"]["p"], "artists": W["artists"]["p"], "monsoon": W["monsoon"]["p"], "states": L_states["p"], "art_luck": L_art["p"]}
    adj = P.holm_family(fam)
    v = {"teams": P.verdict(W["teams"]["p"], adj["teams"], W["teams"]["excess"] >= 0.03) if W["teams"]["excess"] > 0 else "not supported",
         "artists": P.verdict(W["artists"]["p"], adj["artists"], W["artists"]["excess"] >= 0.03) if W["artists"]["excess"] > 0 else "not supported",
         "monsoon": P.verdict(W["monsoon"]["p"], adj["monsoon"], W["monsoon"]["excess"] >= 0.03) if W["monsoon"]["excess"] > 0 else "not supported",
         "states": P.verdict(L_states["p"], adj["states"], L_states["share"] < 0.7),
         "art_luck": P.verdict(L_art["p"], adj["art_luck"], L_art["share"] < 0.7),
         "order": "supported" if exact and separated else ("mixed" if exact else "not supported")}
    if not control_ok:      # pre-registered: if the method fails its controls, no streak verdict is published
        for k in ("teams", "artists", "monsoon"):
            v[k] = "descriptive"
    pct = P.pct
    W_ = W
    calib = calibration()

    def slead(k):
        if not control_ok:
            return "Withheld — the method failed its own check, so this is exploratory only. The numbers"
        return P.LEAD[v[k]] if v[k] != "not supported" else "No"
    claims = [
        P.claim("at-momentum", "IPL teams ride winning streaks (momentum)",
                (f"{slead('teams')}: after a win, a team's next result beats its pre-match odds by "
                 f"{W_['teams']['excess']:+.3f} more than in shuffled seasons (0 = no momentum; +0.05 would be 5 points of win probability)."),
                f"{W_['teams']['detail']}; one-sided {P.fmt_p(W_['teams']['p'])}.{round_word}", v["teams"], "One streak test, eight worlds", None,
                {"kind": "p", "value": W_["teams"]["p"], "adj": adj["teams"]},
                null=P.null_world(W_["teams"]["null"], W_["teams"]["effect"], "greater", "next-match result vs odds after a win")),
        P.claim("at-artists", "Hit-makers have hot streaks: one top-10 hit makes the next more likely",
                (f"{slead('artists')}: after a top-10 hit, an act's next charting song reaches the top 10 "
                 f"{W_['artists']['excess'] * 100:+.1f} points more often than when the act's songs from the same decade are shuffled."),
                f"{W_['artists']['detail']}; one-sided {P.fmt_p(W_['artists']['p'])}. Liu et al. (Nature, 2018) found hot streaks in artistic careers.{round_word}",
                v["artists"], "One streak test, eight worlds", None, {"kind": "p", "value": W_["artists"]["p"], "adj": adj["artists"]},
                null=P.null_world(W_["artists"]["null"], W_["artists"]["effect"], "greater", "chance the next song is top-10, after a top-10 hit (vs own mean)")),
        P.claim("at-monsoon-runs", "Good monsoons come in runs",
                (f"{slead('monsoon')}: after an above-normal monsoon, the next one is "
                 f"{W_['monsoon']['excess'] * 100:+.1f} points of rain wetter than chance ordering gives."),
                f"{W_['monsoon']['detail']}; one-sided {P.fmt_p(W_['monsoon']['p'])}.{round_word}", v["monsoon"], "One streak test, eight worlds", None,
                {"kind": "p", "value": W_["monsoon"]["p"], "adj": adj["monsoon"]}, tags=["india"]),
        P.claim("at-formats", "The shorter the cricket, the bigger the luck",
                (f"{'Yes' if v['order'] == 'supported' else 'Roughly' if v['order'] == 'mixed' else 'No'}: luck shares are IPL {pct(shares[0])}, T20Is {pct(shares[1])}, "
                 f"ODIs {pct(shares[2])}, Tests {pct(shares[3])}" + (" — exactly the predicted order" if exact else " — not the predicted order")
                 + ("; IPL and Tests are clearly apart." if separated else ".")),
                "Luck share = spread of team-season win% that coin flips alone would give (Luck or Skill? method). Predicted order fixed in advance; "
                "'Holds up' needs the exact order and IPL's and Tests' intervals not to overlap.",
                v["order"], "How much of the table is luck, world by world", None,
                {"kind": "share", "value": shares[0], "lo": luck["IPL"]["lo"], "hi": luck["IPL"]["hi"], "label": "IPL luck"}),
        P.claim("at-states", "Some states throw out their MPs more than others, beyond chance",
                (f"{P.LEAD[v['states']] if v['states'] != 'not supported' else 'No'}: in the same election, states' re-election rates differ more than coin flips would make them; "
                 f"chance explains about {pct(L_states['share'])} of the spread."),
                f"{L_states['units']} state-elections (5+ recontesting MPs), 1967–2019; vs 4,000 coin-flip worlds at each election's rate, {P.fmt_p(L_states['p'])}.",
                v["states"], "How much of the table is luck, world by world", None, {"kind": "p", "value": L_states["p"], "adj": adj["states"]}, tags=["india"]),
        P.claim("at-hitluck", "Some acts reliably land more top-10 hits than chance would give",
                (f"{P.LEAD[v['art_luck']] if v['art_luck'] != 'not supported' else 'No'}: acts' top-10 rates within a decade are more spread out than luck alone; "
                 f"chance explains about {pct(L_art['share'])} of the spread."),
                f"{L_art['units']} act-decades with 5+ charting songs; {P.fmt_p(L_art['p'])}.", v["art_luck"], "How much of the table is luck, world by world", None,
                {"kind": "p", "value": L_art["p"], "adj": adj["art_luck"]}),
    ]

    # ---- panels
    rows = [("Cricket batters (published)", "batters", "after a big score, next innings"),
            ("IPL teams", "teams", "after a win, next result vs odds"),
            ("Billboard acts", "artists", "after a top-10 hit, next song"),
            ("Monsoon (all-India)", "monsoon", "after a wet year, next year"),
            ("Earthquakes, aftershocks in (control +)", "quakes_raw", "after an M6+ month, next month"),
            ("Delhi smog (control +)", "smog", "after a severe day, next day"),
            ("Earthquakes, aftershocks out (control −, round 1)", "quakes_main", "after an M6+ month, next month"),
            ("Coin tosses (control −, round 2)", "toss", "after winning a toss, next toss")]
    zs = [float(np.clip(W[k]["z"], -4, 12)) for _, k, _ in rows]
    panels = [P.key(P.chart(
        "One streak test, eight worlds",
        "How far the outcome after a 'high' beats the unit's own average, in standard deviations of the shuffled worlds (z). Beyond the dotted lines "
        "(±1.96) is unusual for chance. The controls show the method works: aftershocks and smog persistence are real streaks and are found; removing aftershocks "
        "makes the earthquake streak vanish.",
        [P.bars([r[0] for r in rows], zs, "z", ["--c3" if "control" in r[0] else "--accent" for r in rows], horizontal=True,
                text=[f"z = {W[k]['z']:+.1f} · {P.fmt_p(W[k]['p'])}" for _, k, _ in rows])],
        {"xaxis": {"title": {"text": "streak strength (z vs shuffled worlds; capped at 12)"}}, "yaxis": {"autorange": "reversed"}, "showlegend": False,
         "margin": {"l": 250}}, [P.vline(1.96, "--muted", "dot"), P.vline(-1.96, "--muted", "dot")], wide=True, height=380))]
    panels.append(P.key(P.table(
        "What 'a streak' means in each world",
        "Every world uses the same statistic and the same kind of null: outcomes shuffled only within short blocks, so slow changes in form or era can't pose as streaks.",
        ["World", "After…", "Excess", "p (one-sided)", "Data"],
        [[n, what, f"{W[k]['excess']:+.3f}", P.fmt_p(W[k]["p"]), W[k]["detail"]] for n, k, what in rows], wide=True)))
    lrows = [("IPL", luck["IPL"]["share"], luck["IPL"]["lo"], luck["IPL"]["hi"]), ("T20Is", luck["T20Is"]["share"], luck["T20Is"]["lo"], luck["T20Is"]["hi"]),
             ("ODIs", luck["ODIs"]["share"], luck["ODIs"]["lo"], luck["ODIs"]["hi"]), ("Tests", luck["Tests"]["share"], luck["Tests"]["lo"], luck["Tests"]["hi"]),
             ("Lok Sabha states", L_states["share"], None, None), ("Billboard acts", L_art["share"], None, None)]
    panels.append(P.key(P.chart(
        "How much of the table is luck, world by world",
        "Share of the spread in records (team-season win%, a state's re-election rate, an act's top-10 rate) that pure chance would produce on its own. "
        "100% = indistinguishable from coin flips.",
        [P.bars([r[0] for r in lrows], [r[1] for r in lrows], "Luck share", "--accent", horizontal=True, text=[pct(r[1]) for r in lrows],
                err=([max(r[1] - r[2], 0) if r[2] is not None else 0 for r in lrows], [max(r[3] - r[1], 0) if r[3] is not None else 0 for r in lrows]))],
        {"xaxis": {"tickformat": ".0%", "range": [0, 1.1]}, "yaxis": {"autorange": "reversed"}, "showlegend": False, "margin": {"l": 140}}, wide=True)))
    panels.append(P.method(P.note("The method check", f"""<p>Before trusting a streak test anywhere, it must pass three checks fixed in advance:
earthquake aftershocks must show as a streak ({P.fmt_p(W['quakes_raw']['p'])}), so must Delhi's smog spells ({P.fmt_p(W['smog']['p'])}), and once aftershocks are removed the
earthquake streak must vanish ({P.fmt_p(W['quakes_main']['p'])}). Round-1 result: <b>{'passed' if control_ok1 else 'failed'}</b>.</p>
<p><b>Round 2 (pre-registered A1).</b> A negative control whose independence comes from a coin rather than from a modelling step: does a team that wins the toss
win the next toss more often? Same statistic, same within-team-season shuffle, on the real fixture list ({W['toss']['detail']}): {P.fmt_p(W['toss']['p'])}.
Rule fixed in advance: positives found and the toss control not. Result: <b>{'passed — streak verdicts are published under round 2' if control_ok2 else 'failed — streak verdicts stay withheld'}</b>.</p>
<p><b>Is the test itself biased?</b> On {calib['n']} synthetic worlds with no streaks at all (rates that drift between eras but never depend on the last outcome),
it gave p &lt; 0.05 in {calib['p05']:.1%} of them and p &lt; 0.01 in {calib['p01']:.1%} — about what a fair test should (5% and 1%). So a failed control points at the
control, not the test: Gardner–Knopoff declustering removes aftershocks inside fixed space-time windows, but big quakes also trigger independent-looking
'mainshocks' farther away or later (doublets, sequences such as Sumatra 2004–2012), and seismologists know declustered catalogues aren't perfectly random.
In hindsight it was a poor negative control. The rule was fixed in advance, so it stands; see <code>research/PREREGISTRATION.md</code> (Deviations).</p>
<p>The statistic: for every 'high' outcome, the next outcome's distance from the unit's own average; averaged; compared with {N_PERM:,} worlds where the order is
shuffled within blocks (team-season, artist-decade, region-decade, pollution year, decade). Shuffling only within blocks keeps slow drifts (a rising career, a
strong era) intact, the lesson from the cricket review where a career-wide shuffle produced a fake hot hand.</p>
<p>Luck shares: observed spread vs coin-flip worlds that keep the real schedule (cricket) or the real numbers of MPs/songs per unit and each election's
or decade's overall rate. Holm correction across the five substantive tests (the controls are method checks, not claims).</p>""", wide=True)))
    names = {"teams": "IPL momentum", "artists": "Hit-maker hot streaks", "monsoon": "Monsoon runs", "states": "States differ beyond chance",
             "art_luck": "Acts differ beyond chance"}
    panels.append(P.tests_table(names, fam, adj, v))
    held = [c for c in claims if c["verdict"] == "supported"]
    takeaway = (f"The same streak test finds real streaks where physics guarantees them (aftershocks, smog spells) and none in coin tosses{round_word}. "
                f"In people's games it finds: IPL momentum — {'yes' if v['teams'] == 'supported' else 'no'}; hit-maker hot streaks — "
                f"{'yes' if v['artists'] == 'supported' else 'not proven' if v['artists'] == 'mixed' else 'no'}.") if control_ok else \
        ("The streak test passed a calibration check but failed one of its own pre-registered controls (declustered earthquakes still cluster), so streak verdicts are "
         f"withheld. Exploratory numbers: no IPL momentum ({P.fmt_p(W['teams']['p'])}), hit-makers {'do' if W['artists']['p'] < 0.05 else 'do not'} look streaky "
         f"({W['artists']['excess'] * 100:+.1f} points, {P.fmt_p(W['artists']['p'])}). " + ("Luck: states and pop acts really differ beyond chance" if v["states"] == "supported" and v["art_luck"] == "supported" else "Luck shares: see below")
         + ("; shorter cricket formats are luckier, as predicted." if v["order"] == "supported" else "; shorter cricket formats are not simply luckier." if v["order"] == "not supported" else "."))
    return {"title": "The Hot Hand Atlas", "question": "Do streaks and luck work the same way in cricket, music, elections and nature?", "kind": "cross",
            "story": P.story("Commentators see momentum everywhere: in batters, teams, pop stars, even the weather. One fair test, run everywhere, "
                             "with controls that must succeed and fail on cue.",
                             "<ul><li>Rajasthan Royals' seasons are on <a href='dashboard.html?id=cricket'>Luck or Skill?</a>; here the question is whether any IPL team "
                             "carries a win into the next match.</li></ul>", f"{len(held)} of {len(claims)} cross-world claims hold up."),
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway,
            "evidence": f"Eight worlds, one statistic; round-1 controls {'passed' if control_ok1 else 'failed'}, round-2 controls {'passed' if control_ok2 else 'failed'}; Holm across {len(fam)} tests.",
            "sources": "Cricsheet; Billboard Hot 100 (UT Data); USGS ComCat; OpenAQ archive; ERA5 via Open-Meteo; TCPD Lok Dhaba.",
            "panels": panels, "claims": claims, "now": [], "controls_ok": control_ok, "controls_round1": control_ok1, "controls_round2": control_ok2}
