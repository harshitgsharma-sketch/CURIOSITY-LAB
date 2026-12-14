"""Shared statistics. Every test compares an observed number with what chance alone produces.

Randomness is always seeded (integers or seed_for(text), never Python's salted hash()) so a
rebuild gives identical numbers.
"""
import hashlib

import numpy as np
import pandas as pd
from scipy import stats as _st


def seed_for(*parts) -> int:
    """Stable integer seed from any labels (hashlib, not hash(), which changes per process)."""
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


# ------------------------------------------------------------ proportions

def binom_ci(k, n, z=1.96):
    """Wilson 95% interval for a proportion."""
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return float(c - h), float(c + h)


def binom_p(k, n, p0=0.5, alternative="two-sided"):
    """Exact binomial test p-value for k successes in n trials against a base rate p0."""
    if n == 0:
        return float("nan")
    return float(_st.binomtest(int(k), int(n), p0, alternative=alternative).pvalue)


def two_prop(k1, n1, k2, n2):
    """Difference of two proportions (p1 - p2) with a two-sided pooled z-test p-value."""
    p1, p2 = k1 / n1, k2 / n2
    p = (k1 + k2) / (n1 + n2)
    se = np.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    z = (p1 - p2) / se if se > 0 else 0.0
    return float(p1 - p2), float(2 * _st.norm.sf(abs(z)))


def poisson_binomial_z(outcomes, probs):
    """Do outcomes (0/1) beat the probabilities each was expected to have? Returns
    (actual, expected, z, two-sided p) using the normal approximation to the Poisson-binomial."""
    o, q = np.asarray(outcomes, float), np.asarray(probs, float)
    exp, var = q.sum(), (q * (1 - q)).sum()
    z = (o.sum() - exp) / np.sqrt(var) if var > 0 else 0.0
    return float(o.sum()), float(exp), float(z), float(2 * _st.norm.sf(abs(z)))


# ------------------------------------------------------------ permutation

def permutation_gap(values, groups, a, b, n=5000, seed=3):
    """Difference in means between group a and b, with a two-sided permutation p-value."""
    values, groups = np.asarray(values, float), np.asarray(groups)
    m = np.isin(groups, [a, b]) & np.isfinite(values)
    v, g = values[m], groups[m]
    obs = v[g == a].mean() - v[g == b].mean()
    rng = np.random.default_rng(seed)
    na = int((g == a).sum())
    diffs = np.empty(n)
    for i in range(n):
        p = rng.permutation(v)
        diffs[i] = p[:na].mean() - p[na:].mean()
    return float(obs), float((np.sum(np.abs(diffs) >= abs(obs) - 1e-12) + 1) / (n + 1))


def group_test(values, groups, n=3000, seed=5):
    """Spread of group means vs. shuffled groups (permutation F-like test). Returns p-value."""
    values, groups = np.asarray(values, float), np.asarray(groups)
    m = np.isfinite(values)
    v, g = values[m], groups[m]
    labels = np.unique(g)

    def stat(gg):
        means = np.array([v[gg == l].mean() for l in labels])
        sizes = np.array([(gg == l).sum() for l in labels])
        return float(np.sum(sizes * (means - v.mean()) ** 2))

    obs = stat(g)
    rng = np.random.default_rng(seed)
    return float((sum(stat(rng.permutation(g)) >= obs for _ in range(n)) + 1) / (n + 1))


def shuffle_within(blocks, rng):
    """Index array that permutes positions only within each block label (e.g. player, or player-year).
    Used for nulls that must keep each block's own distribution. x[shuffle_within(b, rng)] is the shuffled x."""
    blocks = np.asarray(blocks)
    order = np.lexsort((rng.random(len(blocks)), blocks))   # sorted by block, random inside each block
    home = np.argsort(blocks, kind="stable")                # where each block's slots are
    out = np.empty(len(blocks), dtype=np.int64)
    out[home] = order
    return out


def emp_p(null, obs, side="greater"):
    """Empirical p-value of obs against a null sample, with the +1 correction (never exactly 0)."""
    null = np.asarray(null, float)
    if side == "greater":
        k = np.sum(null >= obs - 1e-12)
    elif side == "less":
        k = np.sum(null <= obs + 1e-12)
    else:
        c = np.mean(null)
        k = np.sum(np.abs(null - c) >= abs(obs - c) - 1e-12)
    return float((k + 1) / (len(null) + 1))


