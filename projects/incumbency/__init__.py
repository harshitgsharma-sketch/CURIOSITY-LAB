"""Dashboard · Anti-Incumbency Index: do Indian voters really throw out sitting MPs?
Lok Sabha candidates 1962–2019 from TCPD's Lok Dhaba (Ashoka University)."""
import numpy as np
import pandas as pd

from shared import page as P
from shared import stats as T

from . import data as D


def stratified_gap(y, group, strata, n=5000, seed=1):
    """Win-rate gap between `group` and the rest *within* strata (e.g. same party, state and election), so a
    national or party wave can't masquerade as a group effect. Null: shuffle the group label within each stratum."""
    y, g = np.asarray(y, float), np.asarray(group, bool)
    s = pd.factorize(np.asarray(strata))[0]
    ok = pd.Series(g).groupby(s).transform(lambda x: 0 < x.sum() < len(x)).values   # strata with both kinds
    y, g, s = y[ok], g[ok], s[ok]

    def stat(gg):
        return y[gg].mean() - y[~gg].mean()

    obs = stat(g)
    rng = np.random.default_rng(seed)
    null = np.array([stat(g[T.shuffle_within(s, rng)]) for _ in range(n)])
    return {"gap": float(obs), "p": T.emp_p(null, obs, "two"), "n_group": int(g.sum()), "n": int(len(g)),
            "rate_group": float(y[g].mean()), "rate_other": float(y[~g].mean()), "null_mean": float(null.mean())}


