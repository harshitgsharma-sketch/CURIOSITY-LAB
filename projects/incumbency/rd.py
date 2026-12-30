"""Close-election regression discontinuity (pre-registered R1): does barely winning a seat make a party more or less
likely to win it next time? Comparing narrow winners with narrow losers removes the selection that spoils simple
comparisons (parties drop MPs they expect to lose; strong seats stay strong)."""
import numpy as np
import pandas as pd

from shared import stats as T

# Pairs of consecutive Lok Sabhas whose seats were redrawn in between (1976 and 2008 delimitations).
REDRAWN = {(5, 6), (14, 15)}


def top_two(df):
    """One row per (seat, election, party) for the top two parties, with the party's margin over the other (points)
    and whether the same party wins the same seat at the next election."""
    g = df[df["Position"].isin([1, 2])].copy()
    g["seat"] = g["State_Name"].astype(str) + "|" + g["Constituency_Name"].astype(str).str.upper().str.strip()
    g["party"] = g["Party"].astype(str).str.strip()
    g = g.drop_duplicates(["seat", "Assembly_No", "Position"])
    pair = g.groupby(["seat", "Assembly_No"])["Position"].transform("size") == 2
    g = g[pair & ~g["party"].isin(["IND", "nan", ""])]
    vs = g.pivot_table(index=["seat", "Assembly_No"], columns="Position", values="Vote_Share_Percentage")
    g = g.join(vs.rename(columns={1: "vs1", 2: "vs2"}), on=["seat", "Assembly_No"])
    g["margin"] = np.where(g["Position"] == 1, g["vs1"] - g["vs2"], g["vs2"] - g["vs1"])
    winners = df[df["Position"] == 1].assign(seat=lambda d: d["State_Name"].astype(str) + "|" + d["Constituency_Name"].astype(str).str.upper().str.strip(),
                                             party=lambda d: d["Party"].astype(str).str.strip())
    nxt = winners[["seat", "Assembly_No", "party", "pid"]].rename(columns={"party": "next_party", "pid": "next_pid"})
    nxt["Assembly_No"] = nxt["Assembly_No"] - 1
    nxt = nxt.drop_duplicates(["seat", "Assembly_No"])
    g = g.merge(nxt, on=["seat", "Assembly_No"], how="inner")              # seat contested again next time (same name)
    g = g[[(a, a + 1) not in REDRAWN for a in g["Assembly_No"]]]
    g["party_next"] = (g["next_party"] == g["party"]).astype(float)
    g["cand_next"] = (g["next_pid"] == g["pid"]).astype(float)
    return g.dropna(subset=["margin"])


def jump(x, y, h):
    """Local linear fit each side of 0 within |x| <= h; returns the jump at 0 (right minus left)."""
    l, r = (x < 0) & (x >= -h), (x >= 0) & (x <= h)
    if l.sum() < 10 or r.sum() < 10:
        return np.nan
    bl = np.polyfit(x[l], y[l], 1)
    br = np.polyfit(x[r], y[r], 1)
    return float(np.polyval(br, 0) - np.polyval(bl, 0))


def rd(g, outcome="party_next", h=5.0, n_boot=2000, seed_label="rd"):
    """Jump at the threshold, with a seat-clustered bootstrap interval and two-sided p."""
    d = g[g["margin"].abs() <= h]
    x, y = d["margin"].values, d[outcome].values
    est = jump(x, y, h)
    seats = pd.factorize(d["seat"])[0]
    groups = [np.flatnonzero(seats == s) for s in range(seats.max() + 1)]
    rng = np.random.default_rng(T.seed_for("inc", seed_label))
    boots = []
    for _ in range(n_boot):
        idx = np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        boots.append(jump(x[idx], y[idx], h))
    b = np.array([v for v in boots if np.isfinite(v)])
    p = float(min(1.0, 2 * min((b <= 0).mean(), (b >= 0).mean()) + 1 / len(b)))
    left = float(y[x < 0].mean())
    right = float(y[x >= 0].mean())
    return {"est": est, "lo": float(np.percentile(b, 2.5)), "hi": float(np.percentile(b, 97.5)), "p": p, "n": int(len(d)),
            "seats": len(groups), "left": left, "right": right, "null": b - b.mean()}


def binned(g, outcome="party_next", h=10.0, width=1.0):
    d = g[g["margin"].abs() <= h]
    b = np.floor(d["margin"] / width) * width + width / 2
    return d.groupby(b)[outcome].agg(["mean", "size"])