def holm(pvals):
    """Holm–Bonferroni adjusted p-values (same order as input). NaNs are ignored and stay NaN."""
    p = np.asarray(pvals, float)
    ok = np.flatnonzero(np.isfinite(p))
    adj = np.full(len(p), np.nan)
    order = ok[np.argsort(p[ok])]
    m = len(order)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[i]))
        adj[i] = running
    return adj


# ------------------------------------------------------------ association

def bootstrap_corr(x, y, n=5000, seed=9, method="pearson"):
    """Correlation with a 95% bootstrap interval."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if method == "spearman":
        x, y = pd.Series(x).rank().values, pd.Series(y).rank().values
    rng = np.random.default_rng(seed)
    r = float(np.corrcoef(x, y)[0, 1])
    idx = rng.integers(0, len(x), size=(n, len(x)))
    bs = np.array([np.corrcoef(x[i], y[i])[0, 1] for i in idx])
    bs = bs[np.isfinite(bs)]
    return r, float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def bootstrap_stat(units, fn, n=2000, seed=11):
    """95% interval for fn(sample) where whole units (matches, innings, seasons...) are resampled.
    Resampling whole units keeps their internal dependence intact (a block bootstrap)."""
    units = list(units)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        pick = [units[i] for i in rng.integers(0, len(units), len(units))]
        v = fn(pick)
        if v is not None and np.isfinite(v):
            vals.append(v)
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def auroc(scores, labels):
    """Area under the ROC curve: chance that a random positive scores above a random negative."""
    s, l = np.asarray(scores, float), np.asarray(labels, bool)
    pos, neg = s[l], s[~l]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    ranks = pd.Series(np.concatenate([pos, neg])).rank().values
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def mantel_haenszel_rr(a, n1, c, n0):
    """Pooled risk ratio across strata. Per stratum: a events of n1 exposed, c events of n0 unexposed."""
    a, n1, c, n0 = (np.asarray(v, float) for v in (a, n1, c, n0))
    ok = (n1 > 0) & (n0 > 0)
    a, n1, c, n0 = a[ok], n1[ok], c[ok], n0[ok]
    t = n1 + n0
    num = np.sum(a * n0 / t)
    den = np.sum(c * n1 / t)
    return float(num / den) if den > 0 else float("nan")


# ------------------------------------------------------------ luck vs skill

def luck_share(observed_var, null_vars):
    """Share of the observed spread in outcomes that pure chance would produce on its own.

    observed_var: variance of e.g. team win% across team-seasons.
    null_vars:    the same variance in simulations where every match is a coin flip
                  (keeping the real schedule). Returns (share, p) where p is the chance a
                  luck-only league is at least as spread out as the real one.
    """
    null_vars = np.asarray(null_vars, float)
    share = float(min(np.mean(null_vars) / observed_var, 1.0)) if observed_var > 0 else float("nan")
    return share, emp_p(null_vars, observed_var, "greater")


# ------------------------------------------------------------ time series (kept from Time-Cycles)

def regularity_p(times, n=5000, seed=7):
    """Are these events more evenly spaced than random? Compares the spread (CV) of gaps with
    events dropped uniformly at random between the first and last. Returns (cv, p)."""
    t = np.sort(np.asarray(times, float))
    gaps = np.diff(t)
    cv = float(gaps.std() / gaps.mean())
    rng = np.random.default_rng(seed)
    k = len(t) - 2
    sims = np.empty(n)
    for i in range(n):
        inner = np.sort(rng.uniform(t[0], t[-1], k))
        g = np.diff(np.concatenate([[t[0]], inner, [t[-1]]]))
        sims[i] = g.std() / g.mean()
    return cv, float(np.mean(sims <= cv))


# ------------------------------------------------------------ circular (timing within a year)

def rayleigh(angles):
    """Are these times of year bunched together? angles in radians. Returns (R, mean angle, p);
    R = 0 for evenly spread dates, 1 for all on the same day. Zar's approximation for p."""
    a = np.asarray(angles, float)
    n = len(a)
    if n < 3:
        return float("nan"), float("nan"), float("nan")
    C, S = np.cos(a).mean(), np.sin(a).mean()
    R = float(np.hypot(C, S))
    Rn = R * n
    p = float(np.exp(np.sqrt(1 + 4 * n + 4 * (n * n - Rn * Rn)) - (1 + 2 * n)))
    return R, float(np.arctan2(S, C) % (2 * np.pi)), min(max(p, 0.0), 1.0)


