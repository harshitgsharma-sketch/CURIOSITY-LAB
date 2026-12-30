"""Dashboard · Breathe: what really drives Delhi's bad-air days? Hourly PM2.5 at the US Embassy monitor."""
import numpy as np
import pandas as pd

from shared import page as P
from shared import stats as T

from . import data as D
from . import official
import json
from shared import sources as S

CITIES = {"Udaipur": (24.58, 73.71), "Delhi": (28.6, 77.2), "Jaipur": (26.91, 75.79)}


def cams():
    """Modelled hourly PM2.5 (Copernicus CAMS global forecast/analysis via Open-Meteo), Aug 2022 to a few days ahead.
    Same model everywhere, so cities compare fairly; it misses very local sources such as fireworks."""
    end = (pd.Timestamp.utcnow() + pd.Timedelta(days=4)).strftime("%Y-%m-%d")
    lat = ",".join(str(a) for a, _ in CITIES.values()); lon = ",".join(str(b) for _, b in CITIES.values())
    url = (f"https://air-quality-api.open-meteo.com/v1/air-quality?latitude={lat}&longitude={lon}&hourly=pm2_5"
           f"&start_date=2022-08-04&end_date={end}&timezone=Asia%2FKolkata")
    data = json.loads(S.get(url, "openmeteo_cams_pm25.json", max_age=0.5 * S.DAY, timeout=300))
    out = {}
    for name, d in zip(CITIES, data if isinstance(data, list) else [data]):
        out[name] = pd.Series(d["hourly"]["pm2_5"], index=pd.to_datetime(d["hourly"]["time"]), dtype=float).dropna()
    S.log("CAMS modelled PM2.5 (Open-Meteo)", pd.Timestamp.utcnow().tz_localize(None))
    return out

DIWALI = ["2017-10-19", "2018-11-07", "2019-10-27", "2020-11-14", "2021-11-04", "2022-10-24", "2023-11-12", "2024-10-31", "2025-10-20"]
WHO_DAY = 15      # WHO 2021 guideline, 24-hour mean (µg/m³)
INDIA_DAY = 60    # India's national 24-hour standard
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def window_mean(s, start):
    """Mean of the 24 hours from 6 pm on `start` (Diwali night into the next day); needs 18+ hourly readings."""
    w = s[(s.index >= start + pd.Timedelta(hours=18)) & (s.index < start + pd.Timedelta(hours=42))]
    return w.mean() if len(w) >= 18 else np.nan


def night_effect(s, days):
    rows = []
    for d in days:
        d = pd.Timestamp(d)
        on = window_mean(s, d)
        ref = [window_mean(s, d + pd.Timedelta(days=k)) for k in list(range(-10, -3)) + list(range(4, 11))]
        ref = [x for x in ref if np.isfinite(x)]
        if np.isfinite(on) and len(ref) >= 6:
            rows.append({"date": d, "on": on, "ref": float(np.mean(ref)), "lr": float(np.log(on / np.mean(ref)))})
    return pd.DataFrame(rows)


