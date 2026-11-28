"""Dashboard · Orbit Traffic: launches, crowded orbits, falling satellites and passing asteroids.
CelesTrak SATCAT, JPL Small-Body close-approach data, SILSO sunspots (all free, no key)."""
import io
import json

import numpy as np
import pandas as pd

from shared import page as P
from shared import sources as S
from shared import stats as T

ACTIVE = {"+", "P", "B", "S", "X"}
TYPE = {"PAY": "Working or dead satellites", "R/B": "Rocket bodies", "DEB": "Debris", "UNK": "Unknown"}


# ------------------------------------------------------------------ data

def satcat():
    df = pd.read_csv(io.BytesIO(S.get("https://celestrak.org/pub/satcat.csv", "celestrak_satcat.csv", max_age=3 * S.DAY, timeout=300)), low_memory=False)
    df["launch"] = pd.to_datetime(df["LAUNCH_DATE"], errors="coerce")
    df["decay"] = pd.to_datetime(df["DECAY_DATE"], errors="coerce")
    df = df[df["ORBIT_CENTER"].fillna("EA") == "EA"]
    S.log("CelesTrak satellite catalogue", df["launch"].max())
    return df


def close_approaches(start="1990-01-01", end=None, dist="0.05"):
    end = end or (pd.Timestamp.utcnow() + pd.Timedelta(days=60)).strftime("%Y-%m-%d")
    url = f"https://ssd-api.jpl.nasa.gov/cad.api?date-min={start}&date-max={end}&dist-max={dist}&body=Earth"
    d = json.loads(S.get(url, f"jpl_cad_{start}_{dist}.json", max_age=3 * S.DAY, timeout=300))
    df = pd.DataFrame(d["data"], columns=d["fields"])
    df["date"] = pd.to_datetime(df["cd"], format="%Y-%b-%d %H:%M")
    df["dist_ld"] = df["dist"].astype(float) * 389.17  # astronomical units -> lunar distances
    df["h"] = pd.to_numeric(df["h"], errors="coerce")
    past = df[df["date"] <= pd.Timestamp.utcnow().tz_localize(None)]
    S.log("JPL asteroid close approaches", past["date"].max())
    return df


def sunspots():
    raw = S.get("https://www.sidc.be/SILSO/INFO/snytotcsv.php", "silso_yearly.csv", max_age=30 * S.DAY).decode()
    rows = [r.split(";") for r in raw.strip().splitlines()]
    s = pd.Series({int(float(r[0])): float(r[1]) for r in rows})
    S.log("SILSO sunspot number (yearly)", int(s.index.max()))
    return s


# ------------------------------------------------------------------ tests

def growth(counts, years):
    """Average yearly growth (log-linear fit) with a bootstrap interval over years and a permutation p."""
    c = counts.reindex(years).astype(float)
    x, y = np.array(years, float), np.log(c.values)
    slope = np.polyfit(x, y, 1)[0]
    rng = np.random.default_rng(T.seed_for("orbit", "growth"))
    null = [np.polyfit(x, rng.permutation(y), 1)[0] for _ in range(10000)]
    idx = np.arange(len(x))
    boots = []
    for _ in range(4000):
        i = rng.choice(idx, len(idx))
        if len(set(x[i])) > 2:
            boots.append(np.polyfit(x[i], y[i], 1)[0])
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"rate": float(np.exp(slope) - 1), "lo": float(np.exp(lo) - 1), "hi": float(np.exp(hi) - 1),
            "double": float(np.log(2) / slope) if slope > 0 else np.nan, "p": T.emp_p(null, slope, "greater")}