def build():
    df = D.load()
    gen = df[df["Year"].isin(df.groupby("Year").size().loc[lambda x: x > 500].index)]   # skip the small 1985/1992 polls (Assam, Punjab)
    inc = gen[gen["Incumbent"]].copy()

    k_inc, n_inc = int(inc["won"].sum()), len(inc)
    p_lose = T.binom_p(k_inc, n_inc, 0.5, "less")
    # Incumbents vs same-party candidates in the same state and election
    gen = gen.assign(stratum=gen["Party"].astype(str) + "|" + gen["State_Name"].astype(str) + "|" + gen["Year"].astype(str))
    adv_naive = stratified_gap(gen["won"], gen["Incumbent"], gen["stratum"], seed=T.seed_for("inc", "adv"))
    # Fairer: seats the party already holds. Does it keep the seat more often with the sitting MP or with a new face?
    gen2 = gen.assign(seat=gen["State_Name"].astype(str) + "|" + gen["Constituency_Name"].astype(str).str.upper().str.strip(),
                      party=gen["Party"].astype(str))
    held = gen2[gen2["won"]][["seat", "Assembly_No", "party", "pid"]].rename(columns={"pid": "mp"})
    held["Assembly_No"] = held["Assembly_No"] + 1
    nxt = gen2.merge(held, on=["seat", "Assembly_No", "party"], how="inner")          # the holding party's candidate next time
    nxt = nxt.drop_duplicates(["seat", "Assembly_No", "party"])
    nxt["same_mp"] = nxt["pid"] == nxt["mp"]
    adv = stratified_gap(nxt["won"], nxt["same_mp"], nxt["party"] + "|" + nxt["State_Name"].astype(str) + "|" + nxt["Year"].astype(str),
                         seed=T.seed_for("inc", "held"))
    by_year = inc.groupby("Year")["won"].agg(["mean", "size"])
    early, late = by_year.loc[:1989], by_year.loc[1991:]
    obs_era = late["mean"].mean() - early["mean"].mean()
    rng = np.random.default_rng(T.seed_for("inc", "era"))
    vals, is_late = by_year["mean"].values, by_year.index.values >= 1991
    null = [vals[m].mean() - vals[~m].mean() for m in (rng.permutation(is_late) for _ in range(10000))]
    p_era = T.emp_p(null, obs_era, "two")
    inc_strata = inc["State_Name"].astype(str) + "|" + inc["Year"].astype(str)
    turn = stratified_gap(inc["won"], inc["Turncoat"], inc_strata, seed=T.seed_for("inc", "turn"))
    women = stratified_gap(inc["won"], inc["Sex"].str.upper().eq("F"), inc_strata, seed=T.seed_for("inc", "women"))
    # Previous margin: the same person's margin when they won the previous election
    prev = df[df["won"]][["pid", "Assembly_No", "Margin_Percentage"]].rename(columns={"Margin_Percentage": "prev_margin"})
    prev["Assembly_No"] = prev["Assembly_No"] + 1
    im = inc.merge(prev.drop_duplicates(["pid", "Assembly_No"]), on=["pid", "Assembly_No"], how="left").dropna(subset=["prev_margin"])
    au = T.auroc(im["prev_margin"], im["won"])
    rng2 = np.random.default_rng(T.seed_for("inc", "margin"))
    strata_m = pd.factorize(im["Year"])[0]
    null_au = [T.auroc(im["prev_margin"].values[T.shuffle_within(strata_m, rng2)], im["won"].values) for _ in range(3000)]
    p_margin = T.emp_p(null_au, au, "greater")
    close = im[im["prev_margin"] < 5]["won"].mean()
    safe = im[im["prev_margin"] >= 15]["won"].mean()

    fam = {"lose": p_lose, "disadvantage": adv["p"], "era": p_era, "turncoat": turn["p"], "women": women["p"], "margin": p_margin}
    adj = P.holm_family(fam)
    v = {"lose": P.verdict(p_lose, adj["lose"], k_inc / n_inc < 0.45),
         "disadvantage": P.verdict(adv["p"], adj["disadvantage"], adv["gap"] <= -0.05) if adv["gap"] < 0 else "not supported",
         "era": P.verdict(p_era, adj["era"], obs_era <= -0.05) if obs_era < 0 else "not supported",
         "turncoat": P.verdict(turn["p"], adj["turncoat"], turn["gap"] <= -0.05) if turn["gap"] < 0 else "not supported",
         "women": P.verdict(women["p"], adj["women"], women["gap"] <= -0.05) if women["gap"] < 0 else "not supported",
         "margin": P.verdict(p_margin, adj["margin"], au >= 0.6)}
    pts = lambda x: f"{100 * x:+.0f} points"
    claims = [
        P.claim("in-lose", "Most sitting MPs who stand again lose",
                f"{P.LEAD[v['lose']] if k_inc / n_inc < 0.5 else 'No'}: sitting MPs who recontested won {P.pct(k_inc / n_inc)} of the time across {len(by_year)} elections.",
                f"{k_inc:,} wins in {n_inc:,} re-contests, 1967–2019; one-sided {P.fmt_p(p_lose)} against a coin flip.",
                v["lose"], "Re-election rate by election", None, {"kind": "p", "value": p_lose, "adj": adj["lose"]}),
        P.claim("in-disadvantage", "Being the sitting MP is a disadvantage in India",
                (f"{P.LEAD[v['disadvantage']]}: in seats a party already holds, it keeps the seat {P.pct(adv['rate_group'])} of the time with the sitting MP "
                 f"vs {P.pct(adv['rate_other'])} with a new face ({pts(adv['gap'])})." if adv["gap"] < 0 else
                 f"No — the reverse: in seats a party already holds, it keeps the seat {P.pct(adv['rate_group'])} of the time with the sitting MP "
                 f"vs {P.pct(adv['rate_other'])} with a new face ({pts(adv['gap'])}). Parties may drop MPs they expect to lose, which flatters incumbents."),
                f"{adv['n']:,} held seats ({adv['n_group']:,} with the sitting MP); shuffled within party-state-election, {P.fmt_p(adv['p'])}. "
                f"Comparing all same-party candidates instead gives {pts(adv_naive['gap'])}, but that mixes in seat strength.",
                v["disadvantage"], "Sitting MP vs same-party newcomer", None, {"kind": "p", "value": adv["p"], "adj": adj["disadvantage"]}),
        P.claim("in-era", "Anti-incumbency has grown since the coalition era",
                f"{P.LEAD[v['era']] if obs_era < 0 else 'No'}: re-election averaged {P.pct(late['mean'].mean())} per election in 1991–2019 vs {P.pct(early['mean'].mean())} in 1967–89.",
                f"Elections shuffled between eras, {P.fmt_p(p_era)}.", v["era"], "Re-election rate by election", None, {"kind": "p", "value": p_era, "adj": adj["era"]}),
        P.claim("in-turncoat", "MPs who switch parties are punished",
                f"{P.LEAD[v['turncoat']] if turn['gap'] < 0 else 'No'}: sitting MPs standing for a new party won {P.pct(turn['rate_group'])} vs {P.pct(turn['rate_other'])} for loyal MPs "
                f"in the same state and election ({pts(turn['gap'])}).",
                f"{turn['n_group']} party-switching incumbents; shuffled within state-election, {P.fmt_p(turn['p'])}.",
                v["turncoat"], "Who keeps the seat?", None, {"kind": "p", "value": turn["p"], "adj": adj["turncoat"]}),
        P.claim("in-women", "Women MPs are re-elected less often",
                f"{P.LEAD[v['women']] if women['gap'] < 0 else 'No'}: sitting women MPs won {P.pct(women['rate_group'])} of re-contests vs {P.pct(women['rate_other'])} for men "
                f"in the same state and election ({pts(women['gap'])}).",
                f"{women['n_group']} women incumbents; shuffled within state-election, {P.fmt_p(women['p'])}.",
                v["women"], "Who keeps the seat?", None, {"kind": "p", "value": women["p"], "adj": adj["women"]}),
        P.claim("in-margin", "MPs who scraped in last time are the likeliest to lose",
                f"{P.LEAD[v['margin']]}: MPs who won by under 5 points were re-elected {P.pct(close)} of the time vs {P.pct(safe)} for those who won by 15+; "
                f"previous margin separates winners from losers with AUROC {au:.2f}.",
                f"{len(im):,} re-contests with a known previous margin; shuffled within election, {P.fmt_p(p_margin)}.",
                v["margin"], "Previous margin and re-election", None, {"kind": "auroc", "value": au}),
    ]

    panels = []
    last = by_year.index.max()
    tiles = [{"value": P.pct(by_year.loc[last, "mean"]), "label": f"Sitting MPs re-elected in {last} ({int(by_year.loc[last, 'size'])} stood again)"},
             {"value": P.pct(k_inc / n_inc), "label": "Long-run re-election rate, 1967–2019"},
             {"value": pts(adv["gap"]), "label": "Sitting MP vs same-party candidate, same state and election"}]
    panels.append(P.current(P.tiles("Latest readings", "TCPD's published Lok Sabha files end with 2019; 2024 results aren't in this release.", tiles, wide=True)))
    panels.append(P.key(P.chart(
        "Re-election rate by election",
        "Share of sitting MPs who stood again and won, each Lok Sabha election (bar labels: how many stood again). Dashed line: a coin flip.",
        [P.bars([str(y) for y in by_year.index], P.ys(by_year["mean"].values), "Re-elected", ["--accent" if y < 1991 else "--accent-2" for y in by_year.index],
                text=[f"{int(n_)}" for n_ in by_year["size"]], hover="%{x}: %{y:.0%}<extra></extra>")],
        {"yaxis": {"tickformat": ".0%", "range": [0, 1]}, "showlegend": False}, [P.hline(0.5, "--muted", "dash")], wide=True)))
    panels.append(P.key(P.chart(
        "Sitting MP vs same-party newcomer",
        "In seats a party won last time: how often it held the seat when it re-nominated the sitting MP vs when it fielded someone new (same party, state and election).",
        [P.bars(["Sitting MP re-nominated", "New face fielded"], P.ys([adv["rate_group"], adv["rate_other"]]), "Seat kept", ["--accent", "--muted"],
                text=[P.pct(adv["rate_group"]), P.pct(adv["rate_other"])])],
        {"yaxis": {"tickformat": ".0%", "range": [0, 1]}, "showlegend": False})))
    panels.append(P.key(P.chart(
        "Who keeps the seat?",
        "Re-election rates for sitting MPs by group (raw rates; the tests compare within the same state and election).",
        [P.bars(["Loyal", "Switched party", "Men", "Women"], P.ys([turn["rate_other"], turn["rate_group"], women["rate_other"], women["rate_group"]]), "Re-elected",
                ["--accent", "--accent-2", "--accent", "--c3"], text=[P.pct(x) for x in (turn["rate_other"], turn["rate_group"], women["rate_other"], women["rate_group"])])],
        {"yaxis": {"tickformat": ".0%", "range": [0, 1]}, "showlegend": False})))
    bins = pd.cut(im["prev_margin"], [0, 2.5, 5, 10, 15, 20, 30, 100], right=False)
    bm = im.groupby(bins, observed=True)["won"].agg(["mean", "size"])
    panels.append(P.key(P.chart(
        "Previous margin and re-election",
        "Re-election rate by how big the MP's winning margin was last time (percentage points of the vote).",
        [P.bars([str(i).replace("[", "").replace(")", "").replace(", ", "–") for i in bm.index], P.ys(bm["mean"].values), "Re-elected", "--accent",
                text=[f"n={int(n_)}" for n_ in bm["size"]], hover="margin %{x}: %{y:.0%}<extra></extra>")],
        {"xaxis": {"title": {"text": "previous winning margin (points)"}}, "yaxis": {"tickformat": ".0%", "range": [0, 1]}, "showlegend": False},
        [P.hline(0.5, "--muted", "dash")])))
    st = inc.groupby("State_Name")["won"].agg(["mean", "size"])
    st = st[st["size"] >= 40].sort_values("mean")
    panels.append(P.support(P.chart(
        "Re-election rate by state",
        "States with 40+ re-contests, 1967–2019. Shown for context; differences between states mix party systems and wave elections.",
        [P.bars([s_.replace("_", " ") for s_ in st.index], P.ys(st["mean"].values), "Re-elected", "--c4", horizontal=True, hover="%{y}: %{x:.0%}<extra></extra>")],
        {"xaxis": {"tickformat": ".0%"}, "showlegend": False, "margin": {"l": 140}}, [P.vline(0.5, "--muted", "dash")], height=520)))
    names_t = {"lose": "Most incumbents lose", "disadvantage": "Incumbency penalty vs same party", "era": "Lower re-election since 1991",
               "turncoat": "Turncoats punished", "women": "Women re-elected less", "margin": "Narrow winners lose"}
    panels.append(P.tests_table(names_t, fam, adj, v))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Data:</b> TCPD's Lok Dhaba candidate histories for Lok Sabha general elections 1962–2019 (by-polls and the small 1985/1992 state polls left out). 'Incumbent' = the sitting MP for that seat standing again.</li>