def build():
    s = D.load()
    daily = s.resample("D").agg(["mean", "size"])
    daily = daily[daily["size"] >= 18]["mean"]
    full_years = [y for y in range(2017, s.index.max().year) if daily[daily.index.year == y].size >= 250]

    # 1. Diwali
    dw = night_effect(s, DIWALI)
    k_dw = int((dw["lr"] > 0).sum())
    p_dw = T.binom_p(k_dw, len(dw), alternative="greater")
    rng = np.random.default_rng(T.seed_for("breathe", "placebo"))
    pool = [d for d in daily.index if d.month in (10, 11) and all(abs((d - pd.Timestamp(x)).days) > 12 for x in DIWALI)]
    plc = night_effect(s, list(rng.choice(pool, 60, replace=False)))
    # 2. November is the worst month
    mon = daily[daily.index.year.isin(full_years)].groupby([lambda d: d.year, lambda d: d.month]).mean().unstack()
    top = mon.idxmax(axis=1)
    k_nov = int((top == 11).sum())
    p_nov = T.binom_p(k_nov, len(top), 1 / 12, "greater")
    # 3. improving over the years (annual means of complete years; nulls shuffle years)
    ann = daily[daily.index.year.isin(full_years)].groupby(daily[daily.index.year.isin(full_years)].index.year).mean()
    r_tr, p_tr = T.block_trend(ann.values, block=1, seed=T.seed_for("breathe", "trend"))
    slope = np.polyfit(ann.index.values, ann.values, 1)[0]
    # 4. weekends cleaner
    d2 = daily[daily.index >= daily.index[daily.index.dayofweek == 0][0]]
    wk = pd.DataFrame({"v": d2.values, "week": ((d2.index - d2.index[0]).days // 7), "dow": d2.index.dayofweek})
    full = wk.groupby("week")["dow"].transform("nunique") == 7
    g = wk[full]
    ratio = g[g["dow"] >= 5].groupby("week")["v"].mean() / g[g["dow"] < 5].groupby("week")["v"].mean() - 1
    k_we = int((ratio < 0).sum())
    p_we = T.binom_p(k_we, len(ratio), alternative="greater")
    # 5. worst at night: hour of each day's peak (winter days)
    win = s[s.index.month.isin([11, 12, 1])]
    peak_hours = win.groupby(win.index.date).apply(lambda x: x.idxmax().hour if len(x) >= 18 else np.nan).dropna()
    R, mu, p_hr = T.rayleigh(2 * np.pi * peak_hours.values / 24)
    night = float(((peak_hours >= 20) | (peak_hours < 8)).mean())
    hour_prof = win.groupby(win.index.hour).mean()
    # 6. lockdown (one event: descriptive)
    lock = {y: daily[(daily.index >= f"{y}-03-25") & (daily.index <= f"{y}-05-31")].mean() for y in full_years}
    lock_rank = sorted(lock, key=lock.get).index(2020) + 1 if 2020 in lock else None

    # ---- Udaipur (modelled) vs Delhi, and how good the model is where we can check it
    cm = cams()
    now_ts = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None).normalize()
    cd = {k: x.resample("D").mean() for k, x in cm.items()}
    past = {k: x[x.index < now_ts] for k, x in cd.items()}
    pair = pd.concat([past["Udaipur"], past["Delhi"]], axis=1, keys=["u", "d"]).dropna()
    k_clean = int((pair["u"] < pair["d"]).sum())
    p_clean = T.binom_p(k_clean, len(pair), alternative="greater")
    ratio_ud = float((pair["u"] / pair["d"]).median())
    val = pd.concat([daily, past["Delhi"]], axis=1, keys=["meas", "model"]).dropna()
    r_val = float(np.corrcoef(np.log(val["meas"]), np.log(val["model"]))[0, 1])
    bias = float((val["model"] / val["meas"]).median())
    ud_past = past["Udaipur"]
    ud_who = float((ud_past > WHO_DAY).mean())
    ud_india = float((ud_past > INDIA_DAY).mean())
    ud_month = ud_past.groupby(ud_past.index.month).median()
    fc = cd["Udaipur"][cd["Udaipur"].index >= now_ts].head(4)
    fam = {"diwali": p_dw, "november": p_nov, "trend": p_tr, "weekend": p_we, "night": p_hr, "ud-clean": p_clean}
    adj = P.holm_family(fam)
    v = {"diwali": P.verdict(p_dw, adj["diwali"], np.exp(dw["lr"].median()) > 1.2),
         "november": P.verdict(p_nov, adj["november"], k_nov >= len(top) / 2),
         "trend": P.verdict(p_tr, adj["trend"], slope < -3) if r_tr < 0 else "not supported",
         "weekend": P.verdict(p_we, adj["weekend"], ratio.median() <= -0.05),
         "night": P.verdict(p_hr, adj["night"], night >= 0.7),
         "ud-clean": P.verdict(p_clean, adj["ud-clean"], ratio_ud <= 0.7)}
    yrs = f"{full_years[0]}–{full_years[-1]}"
    claims = [
        P.claim("br-diwali", "Diwali fireworks make Delhi's air much worse",
                f"{P.LEAD[v['diwali']]}: the 24 hours from Diwali evening average ×{np.exp(dw['lr'].median()):.1f} the PM2.5 of the same hours in the weeks around it "
                f"(median); random October–November evenings show ×{np.exp(plc['lr'].median()):.2f}.",
                f"Worse in {k_dw} of {len(dw)} Diwalis ({P.fmt_p(p_dw)}); compared with days 4–10 either side, which also share the season's stubble smoke and cold.",
                v["diwali"], "Diwali night", None, {"kind": "p", "value": p_dw, "adj": adj["diwali"]}),
        P.claim("br-november", "November is Delhi's worst month for air",
                f"{P.LEAD[v['november']]}: November had the highest average PM2.5 in {k_nov} of {len(top)} full years; the usual runner-up is "
                f"{MONTHS[int(top[top != 11].mode()[0]) - 1] if (top != 11).any() else 'none'}.",
                f"Against a 1-in-12 chance each year ({P.fmt_p(p_nov)}). Stubble burning, Diwali and winter inversions all overlap in November, so the cause can't be split here.",
                v["november"], "The year in Delhi's air", None, {"kind": "p", "value": p_nov, "adj": adj["november"]}),
        P.claim("br-trend", "Delhi's air is getting cleaner",
                f"{'Not proven' if v['trend'] == 'not supported' and slope < 0 else P.LEAD[v['trend']]}: yearly average PM2.5 {'fell' if slope < 0 else 'rose'} by about {abs(slope):.1f} µg/m³ a year over {yrs} "
                f"(rank trend {r_tr:+.2f}) — still {ann.iloc[-1] / WHO_DAY:.0f}× the WHO 24-hour guideline.",
                f"{len(ann)} complete years at one monitor; years shuffled, {P.fmt_p(p_tr)}. Few years: weather swings one year to the next can hide or fake a trend.",
                v["trend"], "Year by year", None, {"kind": "p", "value": p_tr, "adj": adj["trend"]}),
        P.claim("br-weekend", "Weekends are cleaner (less traffic)",
                f"{P.LEAD[v['weekend']]}: weekend days average {ratio.median():+.0%} against weekdays in a typical week.",
                f"Weekend lower in {k_we} of {len(ratio)} complete weeks ({P.fmt_p(p_we)}).", v["weekend"], "Weekdays and weekends", None,
                {"kind": "p", "value": p_we, "adj": adj["weekend"]}),
        P.claim("br-night", "Winter air is worst at night and early morning",
                f"{P.LEAD[v['night']]}: on {P.pct(night)} of winter days the worst hour falls between 8 pm and 8 am; on average it peaks around {int(mu / (2 * np.pi) * 24) % 24}:00.",
                f"{len(peak_hours):,} November–January days; Rayleigh test on the hour of the daily peak, {P.fmt_p(p_hr)}.",
                v["night"], "Hour by hour in winter", None, {"kind": "p", "value": p_hr, "adj": adj["night"]}),
        P.claim("br-lockdown", "The 2020 lockdown cleaned Delhi's air",
                (f"Can't be tested as a pattern (one lockdown): late March–May 2020 averaged {lock[2020]:.0f} µg/m³, the {['', 'lowest', '2nd lowest', '3rd lowest'][lock_rank] if lock_rank and lock_rank <= 3 else f'#{lock_rank} lowest'} "
                 f"of {len(lock)} years at that time of year." if lock_rank else "Can't be tested: 2020 data missing."),
                "A single event can't be separated from that spring's weather.", "descriptive", "Year by year", None),
    ]

    claims += [
        P.claim("br-ud-clean", "Udaipur's air is far cleaner than Delhi's",
                f"{P.LEAD[v['ud-clean']]}: on a typical day Udaipur's modelled PM2.5 is {P.pct(ratio_ud)} of Delhi's, and lower on {P.pct(k_clean / len(pair))} of days — "
                f"but it still tops the WHO guideline on {P.pct(ud_who)} of days.",
                f"{len(pair):,} days since Aug 2022, CAMS model for both cities (same method, fair comparison); one-sided {P.fmt_p(p_clean)}. "
                f"Checked against Delhi's real monitor: correlation {r_val:.2f}, model reads ×{bias:.2f} the measured level.",
                v["ud-clean"], "Udaipur and Delhi, side by side", None, {"kind": "p", "value": p_clean, "adj": adj["ud-clean"]}, tags=["udaipur"]),
        P.claim("br-ud-diwali", "Diwali smoke is a Delhi problem, not Udaipur's",
                "Can't be tested here: Udaipur has no long public monitor record in a scriptable source, and the air-quality model leaves out fireworks.",
                "Would need CPCB's Udaipur station data (blocked for scripts) or the OpenAQ API (needs a key).", "descriptive", "Udaipur and Delhi, side by side", None, tags=["udaipur"]),
    ]

    panels = []
    roll = lambda x: x.rolling(14, min_periods=7).median()
    panels.append(P.local(P.chart(
        "Udaipur and Delhi, side by side",
        f"Daily PM2.5 from the CAMS air-quality model (14-day median), the same model for both cities. Dotted: WHO 24-hour guideline ({WHO_DAY}). "
        f"Where we can check it (Delhi's US Embassy monitor) the model tracks real readings (correlation {r_val:.2f}) but reads about ×{bias:.2f} the measured level.",
        [P.series_line(roll(past["Delhi"]), "Delhi (model)", "--accent-2"), P.series_line(roll(ud_past), "Udaipur (model)", "--accent")],
        {"yaxis": {"title": {"text": "PM2.5 µg/m³"}, "rangemode": "tozero"}}, [P.hline(WHO_DAY, "--muted", "dot"), P.hline(INDIA_DAY, "--muted", "dash")], wide=True)))
    panels.append(P.local(P.chart(
        "Udaipur's year in air",
        "Median modelled PM2.5 by month in Udaipur. Winter is worst here too, at a fraction of Delhi's level.",
        [P.bars(MONTHS, P.ys(ud_month.reindex(range(1, 13)).values, 1), "Udaipur", "--accent", hover="%{x}: %{y:.0f} µg/m³<extra></extra>")],
        {"yaxis": {"title": {"text": "PM2.5 µg/m³"}}, "showlegend": False}, [P.hline(WHO_DAY, "--muted", "dot")])))
    if len(fc):
        panels.append(P.local(P.table("Udaipur air: the next few days (forecast)", "CAMS model forecast, daily average PM2.5. A model estimate: treat it as a guide, not a measurement.",
                                      ["Day", "PM2.5 µg/m³", "vs WHO guideline"],
                                      [[d.strftime("%a %d %b"), f"{x:.0f}", P.pill(f"{x / WHO_DAY:.1f}×", "warn" if x > INDIA_DAY else "none")] for d, x in fc.items()])))
    last = daily.index.max()
    last7 = daily[daily.index > last - pd.Timedelta(days=7)]
    same = daily[(daily.index.dayofyear.isin(last7.index.dayofyear)) & (daily.index.year < last.year)]
    yr_days = daily[daily.index.year == last.year]
    tiles = [{"value": f"{daily.iloc[-1]:.0f}", "label": f"PM2.5 (µg/m³), 24-hour mean, {last:%d %b %Y} — WHO guideline {WHO_DAY}"},
             {"value": f"{last7.mean():.0f}", "label": f"Last 7 days average (same week in past years: {same.mean():.0f})"},
             {"value": P.pct((yr_days > INDIA_DAY).mean()), "label": f"Days in {last.year} above India's own 24-hour standard ({INDIA_DAY})"}]
    panels.append(P.current(P.tiles("Latest readings", "US Embassy monitor, New Delhi (via OpenAQ). One location: other parts of the city can differ.", tiles, wide=True)))
    panels.append(P.key(P.chart(
        "Diwali night",
        "PM2.5 in the 24 hours from Diwali evening (orange) vs the average of the same hours on days 4–10 before and after (grey).",
        [P.bars([d.strftime("%Y") for d in dw["date"]], P.ys(dw["ref"].values, 1), "Weeks around Diwali", "--muted@0.6"),
         P.bars([d.strftime("%Y") for d in dw["date"]], P.ys(dw["on"].values, 1), "Diwali night + next day", "--accent-2")],
        {"yaxis": {"title": {"text": "PM2.5 µg/m³"}}}, [P.hline(INDIA_DAY, "--muted", "dash")])))
    clim = daily.groupby(daily.index.dayofyear).median().rolling(7, center=True, min_periods=1).median()
    panels.append(P.key(P.chart(
        "The year in Delhi's air",
        f"Median daily PM2.5 by day of the year across {yrs} (7-day smoothing, for display only). Dashed: India's 24-hour standard ({INDIA_DAY}); dotted: WHO ({WHO_DAY}).",
        [P.line(P.ys(clim.index.values), P.ys(clim.values, 1), "Typical day", "--accent", fill="tozeroy")],
        {"xaxis": {"tickvals": [pd.Timestamp(2021, m, 1).dayofyear for m in range(1, 13)], "ticktext": MONTHS}, "yaxis": {"title": {"text": "PM2.5 µg/m³"}}, "showlegend": False},
        [P.hline(INDIA_DAY, "--muted", "dash"), P.hline(WHO_DAY, "--muted", "dot")], wide=True)))
    panels.append(P.key(P.chart(
        "Year by year",
        "Average PM2.5 in each complete year at this monitor, and the late-March–May average (the 2020 lockdown period) for comparison.",
        [P.bars(list(ann.index), P.ys(ann.values, 1), "Year average", "--accent"),
         P.line(list(lock), P.ys(list(lock.values()), 1), "Late March–May", "--accent-2", mode="lines+markers", marker={"size": 6})],
        {"yaxis": {"title": {"text": "PM2.5 µg/m³"}}}, [P.hline(WHO_DAY, "--muted", "dot")])))
    dow = daily.groupby(daily.index.dayofweek).mean() / daily.mean() - 1
    panels.append(P.key(P.chart(
        "Weekdays and weekends", "Average PM2.5 by day of the week relative to the overall average.",
        [P.bars(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], P.ys(dow.values), "vs average", ["--accent"] * 5 + ["--accent-2"] * 2, hover="%{x}: %{y:+.1%}<extra></extra>")],
        {"yaxis": {"tickformat": "+.0%"}, "showlegend": False}, [P.hline(0, "--line", "solid")])))
    panels.append(P.key(P.chart(
        "Hour by hour in winter", "Average PM2.5 by local hour, November–January. Cold, still nights trap smoke near the ground.",
        [P.bars(list(range(24)), P.ys(hour_prof.values, 1), "Average", ["--accent-2" if (h >= 20 or h < 8) else "--accent" for h in range(24)])],
        {"xaxis": {"dtick": 2, "title": {"text": "hour (IST)"}}, "yaxis": {"title": {"text": "PM2.5 µg/m³"}}, "showlegend": False})))
    names_t = {"diwali": "Diwali night", "november": "November worst month", "trend": "Improving trend", "weekend": "Cleaner weekends", "night": "Night-time peaks",
               "ud-clean": "Udaipur cleaner than Delhi"}
    panels.append(P.tests_table(names_t, fam, adj, v))
    off_claims, off_panels, off_notes = official.run(daily, past["Udaipur"])     # pre-registered K1/K3; empty without keys
    claims += off_claims
    panels += off_panels
    panels.append(P.method(P.note("How each claim was tested", f"""<ul>
<li><b>Data:</b> hourly PM2.5 at the US Embassy monitor in Chanakyapuri, New Delhi, from the OpenAQ archive. Daily means need 18+ hours of data; negative and impossible values are dropped.</li>
<li><b>Diwali:</b> the 24 hours from 6 pm on Diwali vs the same hours on days 4–10 before and after (the season itself is getting worse through Oct–Nov, and a symmetric window cancels a steady rise). One-sided sign test; 60 random Oct–Nov evenings as a placebo.</li>
<li><b>November:</b> which month had the highest mean in each complete year, against a 1-in-12 chance.</li>
<li><b>Trend:</b> rank correlation of yearly means with year, years shuffled. Only {len(ann)} years, so weather can dominate.</li>
<li><b>Weekends:</b> one ratio per complete week. <b>Night:</b> hour of each winter day's worst reading, Rayleigh test on the clock.</li>
<li>Holm correction across {len(fam)} tests.</li>{"".join(off_notes)}</ul>""", wide=True)))

    holds = [c for c in claims if c["verdict"] == "supported"]
    takeaway = (f"Season and time of day drive Delhi's air most: "
                + (f"November is the worst month in {k_nov} of {len(top)} years, " if v["november"] in ("supported", "mixed") else "")
                + (f"winter pollution peaks at night, " if v["night"] == "supported" else "")
                + (f"and Diwali night adds a sharp ×{np.exp(dw['lr'].median()):.1f} spike. " if v["diwali"] == "supported" else "and Diwali's spike is smaller than its reputation. ")
                + ("Weekends are no cleaner. " if v["weekend"] == "not supported" else "")
                + f"The yearly average is still about {ann.iloc[-1] / WHO_DAY:.0f}× the WHO guideline.")
    evidence = f"{len(s):,} hourly readings, {s.index.min():%b %Y}–{s.index.max():%b %Y}; {len(holds)} of {len(claims)} claims hold up after correcting for {len(fam)} tests."
    ud_today = cd["Udaipur"].get(now_ts, np.nan)
    ud_tom = cd["Udaipur"].get(now_ts + pd.Timedelta(days=1), np.nan)
    now_local = [P.now_item("Udaipur air today (model)", f"{ud_today:.0f} µg/m³" if np.isfinite(ud_today) else "–",
                            (f"Tomorrow's forecast {ud_tom:.0f}. " if np.isfinite(ud_tom) else "") + f"WHO guideline {WHO_DAY}; Delhi typically ×{1 / ratio_ud:.1f} higher.",
                            "medium", place="udaipur")]
    now = now_local + [P.now_item("Delhi PM2.5, latest day", f"{daily.iloc[-1]:.0f} µg/m³", f"{last:%d %b %Y}; WHO guideline {WHO_DAY}, India standard {INDIA_DAY}.", "high", "India"),
           P.now_item("Delhi PM2.5, last 7 days", f"{last7.mean():.0f} µg/m³", f"Same week in past years: {same.mean():.0f}.", "medium", "India")]
    now = [dict(n, place=n.get("place") or "india") for n in now]
    local_html = (f"<p>Udaipur breathes far easier than Delhi: on a typical day its fine-dust level is about <b>{P.pct(ratio_ud)}</b> of Delhi's "
                  f"(model estimate). It is not clean, though: it tops the WHO guideline on {P.pct(ud_who)} of days and India's own looser standard on {P.pct(ud_india)}.</p><ul>"
                  f"<li><b>When to be careful:</b> {MONTHS[int(ud_month.idxmax()) - 1]} is Udaipur's worst month and winter nights are worst of all — the same pattern that is far stronger in Delhi.</li>"
                  f"<li><b>Travelling to Delhi in November?</b> Expect air several times worse than home; Diwali night adds a further ×{np.exp(dw['lr'].median()):.1f} there.</li>"
                  f"<li><b>Udaipur's Diwali smoke</b> can't be measured from public scriptable data yet, so we don't guess.</li></ul>")
    story = P.story("Udaipur's lakes and Aravalli hills feel a world away from Delhi's smog. Are they — and do Diwali and winter hit us too?", local_html,
                    f"Udaipur's air is about {P.pct(ratio_ud)} of Delhi's on a typical day, but above WHO's guideline on {P.pct(ud_who)} of days.")
    return {"title": "Breathe", "story": story, "question": "How clean is Udaipur's air, and what really drives North India's bad-air days?",
            "status": P.status_of(claims), "headline": P.summary_html(claims), "takeaway": takeaway, "evidence": evidence,
            "sources": "<a href='https://openaq.org/'>OpenAQ</a> public data archive (US Embassy New Delhi monitor, hourly PM2.5); <a href='https://open-meteo.com/en/docs/air-quality-api'>CAMS air-quality model via Open-Meteo</a> (Udaipur, Delhi, Jaipur).",
            "gaps": "Udaipur figures come from the CAMS air-quality model, not a monitor (CPCB's Udaipur station data aren't available to scripts). Delhi: one monitor only: OpenAQ's API (needed to find CPCB stations) now requires a key, and CPCB's portal blocks scripts. Stubble burning can't be separated from winter weather without fire counts (NASA FIRMS needs a key). Diwali dates are entered by hand.",
            "panels": panels, "claims": claims, "now": now}
