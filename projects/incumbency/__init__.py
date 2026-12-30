"""Dashboard · Anti-Incumbency Index: do Indian voters really throw out sitting MPs?
Lok Sabha candidates 1962–2019 from TCPD's Lok Dhaba (Ashoka University)."""
import numpy as np
import pandas as pd

from shared import page as P
from shared import stats as T

from . import data as D
from . import rd as RD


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

    # ---- Rajasthan and Udaipur
    is_rj = inc["State_Name"].astype(str).eq("Rajasthan")
    rj = stratified_gap(inc["won"], is_rj, inc["Year"].astype(str), seed=T.seed_for("inc", "rajasthan"))   # same election, rest of India
    rj_year = inc[is_rj].groupby("Year")["won"].agg(["mean", "size"])
    seat = df[(df["State_Name"].astype(str) == "Rajasthan") & (df["Constituency_Name"].astype(str).str.upper().str.strip() == "UDAIPUR") & df["won"]]
    seat = seat.drop_duplicates("Year").sort_values("Year")
    flips = int((seat["Party"].astype(str).str.replace(r"\(.*\)", "", regex=True).str.strip().ne(
        seat["Party"].astype(str).str.replace(r"\(.*\)", "", regex=True).str.strip().shift())).iloc[1:].sum())
    ud_inc = df[(df["State_Name"].astype(str) == "Rajasthan") & (df["Constituency_Name"].astype(str).str.upper().str.strip() == "UDAIPUR") & df["Incumbent"]]
    # Close-election regression discontinuity (pre-registered R1): narrow winners vs narrow losers of the same seat.
    tt = RD.top_two(gen)
    rdp = RD.rd(tt, "party_next", 5.0, seed_label="rd-party")
    rd_sens = {h: RD.jump(tt.loc[tt["margin"].abs() <= h, "margin"].values, tt.loc[tt["margin"].abs() <= h, "party_next"].values, h) for h in (2.5, 10.0)}
    rdc = RD.rd(tt, "cand_next", 5.0, n_boot=500, seed_label="rd-cand")
    fam = {"lose": p_lose, "disadvantage": adv["p"], "era": p_era, "turncoat": turn["p"], "women": women["p"], "margin": p_margin, "rajasthan": rj["p"],
           "rd": rdp["p"]}
    adj = P.holm_family(fam)
    v = {"lose": P.verdict(p_lose, adj["lose"], k_inc / n_inc < 0.45),
         "disadvantage": P.verdict(adv["p"], adj["disadvantage"], adv["gap"] <= -0.05) if adv["gap"] < 0 else "not supported",
         "era": P.verdict(p_era, adj["era"], obs_era <= -0.05) if obs_era < 0 else "not supported",
         "turncoat": P.verdict(turn["p"], adj["turncoat"], turn["gap"] <= -0.05) if turn["gap"] < 0 else "not supported",
         "women": P.verdict(women["p"], adj["women"], women["gap"] <= -0.05) if women["gap"] < 0 else "not supported",
         "margin": P.verdict(p_margin, adj["margin"], au >= 0.6),
         "rajasthan": P.verdict(rj["p"], adj["rajasthan"], rj["gap"] <= -0.05) if rj["gap"] < 0 else "not supported",
         "rd": P.verdict(rdp["p"], adj["rd"], rdp["est"] <= -0.05) if rdp["est"] < 0 else "not supported"}
    pts = lambda x: f"{100 * x:+.0f} points"
    claims = [
        P.claim("in-lose", "Most sitting MPs who stand again lose",
                f"{P.LEAD[v['lose']] if k_inc / n_inc < 0.5 else 'No'}: sitting MPs who recontested won {P.pct(k_inc / n_inc)} of the time across {len(by_year)} elections.",
                f"{k_inc:,} wins in {n_inc:,} re-contests, 1967–2019; one-sided {P.fmt_p(p_lose)} against a coin flip.",
                v["lose"], "Re-election rate by election", None, {"kind": "p", "value": p_lose, "adj": adj["lose"]},
                null=P.coin_world(k_inc, n_inc, 0.5, "less", "re-contests won by the sitting MP")),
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
                v["margin"], "Previous margin and re-election", None, {"kind": "auroc", "value": au},
                null=P.null_world(null_au, au, "greater", "how well last time's margin separates winners from losers (AUROC; 0.5 = no better than chance)")),
    ]

    claims.append(P.claim("in-rd", "A party that barely wins a seat is less likely to win it next time",
                          (f"{('Not proven' if v['rd'] == 'not supported' else P.LEAD[v['rd']]) if rdp['est'] < 0 else 'No'}: comparing parties that won a seat by under 5 points with parties that lost it by under 5, "
                           f"narrow winners held the seat next time {abs(100 * rdp['est']):.0f} points {'less' if rdp['est'] < 0 else 'more'} often at the threshold "
                           f"({P.pct(rdp['right'])} vs {P.pct(rdp['left'])} re-won on average in the window)."),
                          f"{rdp['n']:,} party results in {rdp['seats']:,} seats; local straight lines each side of zero, seat-clustered bootstrap, 95% range "
                          f"{pts(rdp['lo'])} to {pts(rdp['hi'])}, {P.fmt_p(rdp['p'])}. Windows of 2.5 and 10 points give {pts(rd_sens[2.5])} and {pts(rd_sens[10.0])}. "
                          "Narrow races are close to a coin toss, so this removes the selection in simpler comparisons. Pre-registered (R1).",
                          v["rd"], "Narrow winners vs narrow losers", None, {"kind": "p", "value": rdp["p"], "adj": adj["rd"]},
                          null=P.null_world(rdp["null"], rdp["est"], "two", "jump at the threshold in a world with no incumbency effect")))
    claims.append(P.claim("in-rajasthan", "Rajasthan is tougher on sitting MPs than the rest of India",
                          (f"{('Not clearly' if v['rajasthan'] == 'not supported' else P.LEAD[v['rajasthan']]) if rj['gap'] < 0 else 'No'}: Rajasthan's sitting MPs who stood again won {P.pct(rj['rate_group'])} of the time vs "
                           f"{P.pct(rj['rate_other'])} elsewhere in the same elections ({pts(rj['gap'])}). The state swings hard with national waves — "
                           f"{P.pct(rj_year['mean'].max())} re-elected in {int(rj_year['mean'].idxmax())}, {P.pct(rj_year['mean'].min())} in {int(rj_year['mean'].idxmin())}."),
                          f"{rj['n_group']} Rajasthan re-contests; compared within each election, {P.fmt_p(rj['p'])}.",
                          v["rajasthan"], "Rajasthan's MPs, election by election", None, {"kind": "p", "value": rj["p"], "adj": adj["rajasthan"]}, tags=["rajasthan"]))
    claims.append(P.claim("in-assembly", "Rajasthan throws out its state government every five years",
                          "Can't be tested here: it's a claim about the state assembly (MLAs), and TCPD's assembly results aren't available to scripts.",
                          "Lok Sabha results only in this dataset.", "descriptive", "Rajasthan's MPs, election by election", None, tags=["rajasthan"]))

    panels = []
    panels.append(P.local(P.chart(
        "Rajasthan's MPs, election by election",
        "Share of Rajasthan's sitting MPs who stood again and won (orange), against the rest of India (grey). Bar labels: how many stood again in Rajasthan.",
        [P.bars([str(y) for y in by_year.index], P.ys(by_year["mean"].values), "All India", "--muted@0.55"),
         P.bars([str(y) for y in rj_year.index], P.ys(rj_year["mean"].values), "Rajasthan", "--accent-2", text=[f"{int(n_)}" for n_ in rj_year["size"]])],
        {"yaxis": {"tickformat": ".0%", "range": [0, 1.05]}}, [P.hline(0.5, "--muted", "dash")], wide=True)))
    panels.append(P.local(P.table(
        "Udaipur's Lok Sabha seat since 1962",
        f"Winner of each general election in Udaipur. The seat changed party {flips} times in {len(seat) - 1} elections; "
        f"{int(ud_inc['won'].sum())} of {len(ud_inc)} sitting MPs who stood again kept it.",
        ["Year", "Winner", "Party", "Margin", "Sitting MP?"],
        [[int(r.Year), str(r.Candidate).title(), r.Party, f"{r.Margin_Percentage:.1f} pts", "yes" if r.Incumbent else "–"] for r in seat.itertuples()])))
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
    bp = RD.binned(tt, "party_next", 10.0, 1.0)
    xl = np.linspace(-5, 0, 2); xr = np.linspace(0, 5, 2)
    dl_, dr_ = tt[(tt["margin"] < 0) & (tt["margin"] >= -5)], tt[(tt["margin"] >= 0) & (tt["margin"] <= 5)]
    fl, fr = np.polyfit(dl_["margin"], dl_["party_next"], 1), np.polyfit(dr_["margin"], dr_["party_next"], 1)
    panels.append(P.key(P.chart(
        "Narrow winners vs narrow losers",
        "Each dot: parties whose margin over the other top-two party fell in a 1-point band (left of zero = lost the seat, right = won it), "
        "and how often that party won the same seat at the next election. Lines: the straight-line fits within 5 points that the test uses. "
        "A drop at zero means winning the seat itself costs the party next time.",
        [P.points(P.ys(bp.index.values, 2), P.ys(bp["mean"].values), "Seat won next time", "--accent", size=7,
                  hover="margin %{x:+.1f} pts: %{y:.0%}<extra></extra>"),
         P.line(list(xl), P.ys(np.polyval(fl, xl)), "Fit (lost)", "--muted"), P.line(list(xr), P.ys(np.polyval(fr, xr)), "Fit (won)", "--accent-2")],
        {"xaxis": {"title": {"text": "party's margin last time (points)"}}, "yaxis": {"tickformat": ".0%", "range": [0, 0.8]}, "showlegend": False},
        [P.vline(0, "--line", "solid")])))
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
               "turncoat": "Turncoats punished", "women": "Women re-elected less", "margin": "Narrow winners lose", "rajasthan": "Rajasthan tougher than India",
               "rd": "Close-election discontinuity"}
    panels.append(P.tests_table(names_t, fam, adj, v))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Data:</b> TCPD's Lok Dhaba candidate histories for Lok Sabha general elections 1962–2019 (by-polls and the small 1985/1992 state polls left out). 'Incumbent' = the sitting MP for that seat standing again.</li>