def solar_decay(df, ss, start=1965, min_lag=3, n=10000):
    """Do more satellites and debris fall back in sunspot-heavy years? Yearly decay rate (decays ÷ objects in orbit)
    vs sunspot number. Both series move in slow waves, so the null shifts the sunspot series by random lags
    (circular shift, at least `min_lag` years), keeping its rhythm but breaking any real alignment."""
    last = int(df["decay"].dt.year.max()) - 1
    yrs = np.arange(start, min(last, ss.index.max()) + 1)
    rate = []
    for y in yrs:
        in_orbit = ((df["launch"].dt.year < y) & ((df["decay"].isna()) | (df["decay"].dt.year >= y))).sum()
        dec = (df["decay"].dt.year == y).sum()
        rate.append(dec / in_orbit)
    rate = np.log(np.array(rate))
    rate = rate - np.polyval(np.polyfit(yrs, rate, 2), yrs)     # remove the slow drift (crowding, Starlink)
    sun = ss.reindex(yrs).values
    r = float(np.corrcoef(rate, sun)[0, 1])
    rng = np.random.default_rng(T.seed_for("orbit", "sun"))
    null = [np.corrcoef(rate, np.roll(sun, rng.integers(min_lag, len(sun) - min_lag)))[0, 1] for _ in range(n)]
    return {"r": r, "p": T.emp_p(null, r, "greater"), "years": yrs, "rate": rate, "sun": sun,
            "lo": float(np.percentile(null, 2.5)), "hi": float(np.percentile(null, 97.5))}


def asteroid_trend(ca, hmax, start, end, n=10000):
    d = ca[(ca["h"] <= hmax) & (ca["date"].dt.year.between(start, end))]
    c = d["date"].dt.year.value_counts().reindex(range(start, end + 1), fill_value=0).sort_index()
    rc = pd.Series(c.values).rank().values
    ry = np.arange(len(c), dtype=float)
    r = float(np.corrcoef(rc, ry)[0, 1])
    rng = np.random.default_rng(T.seed_for("orbit", "neo", hmax))
    null = [np.corrcoef(rng.permutation(rc), ry)[0, 1] for _ in range(n)]
    return {"counts": c, "r": r, "p": T.emp_p(null, r, "greater"), "first": float(c.iloc[:5].mean()), "last": float(c.iloc[-5:].mean())}


# ------------------------------------------------------------------ page

