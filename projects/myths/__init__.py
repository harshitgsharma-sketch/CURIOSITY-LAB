"""Across dashboards · Myth Matrix: do the beliefs people talk about most hold up more, less, or just as often?

Pre-registered in research/PREREGISTRATION.md (idea 1). Phrases and articles are fixed in phrases.py.
Attention = mean of z-scores of log(book frequency) and log(Wikipedia views); truth = Holds up 1, Partly 0.5, Doesn't 0.
"""
import json
import urllib.parse

import numpy as np
import pandas as pd
from scipy import stats as st

from shared import page as P
from shared import sources as S
from shared import stats as T

from .phrases import FOLK, PHRASES, SCIENCE

TRUTH = {"supported": 1.0, "mixed": 0.5, "not supported": 0.0}
WORD = {"supported": "Holds up", "mixed": "Partly holds", "not supported": "Doesn't hold"}


def resolve(titles):
    """Follow Wikipedia redirects (50 titles per request)."""
    out = {t: t for t in titles}
    for i in range(0, len(titles), 50):
        batch = titles[i:i + 50]
        q = urllib.parse.quote("|".join(batch))
        url = f"https://en.wikipedia.org/w/api.php?action=query&titles={q}&redirects=1&format=json&formatversion=2"
        d = json.loads(S.get(url, f"wiki_resolve_{T.seed_for(*batch)}.json", max_age=90 * S.DAY))["query"]
        norm = {n["from"]: n["to"] for n in d.get("normalized", [])}
        red = {r["from"]: r["to"] for r in d.get("redirects", [])}
        missing = {p["title"] for p in d.get("pages", []) if p.get("missing")}
        for t in batch:
            n = norm.get(t, t)
            n = red.get(n, n)
            out[t] = None if n in missing else n
    return out


def attention():
    from projects.hype import data as HD
    from projects.words import ngrams
    rows = {cid: v for cid, v in PHRASES.items() if v}
    phrases = sorted({v[0].lower() for v in rows.values() if v[0]})
    ng = ngrams(phrases)
    books = {p: float(ng[p].loc[2000:2022].mean()) if p in ng and ng[p].loc[2000:2022].sum() > 0 else np.nan for p in phrases}
    titles = sorted({v[1] for v in rows.values() if v[1]})
    res = resolve(titles)
    web = {}
    for t in titles:
        r = res.get(t)
        if not r:
            web[t] = np.nan
            continue
        try:
            s = HD.article(r.replace(" ", "_"))
            web[t] = float(s.loc["2016-01-01":].mean())
        except Exception:
            web[t] = np.nan
    df = pd.DataFrame([{"id": cid, "phrase": v[0], "article": v[1], "resolved": res.get(v[1]) if v[1] else None,
                        "books": books.get(v[0].lower(), np.nan) if v[0] else np.nan, "web": web.get(v[1], np.nan) if v[1] else np.nan}
                       for cid, v in rows.items()]).set_index("id")
    for c in ("books", "web"):
        lg = np.log(df[c])
        df["z_" + c] = (lg - lg.mean()) / lg.std(ddof=1)
    df["attention"] = df[["z_books", "z_web"]].mean(axis=1, skipna=True)
    return df


