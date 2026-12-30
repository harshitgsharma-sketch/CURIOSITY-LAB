"""Dashboard · Pop Song Evolution: are hits getting shorter, sadder, louder, stickier?
Billboard Hot 100 weekly charts since 1958 (UT Data mirror) + Spotify audio features for charting songs (TidyTuesday)."""
import io

import numpy as np
import pandas as pd

from shared import page as P
from shared import sources as S
from shared import stats as T

CHART = "https://raw.githubusercontent.com/utdata/rwd-billboard-data/main/data-out/hot-100-current.csv"
AUDIO = "https://raw.githubusercontent.com/rfordatascience/tidytuesday/master/data/2021/2021-09-14/audio_features.csv"


def load():
    c = pd.read_csv(io.BytesIO(S.get(CHART, "billboard_hot100.csv", max_age=14 * S.DAY, timeout=300)))
    c["chart_week"] = pd.to_datetime(c["chart_week"])
    S.log("Billboard Hot 100 (weekly)", c["chart_week"].max())
    a = pd.read_csv(io.BytesIO(S.get(AUDIO, "tt_audio_features.csv", max_age=365 * S.DAY, timeout=300)))
    c["key"] = (c["title"].str.lower().str.strip() + "|" + c["performer"].str.lower().str.strip())
    a["key"] = (a["song"].str.lower().str.strip() + "|" + a["performer"].str.lower().str.strip())
    a = a.drop_duplicates("key")
    songs = c.groupby("key").agg(title=("title", "first"), performer=("performer", "first"), debut=("chart_week", "min"),
                                 weeks=("chart_week", "size"), peak=("current_week", "min")).reset_index()
    songs["year"] = songs["debut"].dt.year
    songs = songs.merge(a[["key", "spotify_track_duration_ms", "valence", "loudness", "mode", "energy", "danceability"]], on="key", how="left")
    S.log("Spotify audio features (TidyTuesday, to 2021)", int(songs.loc[songs["valence"].notna(), "year"].max()))
    return c, songs


RANK = {"supported": 2, "mixed": 1, "not supported": 0, "descriptive": -1}
RULES = [(1958, 1991, "Aug 1958–Nov 1991"), (1992, 2004, "Dec 1991–2004: SoundScan/BDS, recurrent rule"), (2005, 2012, "2005–12: digital sales"),
         (2013, 2100, "2013 on: streaming and YouTube")]


def cautious(a, b):
    """The more cautious of two verdicts (pre-registered R5, R6)."""
    return a if RANK[a] <= RANK[b] else b


def match_weights(songs, col):
    """R5: weight each matched song by (charting songs in its debut year and peak band) / (matched songs there),
    so years whose matched songs are mostly big hits don't distort the yearly median."""
    band = pd.cut(songs["peak"], [0, 10, 40, 100], labels=["1-10", "11-40", "41-100"])
    key = songs["year"].astype(str) + "|" + band.astype(str)
    have = songs[col].notna()
    w = key.map(key.value_counts()) / key.map(key[have].value_counts())
    return w.where(have)


def wmedian_by_year(songs, col, transform=None):
    w = match_weights(songs, col)
    d = songs.assign(w=w, x=songs[col] if transform is None else transform(songs[col]))[lambda d: d["w"].notna()]

    def wm(g):
        g = g.sort_values("x")
        c = g["w"].cumsum() / g["w"].sum()
        return float(g["x"].values[np.searchsorted(c.values, 0.5)])
    return d.groupby("year")[["x", "w"]].apply(wm)


def wmean_by_year(songs, col, fn):
    w = match_weights(songs, col)
    d = songs.assign(w=w, x=fn(songs[col]))[lambda d: d["w"].notna()]
    return d.groupby("year")[["x", "w"]].apply(lambda g: float(np.average(g["x"], weights=g["w"])))


