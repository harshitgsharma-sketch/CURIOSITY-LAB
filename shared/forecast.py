"""Forecast ledger: predictions written down before the data exist, scored when they arrive.

forecasts/ledger.json (committed, append-only) holds one entry per (target, period). An entry is never edited
except to add its outcome once the period is over. Scores (Gneiting & Raftery 2007):
  interval score for an 80% interval [lo, hi]:  (hi − lo) + (2/α)(lo − y)·[y < lo] + (2/α)(y − hi)·[y > hi],  α = 0.2
  lower is better; it rewards narrow intervals and punishes misses in proportion to how far they miss.
"""
import json
from pathlib import Path

import numpy as np
from scipy import stats as st

LEDGER = Path(__file__).resolve().parent.parent / "forecasts" / "ledger.json"
ALPHA = 0.2
Z80 = float(st.norm.ppf(0.9))


def interval_score(lo, hi, y, alpha=ALPHA):
    return float((hi - lo) + (2 / alpha) * max(lo - y, 0) + (2 / alpha) * max(y - hi, 0))


def load():
    return json.loads(LEDGER.read_text()) if LEDGER.exists() else []


def save(entries):
    LEDGER.parent.mkdir(exist_ok=True)
    LEDGER.write_text(json.dumps(entries, indent=1, ensure_ascii=False) + "\n")


def add(entries, entry):
    """Append a forecast unless one already exists for this target and period (forecasts are never regenerated)."""
    if any(e["target"] == entry["target"] and str(e["period"]) == str(entry["period"]) for e in entries):
        return False
    entries.append(entry)
    return True


def resolve(entries, target, period, outcome, date):
    """Fill in the outcome of an open forecast (once)."""
    for e in entries:
        if e["target"] == target and str(e["period"]) == str(period) and e.get("outcome") is None:
            e["outcome"] = float(outcome)
            e["resolved_on"] = date
            e["covered"] = bool(e["lo"] <= outcome <= e["hi"])
            e["score"] = interval_score(e["lo"], e["hi"], outcome)
            return True
    return False


def hindcast(obs, method, bench=None, min_hist=8):
    """Run `method(past)` as if it had been made before each period, using only earlier periods.
    obs: pd.Series by period (sorted). Returns rows and summary (coverage, mean interval score, skill vs bench)."""
    rows = []
    idx = list(obs.index)
    for i in range(min_hist, len(idx)):
        past = obs.iloc[:i]
        y = float(obs.iloc[i])
        f = method(past)
        if f is None:
            continue
        row = {"period": idx[i], "y": y, "point": f[0], "lo": f[1], "hi": f[2], "covered": f[1] <= y <= f[2], "score": interval_score(f[1], f[2], y)}
        if bench is not None:
            b = bench(past)
            row.update(b_lo=b[1], b_hi=b[2], b_covered=b[1] <= y <= b[2], b_score=interval_score(b[1], b[2], y))
        rows.append(row)
    if not rows:
        return rows, None
    cov = float(np.mean([r["covered"] for r in rows]))
    sc = float(np.mean([r["score"] for r in rows]))
    out = {"n": len(rows), "coverage": cov, "score": sc}
    if bench is not None:
        bs = float(np.mean([r["b_score"] for r in rows]))
        out.update(b_coverage=float(np.mean([r["b_covered"] for r in rows])), b_score=bs, skill=1 - sc / bs if bs > 0 else np.nan)
        # Paired sign test of per-period score differences: does the method beat the benchmark more often than not?
        d = np.array([r["b_score"] - r["score"] for r in rows])
        d = d[d != 0]
        out["skill_p"] = float(st.binomtest(int((d > 0).sum()), len(d), 0.5, alternative="greater").pvalue) if len(d) else np.nan
    # Is coverage consistent with 80%? Two-sided exact binomial test.
    k = int(sum(r["covered"] for r in rows))
    out["coverage_p"] = float(st.binomtest(k, len(rows), 1 - ALPHA).pvalue)
    return rows, out