<li><b>Fair comparisons:</b> waves lift or sink a whole party, so group comparisons are made within the same party, state and election (or state and election for comparisons among MPs); p-values come from shuffling the group label within those groups 5,000 times.</li>
<li><b>Eras:</b> each election's re-election rate is one data point; elections are shuffled between 1967–89 and 1991–2019.</li>
<li><b>Margins:</b> the same person's winning margin in the previous Lok Sabha election; AUROC of margin for predicting re-election, shuffled within election.</li>
<li>The TCPD files list mainly the leading candidates in each seat, so 'other candidates' means mostly major-party candidates.</li>
<li><b>Close elections (pre-registered R1):</b> the top two parties in each seat, with the party's vote-share margin over the other; outcome = the same party wins the same seat next time.
Seats redrawn in 1976 and 2008 are left out of the pairs that cross them. Jump at zero from straight lines fitted within 5 points each side; 2,000 bootstrap resamples of seats.
For the candidate rather than the party, the same design gives {pts(rdc['est'])} ({pts(rdc['lo'])} to {pts(rdc['hi'])}): descriptive, because whether a narrow loser stands again is itself a choice.</li>
<li>Holm correction across {len(fam)} tests.</li></ul>""", wide=True)))

    holds = [c for c in claims if c["verdict"] == "supported"]
    takeaway = (f"India's famous anti-incumbency is weaker than its reputation in the Lok Sabha: sitting MPs who stand again win {P.pct(k_inc / n_inc)} of the time, "
                + (f"and parties holding a seat do {pts(adv['gap'])} worse with them than with new faces. " if v["disadvantage"] in ("supported", "mixed") else
                   f"and in seats a party holds, re-nominating the MP goes {'better' if adv['gap'] > 0 else 'no worse'} than fielding a new face ({pts(adv['gap'])}). ")
                + (f"Party-switchers are the ones voters punish ({pts(turn['gap'])}). " if v["turncoat"] == "supported" else "")
                + (f"A narrow win last time is the clearest warning sign ({P.pct(close)} re-elected vs {P.pct(safe)} for safe seats)." if v["margin"] == "supported" else ""))
    evidence = f"{len(gen):,} candidacies across {gen['Year'].nunique()} elections; {len(holds)} of {len(claims)} claims hold up after correcting for {len(fam)} tests."
    last_seat = seat.iloc[-1]
    now_local = [P.now_item(f"Udaipur MP elected {int(last_seat['Year'])}", str(last_seat["Candidate"]).title(),
                            f"{last_seat['Party']}, won by {last_seat['Margin_Percentage']:.0f} points. The seat has changed party {flips} times since 1962.", "low", place="udaipur"),
                 P.now_item(f"Rajasthan MPs re-elected in {int(rj_year.index.max())}", P.pct(rj_year['mean'].iloc[-1]),
                            f"{int(rj_year['size'].iloc[-1])} stood again; Rajasthan long-run {P.pct(rj['rate_group'])}, India {P.pct(k_inc / n_inc)}.", "medium", place="rajasthan")]
    now = now_local + [P.now_item(f"Sitting MPs re-elected in {last}", P.pct(by_year.loc[last, "mean"]), f"{int(by_year.loc[last, 'size'])} stood again; long-run {P.pct(k_inc / n_inc)}.", "medium", "India")]
    now = [dict(n, place=n.get("place") or "india") for n in now]
    big_margin = seat[seat["Margin_Percentage"] >= 15]
    local_html = (f"<p>Udaipur has changed party {flips} times in {len(seat) - 1} Lok Sabha elections since 1962, and "
                  f"{int(ud_inc['won'].sum())} of {len(ud_inc)} sitting MPs who stood again kept the seat. "
                  f"Across Rajasthan, sitting MPs win {P.pct(rj['rate_group'])} of re-contests — {('below' if rj['gap'] < 0 else 'above')} the {P.pct(rj['rate_other'])} elsewhere in the same elections.</p><ul>"
                  f"<li><b>What decides it here?</b> National waves: Rajasthan's re-election rate swings from {P.pct(rj_year['mean'].min())} to {P.pct(rj_year['mean'].max())} between elections, "
                  f"much more than any individual MP's record.</li>"
                  f"<li><b>Safe-looking seats aren't safe:</b> across India, MPs who won by 15+ points were re-elected only {P.pct(safe)} of the time.</li>"
                  f"<li><b>Switching parties is what voters punish</b> ({pts(turn['gap'])} for turncoat MPs). The state assembly's famous five-year swing can't be checked with this data.</li></ul>")
    story = P.story("Rajasthan is famous for throwing out its government every five years. Do voters here — and across India — really punish whoever is in the seat?",
                    local_html, f"Udaipur's seat has changed party {flips} times since 1962; Rajasthan re-elects {P.pct(rj['rate_group'])} of sitting MPs who stand again.")
    return {"title": "Anti-Incumbency Index", "story": story, "question": "Do Indian voters really throw out sitting MPs?",
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://lokdhaba.ashoka.edu.in/'>TCPD Lok Dhaba</a> (Trivedi Centre for Political Data, Ashoka University), via "
                       "<a href='https://github.com/tcpd/lokdhaba'>TCPD's GitHub</a>.",
            "gaps": "Covers Lok Sabha (MPs) 1962–2019. State assembly (MLA) data and the 2024 election need Lok Dhaba's download service, which didn't respond to scripted requests.",
            "panels": panels, "claims": claims, "now": now}