<li><b>Fair comparisons:</b> waves lift or sink a whole party, so group comparisons are made within the same party, state and election (or state and election for comparisons among MPs); p-values come from shuffling the group label within those groups 5,000 times.</li>
<li><b>Eras:</b> each election's re-election rate is one data point; elections are shuffled between 1967–89 and 1991–2019.</li>
<li><b>Margins:</b> the same person's winning margin in the previous Lok Sabha election; AUROC of margin for predicting re-election, shuffled within election.</li>
<li>The TCPD files list mainly the leading candidates in each seat, so 'other candidates' means mostly major-party candidates.</li>
<li>Holm correction across {len(fam)} tests.</li></ul>""", wide=True)))

    holds = [c for c in claims if c["verdict"] == "supported"]
    takeaway = (f"India's famous anti-incumbency is weaker than its reputation in the Lok Sabha: sitting MPs who stand again win {P.pct(k_inc / n_inc)} of the time, "
                + (f"and parties holding a seat do {pts(adv['gap'])} worse with them than with new faces. " if v["disadvantage"] in ("supported", "mixed") else
                   f"and in seats a party holds, re-nominating the MP goes {'better' if adv['gap'] > 0 else 'no worse'} than fielding a new face ({pts(adv['gap'])}). ")
                + (f"Party-switchers are the ones voters punish ({pts(turn['gap'])}). " if v["turncoat"] == "supported" else "")
                + (f"A narrow win last time is the clearest warning sign ({P.pct(close)} re-elected vs {P.pct(safe)} for safe seats)." if v["margin"] == "supported" else ""))
    evidence = f"{len(gen):,} candidacies across {gen['Year'].nunique()} elections; {len(holds)} of {len(claims)} claims hold up after correcting for {len(fam)} tests."
    now = [P.now_item(f"Sitting MPs re-elected in {last}", P.pct(by_year.loc[last, "mean"]), f"{int(by_year.loc[last, 'size'])} stood again; long-run {P.pct(k_inc / n_inc)}.", "medium", "India")]
    return {"title": "Anti-Incumbency Index", "question": "Do Indian voters really throw out sitting MPs?",
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://lokdhaba.ashoka.edu.in/'>TCPD Lok Dhaba</a> (Trivedi Centre for Political Data, Ashoka University), via "
                       "<a href='https://github.com/tcpd/lokdhaba'>TCPD's GitHub</a>.",
            "gaps": "Covers Lok Sabha (MPs) 1962–2019. State assembly (MLA) data and the 2024 election need Lok Dhaba's download service, which didn't respond to scripted requests.",
            "panels": panels, "claims": claims, "now": now}
