"""Dashboard · Word Weather: what the words in books say about us, tested against chance.
Google Books Ngram Viewer (English corpus, 1800–2022), case-insensitive yearly frequencies."""
import json
import urllib.parse

import numpy as np
import pandas as pd

from shared import page as P
from shared import sources as S
from shared import stats as T

START, END = 1800, 2022
EMOTION = ["joy", "happy", "happiness", "love", "glad", "sad", "sadness", "grief", "sorrow", "fear", "afraid", "anger", "angry",
           "rage", "disgust", "surprise", "delight", "misery", "despair", "cheerful"]
CONTROL = ["table", "window", "river", "street", "paper", "wall", "door", "road", "tree", "chair", "stone", "bridge",
           "letter", "garden", "field", "glass", "floor", "box", "wood", "hill"]
SELF = ["i", "me", "my", "mine", "myself"]
GROUP = ["we", "us", "our", "ours", "ourselves"]
SWEAR = ["fuck", "fucking", "shit", "damn", "bastard", "bitch", "hell"]
WAR = ["war"]
OK = ["okay", "ok", "all right", "alright"]
LOCAL = ["rajasthan", "rajputana", "udaipur", "mewar", "jaipur", "monsoon"]
WARS = {"First World War": (1914, 1918), "Second World War": (1939, 1945)}


def _norm(ngram):
    """Ngram returns 'anti - incumbency' and "year 's"; key results by the phrase as written."""
    return ngram.lower().replace(" - ", "-").replace(" 's", "'s").replace(" ' s", "'s")


def ngrams(words):
    out = {}
    for i in range(0, len(words), 10):
        batch = words[i:i + 10]
        q = urllib.parse.quote(",".join(batch))
        url = f"https://books.google.com/ngrams/json?content={q}&year_start={START}&year_end={END}&corpus=en&smoothing=0&case_insensitive=true"
        data = json.loads(S.get(url, f"ngram_{'_'.join(w.replace(' ', '+') for w in batch)}.json", max_age=90 * S.DAY, pause=1.0))
        for item in data:
            if item["type"] == "CASE_INSENSITIVE":
                out[_norm(item["ngram"].replace(" (All)", ""))] = pd.Series(item["timeseries"], index=range(START, START + len(item["timeseries"])))
        for w in batch:   # words with only one spelling come back as plain NGRAM
            if w not in out:
                for item in data:
                    if _norm(item["ngram"]) == w and item["type"] == "NGRAM":
                        out[w] = pd.Series(item["timeseries"], index=range(START, START + len(item["timeseries"])))
    S.log("Google Books Ngram (English)", END)
    return pd.DataFrame(out)


def ratio_trend(num, den, start, end, seed):
    r = (num.loc[start:end] / den.loc[start:end])
    rho, p = T.block_trend(np.log(r.values), seed=seed)
    return {"series": r, "r": rho, "p": p, "first": float(r.loc[start:start + 9].mean()), "last": float(r.loc[end - 9:end].mean())}


def war_bumps(war):
    """Is 'war' more common during each world war than in the decade around it, and is that bump unusual among
    all windows of the same length (placebo windows)?"""
    lw = np.log(war)
    res = {}
    for name, (a, b) in WARS.items():
        def bump(a_, b_):
            ref = pd.concat([lw.loc[a_ - 10:a_ - 1], lw.loc[b_ + 1:b_ + 10]])
            return float(lw.loc[a_:b_].mean() - ref.mean())
        obs = bump(a, b)
        L = b - a
        placebo = [bump(s, s + L) for s in range(START + 10, END - 10 - L) if not (s <= b and s + L >= a)]
        res[name] = {"bump": float(np.exp(obs) - 1), "p": T.emp_p(placebo, obs, "greater"), "n": len(placebo)}
    return res