def build():
    df = satcat()
    ca = close_approaches()
    ss = sunspots()
    today = pd.Timestamp.utcnow().tz_localize(None).normalize()
    last_full = today.year - 1

    lid = df["OBJECT_ID"].astype(str).str[:8]
    launches = df.assign(lid=lid).dropna(subset=["launch"]).drop_duplicates("lid")
    per_year = launches["launch"].dt.year.value_counts().sort_index()
    sats_year = df[df["OBJECT_TYPE"] == "PAY"]["launch"].dt.year.value_counts().sort_index()
    g_sats = growth(sats_year, list(range(2015, last_full + 1)))
    g_launch = growth(per_year, list(range(2015, last_full + 1)))

    up = df[df["decay"].isna() & df["launch"].notna()]
    n_up = len(up)
    active = up[up["OPS_STATUS_CODE"].isin(ACTIVE) & (up["OBJECT_TYPE"] == "PAY")]
    pieces = int((up["OBJECT_TYPE"] != "PAY").sum())
    junk = n_up - len(active)            # anything not working: debris, rocket bodies, unknowns and dead satellites
    lo_j, hi_j = T.binom_ci(junk, n_up)
    p_junk = T.binom_p(junk, n_up, 0.5, "greater")
    star = int(active["OBJECT_NAME"].astype(str).str.startswith("STARLINK").sum())
    lo_s, hi_s = T.binom_ci(star, len(active))
    p_star = T.binom_p(star, len(active), 0.5, "greater")
    dead = int(((up["OBJECT_TYPE"] == "PAY") & ~up["OPS_STATUS_CODE"].isin(ACTIVE)).sum())

    sd = solar_decay(df, ss)
    big = asteroid_trend(ca, 18.0, 2000, last_full)      # ~1 km+: surveys essentially complete since ~2000
    small = asteroid_trend(ca, 99, 2000, last_full)       # everything: dominated by discovery

    # ---- India: ISRO launches from Sriharikota and Indian satellites
    sri = df[df["LAUNCH_SITE"] == "SRILR"].assign(lid=lid[df["LAUNCH_SITE"] == "SRILR"])
    sri_launch = sri.dropna(subset=["launch"]).drop_duplicates("lid")
    sri_year = sri_launch["launch"].dt.year.value_counts().reindex(range(2000, last_full + 1), fill_value=0).sort_index()
    r_in, p_in = T.block_trend(sri_year.values, block=3, seed=T.seed_for("orbit", "isro"))
    sri_pay = sri[sri["OBJECT_TYPE"] == "PAY"]
    foreign = int((sri_pay["OWNER"] != "IND").sum())
    in_active = active[active["OWNER"] == "IND"]
    fam = {"growth": g_sats["p"], "junk": p_junk, "starlink": p_star, "sun": sd["p"], "neo": big["p"], "isro": p_in}
    adj = P.holm_family(fam)
    v = {"growth": P.verdict(g_sats["p"], adj["growth"], g_sats["lo"] > 0.15),
         "junk": P.verdict(p_junk, adj["junk"], junk / n_up > 0.55),   # 'most' needs a clear majority, not 50.5%
         "starlink": P.verdict(p_star, adj["starlink"], star / len(active) > 0.5),
         "sun": P.verdict(sd["p"], adj["sun"], sd["r"] > 0.3),
         "neo": P.verdict(big["p"], adj["neo"], big["last"] > 1.5 * max(big["first"], 0.5)),
         "isro": P.verdict(p_in, adj["isro"], r_in >= 0.3) if r_in > 0 else "not supported"}
    claims = [
        P.claim("or-growth", "Satellite launches are growing exponentially",
                f"{P.LEAD[v['growth']]}: since 2015 the number of satellites launched has grown about {P.pct(g_sats['rate'])} a year "
                f"(95% range {P.pct(g_sats['lo'])}–{P.pct(g_sats['hi'])}), doubling every {g_sats['double']:.1f} years. Rocket launches grew {P.pct(g_launch['rate'])} a year.",
                f"{int(sats_year.get(last_full, 0)):,} satellites in {last_full} vs {int(sats_year.get(2015, 0)):,} in 2015; log-linear fit, permutation {P.fmt_p(g_sats['p'])}.",
                v["growth"], "Launches per year", None, {"kind": "p", "value": g_sats["p"], "adj": adj["growth"]}),
        P.claim("or-junk", "Most of what's in orbit is junk",
                f"{'About half, not most' if v['junk'] == 'mixed' else P.LEAD[v['junk']]}: {P.pct(junk / n_up, 1)} of tracked objects still in orbit aren't working: "
                f"{pieces:,} debris pieces, spent rocket stages and unknowns plus {dead:,} dead satellites. Starlink's launches keep the split near half.",
                f"{junk:,} of {n_up:,} tracked objects (95% range {P.pct(lo_j)}–{P.pct(hi_j)}); binomial vs half, {P.fmt_p(p_junk)}.",
                v["junk"], "What's up there now", None, {"kind": "share", "value": junk / n_up, "lo": lo_j, "hi": hi_j, "label": "junk share"}),
        P.claim("or-starlink", "Most working satellites are Starlink",
                f"{P.LEAD[v['starlink']]}: {P.pct(star / len(active))} of working satellites belong to SpaceX's Starlink.",
                f"{star:,} of {len(active):,} satellites marked operational (95% range {P.pct(lo_s)}–{P.pct(hi_s)}); {P.fmt_p(p_star)} vs half.",
                v["starlink"], "What's up there now", None, {"kind": "share", "value": star / len(active), "lo": lo_s, "hi": hi_s, "label": "Starlink share"}),
        P.claim("or-sun", "An active Sun brings satellites down faster",
                f"{P.LEAD[v['sun']]}: years with more sunspots see more objects re-enter (correlation {sd['r']:+.2f}; shifted sunspot series give {sd['lo']:+.2f} to {sd['hi']:+.2f}). "
                "A busy Sun heats and swells the upper atmosphere, adding drag.",
                f"Yearly re-entry rate {sd['years'][0]}–{sd['years'][-1]} (trend removed) vs sunspot number; circular-shift permutation {P.fmt_p(sd['p'])}.",
                v["sun"], "The Sun and falling satellites", None, {"kind": "corr", "value": sd["r"]}),   # the shifted-null range isn't a confidence interval
        P.claim("or-neo", "Asteroid near-misses are becoming more common",
                f"{P.LEAD[v['neo']] if v['neo'] != 'supported' else 'Yes'}: recorded close passes have soared ({small['first']:.0f} a year in the early 2000s → {small['last']:.0f}), "
                f"but for big (~1 km+) asteroids, which surveys have tracked fully since about 2000, it's {big['first']:.1f} → {big['last']:.1f} a year. More watching, not more asteroids.",
                f"Passes within 0.05 au (~19 lunar distances); rank trend for big asteroids {big['r']:+.2f}, {P.fmt_p(big['p'])}.",
                v["neo"], "Asteroid close approaches", None, {"kind": "p", "value": big["p"], "adj": adj["neo"]}),
    ]

    claims.append(P.claim("or-isro", "India is launching more rockets every year",
                          f"{('Not proven' if v['isro'] == 'not supported' and r_in > 0 else P.LEAD[v['isro']])}: launches from Sriharikota averaged {sri_year.loc[2000:2009].mean():.1f} a year in the 2000s, "
                          f"{sri_year.loc[2010:2019].mean():.1f} in the 2010s and {sri_year.loc[2020:].mean():.1f} since 2020 (rank trend {r_in:+.2f})"
                          + (" — up over 25 years, but levelled off since 2020 while world launches have soared." if sri_year.loc[2020:].mean() <= sri_year.loc[2010:2019].mean()
                             else " — still rising."),
                          f"Orbital launches from Satish Dhawan Space Centre, 2000–{last_full}; 3-year blocks shuffled, {P.fmt_p(p_in)}.",
                          v["isro"], "India in orbit", None, {"kind": "p", "value": p_in, "adj": adj["isro"]}, tags=["india"]))

    panels = []
    panels.append(P.local(P.chart(
        "India in orbit",
        f"Orbital launches from Sriharikota per year (bars). {foreign} of the {len(sri_pay)} satellites ISRO has launched belonged to other countries — "
        f"India's rockets are also a rideshare service. India now runs {len(in_active)} working satellites, including NavIC, the navigation system phones in Udaipur can use.",
        [P.bars(list(sri_year.index), P.ys(sri_year.values), "Launches from Sriharikota", "--accent", hover="%{x}: %{y}<extra></extra>")],
        {"yaxis": {"title": {"text": "launches"}, "dtick": 2}, "showlegend": False}, wide=True)))
    upcoming = ca[(ca["date"] > today) & (ca["date"] <= today + pd.Timedelta(days=60))].sort_values("dist_ld")
    yr_now = sats_year.get(today.year, 0)
    tiles = [{"value": f"{n_up:,}", "label": f"Tracked objects in orbit now ({len(active):,} working satellites)"},
             {"value": f"{int(yr_now):,}", "label": f"Satellites launched so far in {today.year}"},
             {"value": f"{ss.iloc[-1]:.0f}", "label": f"Sunspot number, {int(ss.index[-1])} (solar cycle 25)"}]
    if len(upcoming):
        u = upcoming.iloc[0]
        tiles.append({"value": f"{u['dist_ld']:.1f} LD", "label": f"Closest asteroid pass in the next 60 days: {u['des']} on {u['date']:%d %b %Y}"})
    panels.append(P.current(P.tiles("Latest readings", f"Catalogue as of {df['launch'].max():%d %b %Y}; LD = distance to the Moon.", tiles, wide=True)))

    yrs = list(range(1957, last_full + 1))
    panels.append(P.key(P.chart(
        "Launches per year",
        f"Satellites placed in orbit each year (bars) and separate rocket launches (line), log scale. Since 2015 satellites have grown ~{P.pct(g_sats['rate'])} a year.",
        [P.bars(yrs, P.ys(sats_year.reindex(yrs, fill_value=0).values), "Satellites launched", "--accent"),
         P.line(yrs, P.ys(per_year.reindex(yrs, fill_value=0).values), "Launches", "--accent-2", width=1.8)],
        {"yaxis": {"type": "log", "title": {"text": "per year (log scale)"}}}, [P.vline(2015, "--muted", "dot")], wide=True)))
    comp = up["OBJECT_TYPE"].map(TYPE).fillna("Unknown").value_counts()
    comp_items = list(comp.items())
    comp_rows = [("Working satellites", len(active)), ("Dead satellites", dead)] + [(k, v_) for k, v_ in comp_items if k != TYPE["PAY"]]
    panels.append(P.key(P.chart(
        "What's up there now",
        f"Every tracked object still in Earth orbit, by kind. Starlink alone is {P.pct(star / len(active))} of working satellites.",
        [P.bars([k for k, _ in comp_rows], P.ys([x for _, x in comp_rows]), "Objects", ["--accent", "--muted", "--accent-2", "--c3", "--c4"][:len(comp_rows)],
                text=[f"{x:,}" for _, x in comp_rows], hover="%{x}: %{y:,}<extra></extra>")],
        {"yaxis": {"title": {"text": "objects"}}, "showlegend": False})))
    panels.append(P.key(P.chart(
        "The Sun and falling satellites",
        "Yearly re-entry rate (decays ÷ objects in orbit, slow trend removed) against the sunspot number. Peaks line up when the Sun is active.",
        [P.line(P.xs(sd["years"]), P.ys(sd["rate"], 3), "Re-entry rate (vs trend)", "--accent"),
         P.line(P.xs(sd["years"]), P.ys(sd["sun"]), "Sunspot number", "--accent-2", axis="y2", dash="dot")],
        {"yaxis": {"title": {"text": "re-entry rate vs trend (log)"}}, "yaxis2": {"title": {"text": "sunspots"}}}, wide=True)))
    bc, sc = big["counts"], small["counts"]
    panels.append(P.key(P.chart(
        "Asteroid close approaches",
        "Passes within 0.05 au (about 19 times the Moon's distance) per year: all known asteroids (bars, left) vs big ones, H ≤ 18 (~1 km+), line, right.",
        [P.bars(P.xs(sc.index), P.ys(sc.values), "All asteroids", "--muted@0.5"),
         P.line(P.xs(bc.index), P.ys(bc.values), "Big asteroids (~1 km+)", "--accent", axis="y2", mode="lines+markers", marker={"size": 5})],
        {"yaxis": {"title": {"text": "all passes"}}, "yaxis2": {"title": {"text": "big passes"}, "rangemode": "tozero"}}, wide=True)))
    own = active["OWNER"].value_counts().head(10)
    panels.append(P.support(P.table("Who owns the working satellites", "Top 10 owners by count of operational satellites (CelesTrak owner codes; US includes SpaceX).",
                                    ["Owner", "Working satellites", "Share"], [[k, f"{x:,}", P.pct(x / len(active), 1)] for k, x in own.items()])))
    if len(upcoming):
        panels.append(P.current(P.table("Upcoming close passes (next 60 days)", "Closest predicted asteroid passes; LD = lunar distance. None is a threat: all are beyond the Moon's orbit unless shown below 1 LD.",
                                        ["Asteroid", "Date", "Distance (LD)", "Size class (H)"],
                                        [[r.des, f"{r.date:%d %b %Y}", f"{r.dist_ld:.1f}", f"{r.h:.1f}"] for r in upcoming.head(8).itertuples()])))

    names_t = {"growth": "Satellite growth since 2015", "junk": "Junk is the majority", "starlink": "Starlink is the majority",
               "sun": "Sunspots vs re-entries", "neo": "Big-asteroid passes rising", "isro": "Indian launches rising"}
    panels.append(P.tests_table(names_t, fam, adj, v))
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Catalogue:</b> CelesTrak SATCAT, every tracked object since Sputnik; a launch is a unique international designator (year-number).</li>
<li><b>Growth:</b> log-linear fit of satellites per year 2015–{last_full}; bootstrap range over years, permutation p (years shuffled).</li>
<li><b>Junk and Starlink:</b> shares of objects still in orbit, with Wilson intervals and a binomial test against one half.</li>
<li><b>Sun:</b> yearly re-entries ÷ objects in orbit, log scale, with a quadratic trend removed (crowding and mega-constellations change the base). Both series move in slow waves, so the null shifts the sunspot series in time by random lags of 3+ years (keeping its rhythm) 10,000 times.</li>
<li><b>Asteroids:</b> JPL close-approach data within 0.05 au. Discoveries of small asteroids exploded with new surveys, so the trend test uses only H ≤ 18 (~1 km and up), essentially all found by 2000; rank trend vs shuffled years.</li>
<li>Holm correction across {len(fam)} tests.</li></ul>""", wide=True)))

    holds = [c for c in claims if c["verdict"] == "supported"]
    takeaway = (f"Orbit is filling fast: satellites launched per year have grown ~{P.pct(g_sats['rate'])} a year since 2015, and Starlink is now {P.pct(star / len(active))} of working satellites. "
                f"About {P.pct(junk / n_up)} of tracked objects are junk or dead. "
                + ("An active Sun does pull more of it down. " if v["sun"] == "supported" else "")
                + ("Asteroid 'near misses' are rising only because we watch more closely." if v["neo"] != "supported" else "Big-asteroid passes are rising."))
    evidence = f"{len(df):,} catalogued objects and {len(ca):,} asteroid passes; {len(holds)} of {len(claims)} claims hold up after correcting for {len(fam)} tests."
    now = [P.now_item("Tracked objects in orbit", f"{n_up:,}", f"{len(active):,} working satellites, {P.pct(star / len(active))} Starlink.", "high"),
           P.now_item(f"Satellites launched in {today.year} so far", f"{int(yr_now):,}", f"{last_full}: {int(sats_year.get(last_full, 0)):,}.", "high")]
    if len(upcoming):
        u = upcoming.iloc[0]
        now.append(P.now_item("Closest asteroid pass, next 60 days", f"{u['dist_ld']:.1f} LD", f"{u['des']} on {u['date']:%d %b %Y}. Routine: dozens pass this close each year.", "low"))
    now.insert(0, P.now_item("Working Indian satellites", f"{len(in_active)}", f"ISRO launched {int(sri_year.iloc[-1])} times from Sriharikota in {last_full}; "
                             f"world total working satellites {len(active):,}.", "high", place="india"))
    local_html = (f"<p>Look up from Fateh Sagar on a clear night and some of the moving dots are Starlink satellites — they are now {P.pct(star / len(active))} of all working satellites. "
                  f"India runs <b>{len(in_active)}</b>, including NavIC, the Indian navigation system many phones use alongside GPS.</p><ul>"
                  f"<li><b>Is India in the space race?</b> ISRO's launch rate rose from {sri_year.loc[2000:2009].mean():.1f} a year in the 2000s to {sri_year.loc[2020:].mean():.1f} since 2020, while satellites worldwide grow ~{P.pct(g_sats['rate'])} a year.</li>"
                  f"<li><b>India as a launch service:</b> {foreign} of {len(sri_pay)} satellites launched from Sriharikota belonged to other countries.</li>"
                  f"<li><b>Asteroid scares:</b> 'near misses' are rising only because telescopes see more; big ones pass about once a year, all safely.</li></ul>")
    story = P.story("Space feels crowded in the headlines: megaconstellations, junk, asteroid near-misses. What is real — and where does India stand?",
                    local_html, f"India runs {len(in_active)} working satellites; Starlink is {P.pct(star / len(active))} of all working satellites.")
    return {"title": "Orbit Traffic", "story": story, "question": "How crowded is space getting, and what really changes the traffic?",
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://celestrak.org/satcat/'>CelesTrak SATCAT</a>; <a href='https://ssd-api.jpl.nasa.gov/doc/cad.html'>JPL close-approach API</a>; "
                       "<a href='https://www.sidc.be/SILSO/'>SILSO sunspots</a>.",
            "gaps": "Launch Library 2's free tier allows only a few requests an hour, so launches are counted from the catalogue. NASA NeoWs needs a key; JPL's API gives the same close-approach data. Untracked debris (under ~10 cm) isn't counted.",
            "panels": panels, "claims": claims, "now": now}