def build(ctx):
    claims_in = {c["id"]: c for c in ctx["claims"]}
    att = attention()
    df = att.join(pd.DataFrame({cid: {"verdict": c["verdict"], "claim": c["claim"]} for cid, c in claims_in.items()}).T, how="left")
    left_out = sorted(cid for cid, v in PHRASES.items() if v is None)
    untested = df[df["verdict"].isna() | ~df["verdict"].isin(TRUTH.keys())].index.tolist()
    no_measure = df[df["attention"].isna()].index.tolist()
    d = df[df["verdict"].isin(TRUTH.keys()) & df["attention"].notna()].copy()
    d["truth"] = d["verdict"].map(TRUTH)
    sp = T.spearman_perm(d["attention"], d["truth"], n=10000, seed=T.seed_for("myth-h11"))
    r, lo, hi, p = sp["r"], sp["lo"], sp["hi"], sp["p"]
    if p < 0.05:
        v11 = "not supported"
        lead = f"No: the more a belief is talked about, the {'more' if r > 0 else 'less'} often it holds up (ρ = {r:+.2f})."
    elif abs(r) < 0.2 and lo < 0 < hi:
        v11 = "supported"
        lead = f"Yes: how much a belief is talked about tells you almost nothing about whether it holds up (ρ = {r:+.2f})."
    else:
        v11 = "mixed"
        lead = (f"Not clear: more-discussed beliefs held up somewhat {'more' if r > 0 else 'less'} often (ρ = {r:+.2f}), "
                f"but with {len(d)} claims that could be chance ({P.fmt_p(p)}).")
    claims = [P.claim("my-talk", "How much people talk about a belief says nothing about whether it's true", lead,
                      f"{len(d)} tested claims; Spearman ρ between attention and verdict, 95% interval {lo:+.2f} to {hi:+.2f}, "
                      f"permutation {P.fmt_p(p)} (10,000 shuffles).", v11, "The Myth Matrix", None,
                      {"kind": "corr", "value": r, "lo": lo, "hi": hi}, tags=["meta"],
                      null=P.null_world(sp["null"], r, "two", "rank correlation between attention and truth"))]
    # H1.2
    med = d["attention"].median()
    d["corner"] = (d["attention"] > med) & (d["verdict"] == "not supported")
    g = d[d.index.isin(FOLK | SCIENCE)].copy()
    g["folk"] = g.index.isin(FOLK)
    a = int(g[g["folk"]]["corner"].sum()); b = int((~g[g["folk"]]["corner"]).sum())
    c_ = int(g[~g["folk"]]["corner"].sum()); d_ = int((~g[~g["folk"]]["corner"]).sum())
    n_f, n_s = a + b, c_ + d_
    if min(n_f, n_s) < 8:
        v12, p12, odds = "descriptive", np.nan, np.nan
    else:
        odds, p12 = st.fisher_exact([[a, b], [c_, d_]], alternative="greater")
        v12 = "supported" if p12 < 0.05 else "not supported"
    claims.append(P.claim("my-folk", "Cricket and folk beliefs are the popular myths; science claims aren't",
                          (f"{'Yes' if v12 == 'supported' else 'Not clearly'}: " if v12 != "descriptive" else "Too few claims to test: ")
                          + f"{a} of {n_f} cricket and folk beliefs are widely discussed and don't hold, against {c_} of {n_s} science claims.",
                          f"Fisher's exact test, one-sided{', ' + P.fmt_p(p12) if np.isfinite(p12) else ''}; 'widely discussed' = above the median attention.",
                          v12, "The Myth Matrix", None, {"kind": "p", "value": p12, "adj": p12} if np.isfinite(p12) else None, tags=["meta"]))
    # share of popular claims that hold vs quiet ones (descriptive)
    pop_hold = float(d[d["attention"] > med]["truth"].mean())
    quiet_hold = float(d[d["attention"] <= med]["truth"].mean())

    # ---- panels
    jitter = {cid: ((T.seed_for("jit", cid) % 1000) / 1000 - 0.5) * 0.18 for cid in d.index}
    tr = []
    for verdict, col in (("supported", "--good"), ("mixed", "--warn"), ("not supported", "--bad")):
        s = d[d["verdict"] == verdict]
        t_ = P.points(s["attention"].round(3).tolist(), [round(TRUTH[verdict] + jitter[i], 3) for i in s.index], WORD[verdict], col, size=10,
                      hover="%{customdata}<extra></extra>")
        t_["customdata"] = [f"<b>{s.loc[i, 'claim']}</b><br>{WORD[verdict]}<br>Talked about {'more' if s.loc[i, 'attention'] > med else 'less'} than most"
                            for i in s.index]
        tr.append(t_)
    panels = [P.key(P.chart(
        "The Myth Matrix",
        "Each dot is a claim tested on this site. Right = talked about more (books since 2000 and Wikipedia since 2016); up = holds up. "
        "If talk tracked truth, the dots would slope. Hover a dot for the claim.",
        tr, {"xaxis": {"title": "← talked about less · more →", "zeroline": False},
             "yaxis": {"tickvals": [0, 0.5, 1], "ticktext": ["Doesn't hold", "Partly holds", "Holds up"], "range": [-0.25, 1.25]},
             "hovermode": "closest"}, [P.vline(float(med), "--muted", "dot")], wide=True, height=420))]
    top = d.sort_values("attention", ascending=False)
    panels.append(P.support(P.table(
        "Most-discussed beliefs and their verdicts",
        "Ranked by attention. Phrases and articles were chosen before any numbers were seen.",
        ["Claim", "Verdict", "Book phrase", "Wikipedia article", "Attention (z)"],
        [[top.loc[i, "claim"], P.pill(WORD[top.loc[i, "verdict"]], {"supported": "good", "mixed": "warn", "not supported": "bad"}[top.loc[i, "verdict"]]),
          top.loc[i, "phrase"] or "—", top.loc[i, "resolved"] or "—", f"{top.loc[i, 'attention']:+.2f}"] for i in top.index], wide=True)))
    panels.append(P.method(P.note("How attention is measured, and what it isn't", f"""<ul>
<li><b>Attention, not belief.</b> No open data measures how many people believe something, so this page measures how much a belief is
<i>talked about</i>: how often one fixed phrase appears in Google Books (2000–2022) and how often the matching Wikipedia article is read (2016 on).
The two are put on the same scale (z-scores of logs) and averaged.</li>
<li><b>Truth</b> is this site's own verdict: Holds up = 1, Partly holds = ½, Doesn't hold = 0. Claims marked Can't be tested are left out.</li>
<li><b>Fixed in advance.</b> The phrase and article for each claim were written into <code>projects/myths/phrases.py</code> before any attention
number was downloaded. {len(left_out)} claims had no sensible phrase and are left out; {len(no_measure)} had a phrase that returned no data;
{len(untested)} were not tested.</li>
<li><b>Tests.</b> Spearman rank correlation with a 10,000-shuffle permutation p-value and a bootstrap interval; Fisher's exact test for the
folk-vs-science comparison (pre-registered, idea 1).</li></ul>""", wide=True)))
    takeaway = (f"Of the more-discussed beliefs, {P.pct(pop_hold)} hold up; of the less-discussed ones, {P.pct(quiet_hold)} "
                "(counting 'Partly holds' as half). "
                + ("Talk is no guide to truth." if v11 == "supported" else
                   "That gap is not large enough to rule out chance." if v11 == "mixed" else "The link is clear."))
    return {"title": "Myth Matrix", "question": "Do the beliefs people talk about most hold up?", "kind": "cross",
            "story": P.story("Some beliefs are everywhere: the hot hand, the full moon, the nervous nineties. Does being popular make a belief more likely to be true?",
                             "<ul><li>Local beliefs about Udaipur (heat, monsoon, elections) are mostly too rarely discussed in books to measure.</li></ul>",
                             lead),
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway,
            "evidence": f"{len(d)} claims with a verdict and an attention measure.",
            "sources": "<a href='https://books.google.com/ngrams'>Google Books Ngram</a> (English); Wikimedia pageviews; this site's own verdicts.",
            "panels": panels, "claims": claims, "now": []}