def build():
    words = list(dict.fromkeys(EMOTION + CONTROL + SELF + GROUP + SWEAR + WAR + OK + LOCAL))
    df = ngrams(words)
    have = lambda ws: [w for w in ws if w in df]

    emo = ratio_trend(df[have(EMOTION)].sum(axis=1), df[have(CONTROL)].sum(axis=1), 1900, 2019, 1)
    ind = ratio_trend(df[have(SELF)].sum(axis=1), df[have(GROUP)].sum(axis=1), 1960, END, 2)
    swe = ratio_trend(df[have([w for w in SWEAR if w not in ("damn", "hell")])].sum(axis=1), df[have(CONTROL)].sum(axis=1), 1950, END, 3)
    okr = ratio_trend(df["okay"], df[have(["all right", "alright"])].sum(axis=1), 1950, END, 4)   # 'OK' alone is swamped by abbreviations
    ok_loose = ratio_trend(df[have(["okay", "ok"])].sum(axis=1), df[have(["all right", "alright"])].sum(axis=1), 1950, END, 5)
    cross_loose = next((y for y in ok_loose["series"].index if ok_loose["series"][y] > 1), None)
    cross = next((y for y in okr["series"].index if okr["series"][y] > 1), None)
    wb = war_bumps(df["war"])
    p_war = max(x["p"] for x in wb.values())    # both wars must stand out

    fam = {"emotion": emo["p"], "self": ind["p"], "swear": swe["p"], "ok": okr["p"], "war": p_war}
    adj = P.holm_family(fam)
    dv = lambda k, right, big: P.verdict(fam[k], adj[k], big) if right else "not supported"
    v = {"emotion": dv("emotion", emo["r"] < 0, emo["last"] / emo["first"] < 0.85),
         "self": dv("self", ind["r"] > 0, ind["last"] / ind["first"] > 1.15),
         "swear": dv("swear", swe["r"] > 0, swe["last"] / swe["first"] > 1.5),
         "ok": dv("ok", okr["r"] > 0, cross is not None),
         "war": dv("war", all(x["bump"] > 0 for x in wb.values()), all(x["bump"] > 0.2 for x in wb.values()))}
    chg = lambda d: f"{d['last'] / d['first'] - 1:+.0%}"
    claims = [
        P.claim("wo-emotion", "Books are becoming less emotional",
                (f"{P.LEAD[v['emotion']]}: emotion words (joy, fear, anger, sadness…) relative to everyday nouns changed {chg(emo)} from the 1900s to the 2010s "
                 f"(rank trend {emo['r']:+.2f})." if emo["r"] < 0 else
                 f"No — the reverse: emotion words (joy, fear, anger, sadness…) relative to everyday nouns rose {chg(emo)} from the 1900s to the 2010s "
                 f"(rank trend {emo['r']:+.2f})."),
                f"{len(have(EMOTION))} emotion words ÷ {len(have(CONTROL))} neutral nouns, 1900–2019; 5-year blocks shuffled, {P.fmt_p(emo['p'])}.",
                v["emotion"], "Emotion in books", None, {"kind": "p", "value": emo["p"], "adj": adj["emotion"]}),
        P.claim("wo-self", "'I' is replacing 'we' (rising individualism)",
                f"{P.LEAD[v['self']]}: 'I, me, my' relative to 'we, us, our' changed {chg(ind)} from the 1960s to the 2010s (rank trend {ind['r']:+.2f}).",
                f"1960–{END}; 5-year blocks shuffled, {P.fmt_p(ind['p'])}. Fiction and memoir make up more of recent books, which may push 'I' up by itself.",
                v["self"], "I versus we", None, {"kind": "p", "value": ind["p"], "adj": adj["self"]}),
        P.claim("wo-swear", "Swearing in books is rising",
                f"{P.LEAD[v['swear']]}: strong swear words relative to everyday nouns changed {chg(swe)} from the 1950s to the 2010s (rank trend {swe['r']:+.2f}).",
                f"1950–{END}; 5-year blocks shuffled, {P.fmt_p(swe['p'])}.", v["swear"], "Swearing in print", None, {"kind": "p", "value": swe["p"], "adj": adj["swear"]}),
        P.claim("wo-ok", "'OK' has overtaken 'all right'",
                f"{P.LEAD[v['ok']] if cross else 'Not yet in books'}: " + (f"'okay' passed 'all right/alright' in {cross}" if cross else
                                                                  f"'okay' is rising fast but is still at {P.pct(okr['series'].iloc[-1])} of 'all right/alright'") + f" (rank trend {okr['r']:+.2f}).",
                f"'okay' only, 1950–{END}; 5-year blocks shuffled, {P.fmt_p(okr['p'])}. Counting 'OK' too would put the crossover in {cross_loose}, "
                f"but 'OK' is swamped by abbreviations (Oklahoma, table entries).",
                v["ok"], "OK versus all right", None, {"kind": "p", "value": okr["p"], "adj": adj["ok"]}),
        P.claim("wo-war", "World wars leave a mark on the language",
                f"{P.LEAD[v['war']]}: 'war' ran {wb['First World War']['bump']:+.0%} above the surrounding decades during 1914–18 and "
                f"{wb['Second World War']['bump']:+.0%} during 1939–45.",
                f"Each bump ranked against every other window of the same length since 1810 (placebo windows); weaker of the two {P.fmt_p(p_war)}.",
                v["war"], "War in words", None, {"kind": "p", "value": p_war, "adj": adj["war"]}),
        P.claim("wo-cycles", "Word fashions come back in cycles",
                "Can't be tested fairly here: a few rises and falls per word over two centuries are too few repeats to tell a cycle from drift.",
                "Would need many words and a cycle test against red noise (as in the Time Cycles project).", "descriptive", "Emotion in books", None),
    ]

    rr = (df["rajasthan"] / df["rajputana"]).loc[1900:]
    cross_rj = next((y for y in rr.index if rr[y] > 1), None)
    ud_peak = int(df["udaipur"].loc[1850:].idxmax())
    ud_ratio = float(df["udaipur"].loc[END - 9:END].mean() / df["udaipur"].loc[1900:1909].mean())
    claims.append(P.claim("wo-rajasthan", "'Rajasthan' replaced 'Rajputana' after independence",
                          f"A matter of record, shown as description: 'Rajasthan' overtook 'Rajputana' in English books in {cross_rj}, soon after the state was formed in 1949; "
                          f"'Udaipur' is {ud_ratio:.1f}× as common in books now as in the 1900s.",
                          "Google Books, case-insensitive; a renaming isn't a chance event, so there's nothing to test against.", "descriptive",
                          "Udaipur and Rajasthan in print", None, tags=["rajasthan"]))

    panels = []
    loc = df[["rajasthan", "rajputana", "udaipur", "mewar", "jaipur"]].loc[1850:] * 1e6
    panels.append(P.local(P.chart(
        "Udaipur and Rajasthan in print",
        f"Mentions per million words in English books, 1850–{END}. 'Rajputana' gives way to 'Rajasthan' after 1949; Udaipur and Mewar rise with travel writing and history.",
        [P.series_line(loc[c], c.title(), col) for c, col in zip(loc.columns, P.SERIES_COLORS)],
        {"yaxis": {"type": "log", "title": {"text": "per million words (log)"}}}, [P.vline(1949, "--muted", "dot")], wide=True)))
    tiles = [{"value": chg(emo), "label": "Emotion words vs everyday nouns, 1900s → 2010s"},
             {"value": chg(ind), "label": "'I' vs 'we', 1960s → 2010s"},
             {"value": str(cross) if cross else "not yet", "label": "Year 'OK' overtook 'all right'"}]
    panels.append(P.current(P.tiles("Headline numbers", f"Google Books English corpus, latest year {END}. Books lag the spoken language; the corpus is updated every few years.", tiles, wide=True)))
    for key_, d, title, help_, color in (
        ("emotion", emo, "Emotion in books", "Emotion words per everyday noun, by year (1.0 = equal frequency).", "--accent"),
        ("self", ind, "I versus we", "'I, me, my, mine, myself' per 'we, us, our, ours, ourselves'.", "--c3"),
        ("swear", swe, "Swearing in print", "Strong swear words per everyday noun (log scale).", "--accent-2"),
        ("ok", okr, "OK versus all right", "'okay' per 'all right/alright'; above 1 = okay more common.", "--c4")):
        lay = {"showlegend": False, "yaxis": {"type": "log"} if key_ == "swear" else {}}
        panels.append(P.key(P.chart(title, help_, [P.series_line(d["series"], title, color, hover="%{x}: %{y:.3g}<extra></extra>")], lay,
                                    [P.hline(1, "--muted", "dash")] if key_ == "ok" else None)))
    w = df["war"]
    panels.append(P.key(P.chart(
        "War in words",
        "Share of all words that are 'war' (per million), with the two world wars shaded.",
        [P.series_line(w * 1e6, "'war' per million words", "--accent")], {"yaxis": {"title": {"text": "per million words"}}, "showlegend": False},
        [P.vrect(a, b, "--muted@0.18") for a, b in WARS.values()], wide=True)))
    panels.append(P.support(P.table("Words used", "Every word was fetched case-insensitively (e.g. 'Joy', 'joy', 'JOY' together).",
                                    ["Group", "Words"], [["Emotion", ", ".join(have(EMOTION))], ["Everyday nouns (control)", ", ".join(have(CONTROL))],
                                                         ["Self", ", ".join(have(SELF))], ["Group", ", ".join(have(GROUP))], ["Swearing", ", ".join(have(SWEAR))],
                                                         ["OK / all right", ", ".join(have(OK))]])))
    names_t = {"emotion": "Fewer emotion words", "self": "'I' over 'we'", "swear": "More swearing", "ok": "OK over all right", "war": "World-war bumps"}
    panels.append(P.tests_table(names_t, fam, adj, v))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Data:</b> yearly share of all words in Google Books (English, all varieties), case-insensitive, no smoothing.</li>