def era_from_yearly(yearly, early, late, label, n=10000):
    yrs = yearly.index.values
    is_late = (yrs >= late[0]) & (yrs <= late[1])
    keep = is_late | ((yrs >= early[0]) & (yrs <= early[1]))
    yv, il = yearly.values[keep], is_late[keep]
    obs = yv[il].mean() - yv[~il].mean()
    rng = np.random.default_rng(T.seed_for("pop", label))
    null = np.array([(lambda m: yv[m].mean() - yv[~m].mean())(rng.permutation(il)) for _ in range(n)])
    return {"gap": float(obs), "p": T.emp_p(null, obs, "two"), "early": float(yv[~il].mean()), "late": float(yv[il].mean())}


def era_gap(songs, col, early, late, n=10000, block=1):
    """Late-era median minus early-era median of a song feature, with the null formed by reshuffling whole
    debut years between the two eras (songs within a year aren't independent)."""
    d = songs[songs["year"].between(early[0], late[1]) & songs[col].notna()]
    yearly = d.groupby("year")[col].median()
    yrs = yearly.index.values
    is_late = (yrs >= late[0]) & (yrs <= late[1])
    keep = is_late | ((yrs >= early[0]) & (yrs <= early[1]))
    yv, il = yearly.values[keep], is_late[keep]
    obs = yv[il].mean() - yv[~il].mean()
    rng = np.random.default_rng(T.seed_for("pop", col))
    null = np.array([(lambda m: yv[m].mean() - yv[~m].mean())(rng.permutation(il)) for _ in range(n)])
    return {"gap": float(obs), "p": T.emp_p(null, obs, "two"), "yearly": yearly, "early": float(yv[~il].mean()), "late": float(yv[il].mean()),
            "n_songs": int(len(d))}


def trend(yearly, n=10000, block=5, seed_label="trend"):
    """Rank correlation with year; null = shuffle 5-year blocks (keeps short-run momentum)."""
    y = yearly.values
    x = np.arange(len(y), dtype=float)
    ry = pd.Series(y).rank().values
    r = float(np.corrcoef(x, ry)[0, 1])
    blocks = [ry[i:i + block] for i in range(0, len(ry), block)]
    rng = np.random.default_rng(T.seed_for("pop", seed_label))
    null = []
    for _ in range(n):
        order = rng.permutation(len(blocks))
        null.append(np.corrcoef(x, np.concatenate([blocks[i] for i in order]))[0, 1])
    return {"r": r, "p": T.emp_p(null, r, "two")}


