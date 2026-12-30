"""Monsoon to Plate with the official feeds (pre-registered K4). Runs only when DATA_GOV_IN_KEY is set; otherwise
returns nothing and the page keeps ERA5 and WFP."""
import numpy as np
import pandas as pd

from shared import official as O
from shared import page as P

UDAIPUR_SUBDIV = "East Rajasthan"


def panels(ud_mm, rj_mm, food, corr_test):
    """-> (panels, now items, method lines). Empty when there is no key or the feed fails."""
    out, now, notes = [], [], []
    imd = O.imd_monsoon()
    if imd is not None and UDAIPUR_SUBDIV in imd:
        er = imd[UDAIPUR_SUBDIV]
        local = pd.concat([er, (ud_mm + rj_mm) / 2], axis=1, keys=["imd", "era5"]).dropna()
        r = float(np.corrcoef(local["imd"], local["era5"])[0, 1]) if len(local) >= 10 else np.nan
        ok = np.isfinite(r) and r >= 0.7
        dep = (imd / imd.loc[1971:2000].mean() - 1).mean(axis=1)            # IMD all-India: mean sub-division departure
        t = corr_test(dep, food, "imd-food")
        out.append(P.local(P.chart(
            "Official check: IMD's East Rajasthan rain vs our estimate",
            f"June–September rain each year: IMD's East Rajasthan sub-division (official) and the ERA5 average of Udaipur and ten Rajasthan points "
            f"(our stand-in). Correlation {r:+.2f} over {len(local)} years — "
            + ("good enough to stand in, as pre-registered (r ≥ 0.7)." if ok else "below the pre-registered bar (r ≥ 0.7), so read the Rajasthan rain results with caution."),
            [P.line(list(local.index), P.ys(local["imd"].values, 0), "IMD East Rajasthan", "--accent"),
             P.line(list(local.index), P.ys(local["era5"].values, 0), "ERA5 stand-in", "--accent-2")],
            {"yaxis": {"title": {"text": "mm, June–September"}}}, wide=True)))
        if t["n"] >= 8:
            notes.append(f"<li><b>Official rain re-run (pre-registered K4):</b> with IMD's all-India departure instead of ERA5, rain vs next year's staple prices "
                         f"gives {t['r']:+.2f} ({t['lo']:+.2f} to {t['hi']:+.2f}) over {t['n']} years, one-sided {P.fmt_p(t['p'])}. "
                         "Shown for comparison; it does not replace the headline test.</li>")
    mandi = O.mandi_rajasthan()
    if mandi is not None and len(mandi):
        last = mandi["date"].max()
        day = mandi[mandi["date"] == last]
        ud = day[day["district"].astype(str).str.contains("Udaipur", case=False)]
        use = ud if len(ud) else day
        tab = (use.groupby("commodity")["modal"].median().sort_values(ascending=False).head(15) / 100)   # Rs/quintal -> Rs/kg
        out.append(P.local(P.table(
            f"Mandi prices, {'Udaipur' if len(ud) else 'Rajasthan'}, {last:%d %b %Y}",
            "Agmarknet wholesale modal prices (official, via data.gov.in), median across reporting mandis, converted to ₹ per kg. "
            "Wholesale, so shop prices are higher. A weekly log of these prices starts with the first keyed build.",
            ["Commodity", "₹ per kg (wholesale)"], [[c, f"{x:.1f}"] for c, x in tab.items()])))
        if "Onion" in tab:
            now.append(P.now_item(f"Onions, {'Udaipur' if len(ud) else 'Rajasthan'} mandis", f"₹{tab['Onion']:.0f}/kg",
                                  f"Wholesale modal price, {last:%d %b} (Agmarknet).", "high", place="udaipur" if len(ud) else "rajasthan"))
    note = O.status_note()
    if note:
        notes.append(f"<li>{note}</li>")
    return out, now, notes
