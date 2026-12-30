"""Red-noise cycle test, vendored unchanged from Time-Cycles (`cycles/stats.py`, functions _detrend, _pgram,
spectral_test, band_strength and verdict_for) at commit 556844e on its branch repo-upgrades/provenance-grading (PR #3).
Same owner; copied so this repo doesn't depend on another repo at run time. Don't edit these functions here: change
them in Time-Cycles and copy again, noting the new commit above.

A periodogram peak counts only if it beats surrogate noise with the same variance and lag-1 autocorrelation
("red noise"). 'beats_band' = above the 95% per-period band; 'beats_family' = above the bar that the highest random
peak anywhere in the searched range stays under 95% of the time (the multiple-testing-safe version)."""
from __future__ import annotations

import numpy as np
from scipy.signal import find_peaks, lfilter, periodogram

PAD = 8
def _detrend(y):
    t = np.arange(len(y))
    return y - np.polyval(np.polyfit(t, y, 1), t)


def _pgram(y, nfft):
    return periodogram(_detrend(y), window="hann", detrend=False, nfft=nfft)


def spectral_test(y, kind="rw", n_sur=1000, min_period=4, max_frac=1 / 3, seed=1, k=4):
    """Spectrum of y versus surrogate noise.

    kind="rw":  y is a level that wanders (prices). Surrogates = random walks
                built by resampling y's own changes.
    kind="ar1": y is a stationary series (growth, sunspots, an index). Surrogates =
                AR(1) "red noise" with the same variance and lag-1 autocorrelation.

    Returns periods (in samples), power, the 95% per-period noise band, the
    family-wise multiplier (how far above the band the *highest* random peak
    goes 95% of the time) and the top peaks.
    """
    y = np.asarray(y, dtype=float)
    y = y[np.isfinite(y)]
    n = len(y)
    nfft = PAD * n
    f, p = _pgram(y, nfft)
    with np.errstate(divide="ignore"):
        per = np.where(f > 0, 1 / f, np.inf)
    keep = (f > 0) & (per >= min_period) & (per <= n * max_frac)
    rng = np.random.default_rng(seed)

    sur = np.empty((n_sur, keep.sum()))
    if kind == "rw":
        # Random walk whose steps keep the series' own momentum (lag-1 autocorrelation
        # of changes), with step shocks resampled from the data.
        d = np.diff(y)
        dc = d - d.mean()
        phi = float(np.clip(np.corrcoef(dc[:-1], dc[1:])[0, 1], -0.95, 0.95))
        e = dc[1:] - phi * dc[:-1]
        for i in range(n_sur):
            steps = lfilter([1.0], [1.0, -phi], rng.choice(e, size=len(d) + 100, replace=True))[100:] + d.mean()
            w = np.concatenate([[0.0], np.cumsum(steps)])
            sur[i] = _pgram(w, nfft)[1][keep]
    else:
        z = y - y.mean()
        phi = float(np.clip(np.corrcoef(z[:-1], z[1:])[0, 1], -0.99, 0.99))
        sd = z.std() * np.sqrt(1 - phi ** 2)
        for i in range(n_sur):
            x = lfilter([1.0], [1.0, -phi], rng.normal(0, sd, n + 200))
            sur[i] = _pgram(x[200:], nfft)[1][keep]

    band95 = np.percentile(sur, 95, axis=0)
    fam = float(np.percentile((sur / band95).max(axis=1), 95))
    period, power = per[keep], p[keep]
    ratio = power / band95

    idx, _ = find_peaks(ratio)
    idx = sorted(idx, key=lambda i: ratio[i], reverse=True)
    peaks = []
    for i in idx:
        if all(max(period[i], q["period"]) / min(period[i], q["period"]) >= 1.25 for q in peaks):
            peaks.append({"period": float(period[i]), "ratio": float(ratio[i]),
                          "beats_band": bool(ratio[i] > 1), "beats_family": bool(ratio[i] > fam)})
        if len(peaks) == k:
            break
    return {"period": period, "power": power, "band95": band95, "family": fam, "peaks": peaks, "n": n, "kind": kind}


def band_strength(res, lo, hi):
    """Best power/band ratio between periods lo and hi (samples)."""
    m = (res["period"] >= lo) & (res["period"] <= hi)
    return float(np.max(res["power"][m] / res["band95"][m])) if m.any() else float("nan")


def verdict_for(res):
    """'supported' if a peak clears the family-wise bar, 'mixed' if only the per-period band, else 'not supported'."""
    if any(p["beats_family"] for p in res["peaks"]):
        return "supported"
    if any(p["beats_band"] for p in res["peaks"]):
        return "mixed"
    return "not supported"