<li><b>Ratios, not raw shares:</b> the mix of books changes over time (more science, more fiction), so each word group is divided by a comparison group. Emotion and swearing use 20 everyday nouns as a control; 'I' is compared with 'we'.</li>
<li><b>Trends:</b> rank correlation with year on the log ratio. Neighbouring years are alike, so the null shuffles 5-year blocks (10,000 times).</li>
<li><b>Wars:</b> the war-years average vs the 10 years either side, compared with every other window of the same length (placebo windows).</li>
<li><b>Limits:</b> Google Books is a library, not a sample of what people read or say; its make-up shifts over time.</li>
<li>Holm correction across {len(fam)} tests.</li></ul>""", wide=True)))

    # Round 2 C1: word cycles, with Time-Cycles' red-noise test (its own family; kept out of the Holm family above).
    from shared import cycle_claims as CC
    c1 = CC.word_cycles(df, have(EMOTION) + have(CONTROL))
    v_c1 = P.verdict(c1["p"], c1["p"], c1["k"] >= c1["n"] / 4)
    claims.append(P.claim(
        "wo-cycles", "Word fashions come and go in regular cycles",
        f"{P.LEAD[v_c1]}: {c1['k']} of {c1['n']} emotion and everyday words show a cycle of 8–40 years that beats red noise "
        f"(chance alone would give about {0.05 * c1['n']:.0f}). Words drift and swing, but not on a timetable.",
        f"Yearly log share 1900–2022, detrended; peaks must clear the family-wise bar against {CC.N_SUR:,} AR(1) surrogates "
        f"(Time-Cycles' spectral test, vendored); one-sided binomial against 5%, {P.fmt_p(c1['p'])}. Pre-registered (Round 2 C1).",
        v_c1, "Do words cycle?", None, {"kind": "share", "value": c1["k"] / c1["n"] if c1["n"] else None, "label": "words with a cycle"},
        null=P.coin_world(c1["k"], c1["n"], 0.05, "greater", "words with a cycle beating red noise")))
    rows = sorted(c1["rows"].items(), key=lambda kv: -(kv[1]["ratio"] if kv[1]["ratio"] == kv[1]["ratio"] else 0))
    panels.append(P.method(P.table(
        "Do words cycle?",
        "For each word, the strongest 8–40-year peak in its spectrum, as a multiple of the 95% red-noise band; 'Beats the bar' needs the "
        "family-wise bar too (the highest random peak anywhere stays under it 95% of the time).",
        ["Word", "Period (years)", "Peak ÷ band", "Family-wise bar", "Beats the bar"],
        [[w, f"{r['period']:.0f}" if r["period"] == r["period"] else "—", f"{r['ratio']:.2f}" if r["ratio"] == r["ratio"] else "—",
          f"{r['family']:.2f}", "yes" if r["cycle"] else "no"] for w, r in rows[:12]])))

    yes = [n for k, n in (("emotion", "fewer emotion words"), ("self", "more 'I' than 'we'"), ("swear", "more swearing"), ("ok", "'OK' over 'all right'")) if v[k] == "supported"]
    takeaway = ("Books do record shifts in how we write: " + ", ".join(yes) + ". " if yes else "Few popular claims about word trends survive testing. ") + (
        "Both world wars show up clearly in the word 'war'." if v["war"] == "supported" else "")
    holds = [c for c in claims if c["verdict"] == "supported"]
    evidence = f"{len(df.columns)} words across {END - START + 1} years of Google Books; {len(holds)} of {len(claims)} claims hold up after correcting for {len(fam)} tests."
    now = [P.now_item("Emotion words vs everyday nouns", chg(emo), "1900s → 2010s.", {"supported": "high"}.get(v["emotion"], "low")),
           P.now_item("'I' vs 'we'", chg(ind), "1960s → 2010s.", {"supported": "high"}.get(v["self"], "low"))]
    local_html = (f"<p>English books noticed the change of name: 'Rajasthan' passed 'Rajputana' in <b>{cross_rj}</b>. Udaipur turns up "
                  f"{ud_ratio:.1f}× as often in books now as in the 1900s, with its peak year in {ud_peak}.</p><ul>"
                  f"<li><b>Language shifts are real</b> but slow: 'I' has grown against 'we', swearing has multiplied, 'okay' overtook 'all right' in {cross}.</li>"
                  "<li><b>Hindi and Rajasthani aren't covered</b>: Google's Ngram corpora don't include Indian languages, so these are English-language books only.</li></ul>")
    story = P.story("We hear that books are getting less emotional, more self-centred and ruder. What do two centuries of printed words say — and when did 'Rajasthan' enter the world's books?",
                    local_html, f"'Rajasthan' overtook 'Rajputana' in English books in {cross_rj}.")
    return {"title": "Word Weather", "story": story, "question": "What do the words in two centuries of books say about how we've changed?",
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://books.google.com/ngrams'>Google Books Ngram Viewer</a> (English corpus, 1800–2022).",
            "gaps": "The Ngram corpus ends in 2022 and is refreshed only every few years. Books over-represent some genres; results describe printed books, not speech.",
            "panels": panels, "claims": claims, "now": now}