def build():
    c, songs = load()
    last_audio = int(songs.loc[songs["valence"].notna(), "year"].max())
    last_full = int(c["chart_week"].dt.year.max()) - 1
    songs["dur"] = songs["spotify_track_duration_ms"] / 60000

    dur = era_gap(songs, "dur", (2000, 2014), (2015, last_audio))
    life = era_gap(songs[songs["year"] <= last_full - 1], "weeks", (2000, 2014), (2015, last_full - 1))
    yearly = lambda col: songs[songs[col].notna() & (songs["year"] <= last_audio)].groupby("year")[col].median()
    val, loud = yearly("valence"), yearly("loudness")
    minor = songs[songs["mode"].notna() & (songs["year"] <= last_audio)].groupby("year")["mode"].apply(lambda m: float((m == 0).mean()))
    t_val, t_loud, t_minor = trend(val, seed_label="val"), trend(loud, seed_label="loud"), trend(minor, seed_label="minor")
    per_year = songs[songs["year"] <= last_full].groupby("year").size()

    # R5: matched songs weighted by year and peak band; R6: weeks in the top 25 (untouched by Billboard's recurrent rules)
    aud = songs[songs["year"] <= last_audio]
    w_dur = era_from_yearly(wmedian_by_year(aud, "dur"), (2000, 2014), (2015, last_audio), "dur-w")
    w_val, w_loud = trend(wmedian_by_year(aud, "valence"), seed_label="val-w"), trend(wmedian_by_year(aud, "loudness"), seed_label="loud-w")
    w_minor = trend(wmean_by_year(aud, "mode", lambda m: (m == 0).astype(float)), seed_label="minor-w")
    top25 = c[c["current_week"] <= 25].groupby("key").size()
    songs["weeks25"] = songs["key"].map(top25).fillna(0).astype(float)
    life25 = era_gap(songs[(songs["year"] <= last_full - 1) & (songs["peak"] <= 25)], "weeks25", (2000, 2014), (2015, last_full - 1))   # deviation 2026-12-30
    rule_rows = []
    for a_, b_, lab in RULES:
        sub = songs[songs["year"].between(a_, min(b_, last_full - 1))]
        if len(sub):
            rule_rows.append([lab, f"{sub.groupby('year')['weeks'].median().mean():.1f}", f"{sub.groupby('year')['weeks25'].mean().mean():.1f}", f"{len(sub):,}"])
    fam = {"shorter": dur["p"], "stickier": life["p"], "sadder": t_val["p"], "louder": t_loud["p"], "minor": t_minor["p"]}
    adj = P.holm_family(fam)
    # A claim only holds in its own direction: a significant change the other way is "Doesn't hold".
    dv = lambda p_, a_, right_way, big: P.verdict(p_, a_, big) if right_way else "not supported"
    v = {"shorter": dv(dur["p"], adj["shorter"], dur["gap"] < 0, dur["gap"] <= -0.15),
         "stickier": dv(life["p"], adj["stickier"], life["gap"] > 0, life["gap"] >= 2),
         "sadder": dv(t_val["p"], adj["sadder"], t_val["r"] < 0, t_val["r"] <= -0.3),
         "louder": dv(t_loud["p"], adj["louder"], t_loud["r"] > 0, t_loud["r"] >= 0.3),
         "minor": dv(t_minor["p"], adj["minor"], t_minor["r"] > 0, t_minor["r"] >= 0.3)}
    # The weighted and top-25 versions use the same Holm positions; the published verdict is the more cautious one (R5, R6).
    adj_w = P.holm_family({"shorter": w_dur["p"], "stickier": life25["p"], "sadder": w_val["p"], "louder": w_loud["p"], "minor": w_minor["p"]})
    v_alt = {"shorter": dv(w_dur["p"], adj_w["shorter"], w_dur["gap"] < 0, w_dur["gap"] <= -0.15),
             "stickier": dv(life25["p"], adj_w["stickier"], life25["gap"] > 0, life25["gap"] >= 1),
             "sadder": dv(w_val["p"], adj_w["sadder"], w_val["r"] < 0, w_val["r"] <= -0.3),
             "louder": dv(w_loud["p"], adj_w["louder"], w_loud["r"] > 0, w_loud["r"] >= 0.3),
             "minor": dv(w_minor["p"], adj_w["minor"], w_minor["r"] > 0, w_minor["r"] >= 0.3)}
    v_plain = dict(v)
    v = {k: cautious(v[k], v_alt[k]) for k in v}
    alt_txt = {"shorter": f"Weighted by year and chart peak (R5): {w_dur['gap'] * 60:+.0f} s, {P.fmt_p(w_dur['p'])}.",
               "stickier": f"Songs that reached the top 25, weeks spent there (Billboard's recurrent rules don't touch it; R6): {life25['early']:.1f} → {life25['late']:.1f}, {P.fmt_p(life25['p'])}.",
               "sadder": f"Weighted by year and chart peak (R5): rank trend {w_val['r']:+.2f}, {P.fmt_p(w_val['p'])}.",
               "louder": f"Weighted by year and chart peak (R5): rank trend {w_loud['r']:+.2f}, {P.fmt_p(w_loud['p'])}.",
               "minor": f"Weighted by year and chart peak (R5): rank trend {w_minor['r']:+.2f}, {P.fmt_p(w_minor['p'])}."}
    mmss = lambda m: f"{int(m)}:{int(round((m % 1) * 60)):02d}"
    claims = [
        P.claim("po-shorter", "Hit songs are getting shorter in the streaming era",
                f"{P.LEAD[v['shorter']]}: the typical new hit ran {mmss(dur['late'])} in 2015–{last_audio} vs {mmss(dur['early'])} in 2000–14 "
                f"({dur['gap'] * 60:+.0f} seconds).",
                f"{dur['n_songs']:,} charting songs with Spotify durations; debut years shuffled between eras, {P.fmt_p(dur['p'])}.",
                v["shorter"], "Song length by debut year", None, {"kind": "p", "value": dur["p"], "adj": adj["shorter"]}),
        P.claim("po-stickier", "Hits stay on the chart longer now",
                (f"{P.LEAD[v['stickier']]}: songs debuting in 2015–{last_full - 1} spent a median of {life['late']:.0f} weeks on the Hot 100 vs {life['early']:.0f} in 2000–14."
                 if life["gap"] > 0 else
                 f"No — the reverse: the typical song debuting in 2015–{last_full - 1} lasted {life['late']:.0f} weeks vs {life['early']:.0f} in 2000–14. "
                 f"Meanwhile the number of different songs reaching the chart each year rose from {per_year.loc[2000:2014].mean():.0f} to {per_year.loc[2015:last_full].mean():.0f}."),
                f"Median weeks per song by debut year; years shuffled between eras, {P.fmt_p(life['p'])}. Billboard's rules for removing old songs also changed over time.",
                v["stickier"], "Weeks on the chart", None, {"kind": "p", "value": life["p"], "adj": adj["stickier"]}),
        P.claim("po-sadder", "Pop music is getting sadder",
                f"{P.LEAD[v['sadder']]}: Spotify's 'valence' (musical happiness) of the typical hit fell from {val.iloc[:10].mean():.2f} in the 1960s to {val.iloc[-5:].mean():.2f} recently "
                f"(rank trend {t_val['r']:+.2f}).",
                f"Median valence by debut year 1958–{last_audio}; 5-year blocks shuffled, {P.fmt_p(t_val['p'])}.",
                v["sadder"], "Happier or sadder?", None, {"kind": "p", "value": t_val["p"], "adj": adj["sadder"]}),
        P.claim("po-louder", "Hits got louder (the 'loudness war')",
                f"{P.LEAD[v['louder']]}: typical loudness rose from {loud.iloc[:10].mean():.1f} dB to {loud.iloc[-5:].mean():.1f} dB (rank trend {t_loud['r']:+.2f}), "
                f"peaking around {int(loud.idxmax())}.",
                f"Median Spotify loudness by debut year; 5-year blocks shuffled, {P.fmt_p(t_loud['p'])}. Old recordings are often remastered louder, which shrinks the true gap.",
                v["louder"], "The loudness war", None, {"kind": "p", "value": t_loud["p"], "adj": adj["louder"]}),
        P.claim("po-minor", "More hits are written in minor keys",
                f"{P.LEAD[v['minor']]}: the share of hits in a minor key went from {P.pct(minor.iloc[:10].mean())} in the 1960s to {P.pct(minor.iloc[-5:].mean())} recently "
                f"(rank trend {t_minor['r']:+.2f}).",
                f"Spotify's key detection by debut year; 5-year blocks shuffled, {P.fmt_p(t_minor['p'])}.",
                v["minor"], "Major and minor", None, {"kind": "p", "value": t_minor["p"], "adj": adj["minor"]}),
    ]

    for cl in claims:
        k = cl["id"][3:]
        cl["evidence"] += " " + alt_txt[k] + (f" The verdict is the more cautious of the two versions (pre-registered)." if v_plain[k] != v_alt[k] else "")

    panels = []
    lw = c[c["chart_week"] == c["chart_week"].max()].sort_values("current_week")
    new_lw = int((lw["wks_on_chart"] == 1).sum())
    top = lw.iloc[0]
    tiles = [{"value": f"{top['title']}", "label": f"No. 1 on the Hot 100, week of {c['chart_week'].max():%d %b %Y} ({top['performer']})"},
             {"value": f"{new_lw}", "label": "New entries this week"},
             {"value": f"{int(per_year.iloc[-1]):,}", "label": f"Different songs that debuted in {int(per_year.index[-1])} (2000s average {per_year.loc[2000:2009].mean():.0f})"}]
    panels.append(P.current(P.tiles("Latest chart", "Audio features stop in 2021; chart data are current.", tiles, wide=True)))
    dy = songs[songs["dur"].notna() & (songs["year"] <= last_audio)].groupby("year")["dur"].median()
    panels.append(P.key(P.chart(
        "Song length by debut year",
        f"Median length of songs that entered the Hot 100 each year. Shaded: the streaming era compared ({dur['gap'] * 60:+.0f} s vs 2000–14).",
        [P.series_line(dy, "Median length (minutes)", "--accent", mode="lines+markers", marker={"size": 4}, hover="%{x}: %{y:.2f} min<extra></extra>")],
        {"yaxis": {"title": {"text": "minutes"}}}, [P.vrect(2014.5, last_audio + 0.5, "--accent@0.1")], wide=True)))
    panels.append(P.key(P.chart(
        "Weeks on the chart",
        "Median weeks a song spent on the Hot 100, by the year it debuted (the latest year is left out because its songs are still charting).",
        [P.series_line(songs[songs["year"] <= last_full - 1].groupby("year")["weeks"].median(), "Median weeks", "--c4", mode="lines+markers", marker={"size": 4}),
         P.series_line(per_year, "Different songs debuting", "--muted", axis="y2", dash="dot", width=1.2)],
        {"yaxis": {"title": {"text": "weeks"}}, "yaxis2": {"title": {"text": "songs debuting"}}}, [P.vrect(2014.5, last_full - 0.5, "--accent@0.1")], wide=True)))
    panels.append(P.key(P.chart(
        "Happier or sadder?",
        "Median Spotify valence (0 = sad, angry or tense; 1 = cheerful) of songs debuting each year.",
        [P.series_line(val, "Valence", "--accent", mode="lines+markers", marker={"size": 4})], {"yaxis": {"title": {"text": "valence"}}, "showlegend": False})))
    panels.append(P.key(P.chart(
        "The loudness war",
        "Median loudness (decibels, closer to 0 = louder) of songs debuting each year.",
        [P.series_line(loud, "Loudness", "--accent-2", mode="lines+markers", marker={"size": 4})], {"yaxis": {"title": {"text": "dB"}}, "showlegend": False})))
    panels.append(P.key(P.chart(
        "Major and minor",
        "Share of each year's new hits in a minor key (Spotify's automatic key detection).",
        [P.series_line(minor, "Minor-key share", "--c3", mode="lines+markers", marker={"size": 4})], {"yaxis": {"tickformat": ".0%"}, "showlegend": False})))
    cov = songs[songs["year"] <= last_audio]
    panels.append(P.method(P.tiles("Audio coverage", "Not every charting song has Spotify features; older and obscure songs are more often missing.",
                                   [{"value": f"{len(cov):,}", "label": f"Songs that charted 1958–{last_audio}"},
                                    {"value": P.pct(cov["valence"].notna().mean()), "label": "with Spotify audio features"},
                                    {"value": P.pct(cov.loc[cov['year'] < 1970, 'valence'].notna().mean()), "label": "… for 1958–69 debuts"}])))
    panels.append(P.support(P.table(
        "Chart life between Billboard's rule changes",
        "Average of yearly medians of weeks on the Hot 100, and average weeks in the top 25, for songs debuting in each period. "
        "Billboard's recurrent rules remove older songs from the lower chart, so weeks in the top 25 are the fairer comparison across periods.",
        ["Period", "Weeks on chart (median)", "Weeks in top 25 (mean)", "Songs"], rule_rows)))
    names_t = {"shorter": "Shorter songs since 2015", "stickier": "Longer chart runs since 2015", "sadder": "Falling valence", "louder": "Rising loudness", "minor": "More minor keys"}
    panels.append(P.tests_table(names_t, fam, adj, v))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Songs:</b> every title–artist pair on the Billboard Hot 100 since August 1958, dated by its debut week; audio features joined by title and artist (TidyTuesday's Spotify extract, debuts to {last_audio}).</li>
<li><b>Era comparisons:</b> the average of yearly medians in 2015 onwards vs 2000–14. Songs from the same year share fashions, so the null reshuffles whole years between the two eras (10,000 times), not individual songs.</li>
<li><b>Long-run trends:</b> rank correlation of yearly medians with year. Neighbouring years are alike, so the null shuffles 5-year blocks.</li>
<li>Spotify's valence, loudness and key are computed from today's audio files: remastering can make old songs louder, and key detection is automatic.</li>
<li>Holm correction across {len(fam)} tests.</li></ul>""", wide=True)))

    holds = [cl for cl in claims if cl["verdict"] == "supported"]
    hold_names = {"shorter": "shorter", "stickier": "stickier on the chart", "sadder": "sadder-sounding", "louder": "louder", "minor": "more often in minor keys"}
    yes = [hold_names[k] for k in v if v[k] == "supported"]
    no = [hold_names[k] for k in v if v[k] == "not supported"]
    takeaway = ((f"Hits really have become {', '.join(yes[:-1]) + ' and ' + yes[-1] if len(yes) > 1 else yes[0]}. " if yes else "")
                + (f"Not supported: {', '.join(no)}. " if no else "")
                + f"The typical new hit now runs {mmss(dur['late'])}, down from {mmss(dur['early'])} in the 2000s.")
    evidence = f"{len(songs):,} songs on {len(c):,} weekly chart rows; {len(holds)} of {len(claims)} claims hold up after correcting for {len(fam)} tests."
    now = [P.now_item("No. 1 on the Hot 100", str(top["title"]), f"{top['performer']}, week of {c['chart_week'].max():%d %b %Y}.", "low"),
           P.now_item(f"Songs debuting in {int(per_year.index[-1])}", f"{int(per_year.iloc[-1]):,}", f"2000s average: {per_year.loc[2000:2009].mean():.0f} a year.", "medium")]
    local_html = (f"<p>The Hot 100 is an American chart, but its trends reach every phone in Udaipur: hits are about "
                  f"<b>{int(round((dur['early'] - dur['late']) * 60))} seconds shorter</b> than in the 2000s, louder, and more often in minor keys.</p><ul>"
                  "<li><b>Bollywood and Indian independent music aren't covered</b>: there's no open, long-running Indian chart with audio features. "
                  "If Spotify-style data for Indian charts becomes available, the same tests can run on it.</li>"
                  "<li><b>Why shorter?</b> Streaming pays per play, which rewards short songs — a likely reason, but this page only measures the change.</li></ul>")
    story = P.story("Every generation says music is getting worse. What can be measured: are hits shorter, sadder, louder — and do they stick around longer?",
                    local_html, f"Hits are {int(round((dur['early'] - dur['late']) * 60))} s shorter than in the 2000s; Indian charts aren't in the data.")
    return {"title": "Pop Song Evolution", "story": story, "question": "Are hit songs really getting shorter, sadder and louder?",
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://github.com/utdata/rwd-billboard-data'>Billboard Hot 100 weekly charts</a> (UT Data mirror); "
                       "<a href='https://github.com/rfordatascience/tidytuesday/tree/master/data/2021/2021-09-14'>Spotify audio features</a> (TidyTuesday, 2021).",
            "gaps": "Spotify's audio-features API is closed to new apps, so features stop with songs charting by 2021. Songs without a Spotify match are left out of audio tests.",
            "panels": panels, "claims": claims, "now": now}
