"""The monsoon chain (research/PREREGISTRATION.md, Round 2 M): rain → food prices → rural demand → sector returns → elections.
Links this repo has data for are tested or reused; the rest are marked plug-in points for the owner's other repositories.

PLUG-IN POINTS (fill in when the data exist; neither repository has these series yet, checked 2026-12-30):
  M3 food prices → rural demand: Automobiles repo, monthly two-wheeler and tractor sales (e.g. SIAM / FADA / TMA) as a
     yearly series by food year (Oct–Sep). Put a loader in `rural_demand()` returning a pd.Series by food-year label.
  M5 rural demand → sector returns: Asset-Classes repo, yearly returns of rural-facing NSE indices (Nifty FMCG, Nifty Auto)
     relative to the Nifty 50. Put a loader in `sector_returns()` returning a pd.Series by food-year label.
Each, once present, gets the same test as M2: Spearman, one-sided in the stated direction, years shuffled, joining the
chain's Holm family. Pre-register the direction and pass rule before running it."""
import numpy as np
import pandas as pd
from scipy import stats as st

from shared import page as P
from shared import stats as T


def rural_demand():
    """M3 plug-in (Automobiles). Returns None until a loader is written."""
    return None


def sector_returns():
    """M5 plug-in (Asset-Classes). Returns None until a loader is written."""
    return None


def food_before_poll():
    """All-India real staple-price change over the food year ending before each Lok Sabha poll (label = poll year)."""
    from projects import monsoon as MO
    idx, _ = MO.prices()
    real = MO.deflate(idx, MO.cpi_log())
    fy = MO.food_year_change(real, MO.STAPLES)
    return pd.Series({int(y) + 2: float(v) for y, v in fy.items()})


def m2_test(g, food, n=10000):
    """Spearman of food-price change vs state re-election rate, with whole elections shuffled (all states in an election share x)."""
    d = g[g["Year"].isin(food.index)].copy()
    d["x"] = d["Year"].map(food)
    elections = sorted(d["Year"].unique())
    out = {"elections": elections, "n": len(d)}
    if len(elections) <= 4:
        return dict(out, p=np.nan, rho=np.nan)
    rho = float(st.spearmanr(d["x"], d["mean"])[0])
    rng = np.random.default_rng(T.seed_for("chain", "M2"))
    xs = food.loc[elections].values
    null = np.empty(n)
    for i in range(n):
        m = dict(zip(elections, rng.permutation(xs)))
        null[i] = st.spearmanr(d["Year"].map(m), d["mean"])[0]
    return dict(out, rho=rho, p=T.emp_p(null, rho, "less"))


def chain(claims, g):
    """Returns (claim, panel). claims: every claim built so far (Monsoon's mo-food is among them); g: Connections' C1 table."""
    by = {c["id"]: c for c in claims}
    food = food_before_poll()
    m2 = m2_test(g, food)
    word = lambda cid: P.VERDICT_WORD.get(by[cid]["verdict"], by[cid]["verdict"]) if cid in by else "—"
    m2_word = ("Can't be tested" if not np.isfinite(m2["p"]) else
               P.VERDICT_WORD.get(P.verdict(m2["p"], m2["p"], m2["rho"] <= -0.3), ""))
    rows = [
        ["1. Rain → food prices", "Monsoon to Plate (reused)", word("mo-food"), "All-India staples, prices relative to CPI"],
        ["1b. Rain → food prices, Rajasthan", "Monsoon to Plate (reused)", word("mo-rj-food"), "WFP's Rajasthan markets"],
        ["2. Food prices → elections", "Tested here (M2)", m2_word,
         f"{len(m2['elections'])} Lok Sabha elections have food-price data ({', '.join(map(str, m2['elections']))}); the rule needs more than 4"],
        ["3. Food prices → rural demand", "Plug-in: Automobiles", "Waiting for data", "Two-wheeler and tractor sales by food year"],
        ["4. Rain → elections (direct)", "Connections (reused)", word("cx-monsoon-vote"), "Dry pre-election monsoon vs sitting MPs' re-election"],
        ["5. Rural demand → sector returns", "Plug-in: Asset-Classes", "Waiting for data", "Nifty FMCG and Auto vs Nifty 50"],
    ]
    panel = P.support(P.table(
        "The monsoon chain: rain → food → demand → markets → votes",
        "Each link of the story people tell about a bad monsoon, with the test that settles it here. Links marked 'plug-in' need data "
        "from the owner's Automobiles and Asset-Classes projects. Pre-registered as Round 2 M.",
        ["Link", "Where", "Verdict", "Data"], rows, wide=True))
    held = [c for c in ("mo-food", "cx-monsoon-vote") if by.get(c, {}).get("verdict") == "supported"]
    claim = P.claim(
        "cx-chain", "A bad monsoon ripples from food prices through to the ballot box",
        f"Can't be tested as a whole yet: of the two links tested on their own, {len(held)} hold{'s' if len(held) == 1 else ''} up "
        f"(rain → all-India food prices: {word('mo-food')}; rain → votes: {word('cx-monsoon-vote')}). Food prices → votes has only "
        f"{len(m2['elections'])} elections with price data, and rural demand and markets need data not yet joined.",
        "Each link keeps its own page's verdict; the chain as a whole has no pre-registered pass rule, so it stays descriptive. "
        "Pre-registered as Round 2 M.",
        "descriptive", "The monsoon chain: rain → food → demand → markets → votes", tags=["udaipur"])
    return claim, panel, m2