def block_trend(values, block=5, n=10000, seed=13, return_null=False):
    """Rank correlation of a yearly series with time. Neighbouring years are alike, so the null shuffles
    whole blocks of `block` years (keeping short-run momentum) instead of single years. Returns (r, two-sided p)."""
    y = pd.Series(np.asarray(values, float)).rank().values
    x = np.arange(len(y), dtype=float)
    r = float(np.corrcoef(x, y)[0, 1])
    blocks = [y[i:i + block] for i in range(0, len(y), block)]
    rng = np.random.default_rng(seed)
    null = np.array([np.corrcoef(x, np.concatenate([blocks[i] for i in rng.permutation(len(blocks))]))[0, 1] for _ in range(n)])
    return (r, emp_p(null, r, "two"), null) if return_null else (r, emp_p(null, r, "two"))


# ------------------------------------------------------------ added for the cross-dashboard pages

def null_quantiles(null, k=200):
    """Compact, faithful summary of a null distribution for the browser's 'shuffle the universe' replay:
    k evenly spaced quantiles. Drawing uniformly from them reproduces the distribution's shape."""
    null = np.asarray(null, float)
    null = null[np.isfinite(null)]
    if len(null) == 0:
        return []
    return [round(float(v), 6) for v in np.quantile(null, (np.arange(k) + 0.5) / k)]


def spearman_perm(x, y, n=10000, seed=17, side="two"):
    """Spearman rank correlation with a permutation p-value and a 95% bootstrap interval."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    rx, ry = pd.Series(x[m]).rank().values, pd.Series(y[m]).rank().values
    r = float(np.corrcoef(rx, ry)[0, 1])
    rng = np.random.default_rng(seed)
    null = np.array([np.corrcoef(rx, rng.permutation(ry))[0, 1] for _ in range(n)])
    idx = rng.integers(0, len(rx), size=(2000, len(rx)))
    bs = np.array([np.corrcoef(rx[i], ry[i])[0, 1] for i in idx])
    bs = bs[np.isfinite(bs)]
    side = {"two": "two", "greater": "greater", "less": "less"}[side]
    return {"r": r, "p": emp_p(null, r, side), "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5)),
            "n": int(m.sum()), "null": null}


def streak_excess(values, units, high, blocks, n=1000, seed=19):
    """The 'hot hand' statistic used across domains. Values are in time order within each unit.

    After a 'high' outcome, how far does the unit's NEXT outcome sit above the unit's own mean?
    Null: shuffle the order of outcomes within each block (e.g. unit-year), which keeps slow drifts in form
    (a fair null; shuffling whole careers turns ordinary form into fake streaks).
    Returns {effect, null_mean, excess, p (one-sided, greater), n_high, null}."""
    v = np.asarray(values, float)
    u = np.asarray(units)
    hi = np.asarray(high, bool)
    resid = v - pd.Series(v).groupby(u).transform("mean").values
    same_next = np.r_[u[1:] == u[:-1], False]
    bl = pd.factorize(np.asarray(blocks))[0]

    def stat(h, r):
        m = h & same_next
        return float(np.r_[r[1:], 0.0][m].mean()) if m.any() else np.nan

    obs = stat(hi, resid)
    rng = np.random.default_rng(seed)
    null = np.empty(n)
    for j in range(n):
        o = shuffle_within(bl, rng)
        null[j] = stat(hi[o], resid[o])
    null = null[np.isfinite(null)]
    return {"effect": obs, "null_mean": float(null.mean()), "excess": float(obs - null.mean()),
            "p": emp_p(null, obs, "greater"), "n_high": int((hi & same_next).sum()), "n": int(len(v)), "null": null}


def levene_perm(a, b, n=10000, seed=23, side="greater"):
    """Is group b more spread out than group a? Statistic: ratio of mean absolute deviations from the median
    (Brown–Forsythe). Null: shuffle group labels. Returns (ratio b/a, p)."""
    a, b = np.asarray(a, float), np.asarray(b, float)

    def mad(x):
        return np.mean(np.abs(x - np.median(x)))

    obs = mad(b) / mad(a)
    allv = np.concatenate([a, b])
    rng = np.random.default_rng(seed)
    null = np.empty(n)
    for j in range(n):
        p = rng.permutation(allv)
        null[j] = mad(p[len(a):]) / mad(p[:len(a)])
    return float(obs), emp_p(np.log(null), np.log(obs), side), null


def trend_slope(years, values):
    """Ordinary least-squares slope per decade (descriptive companion to block_trend's rank test)."""
    x, y = np.asarray(years, float), np.asarray(values, float)
    m = np.isfinite(x) & np.isfinite(y)
    return float(np.polyfit(x[m], y[m], 1)[0] * 10)
