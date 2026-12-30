"""Round-2 methods behave: the RD finds a planted jump and not a fake one, the onset rule follows its definition,
the round-2 rain range is wider than climatology, Pop's cautious rule and weights work, the toss control is fair."""
import numpy as np
import pandas as pd

from projects.forecasts import climatology, lognormal_all, onset_day
from projects.incumbency import rd as RD
from projects.pop import cautious, match_weights
from shared.stats import streak_excess


def _rd_frame(jump, seed=0, n=4000):
    rng = np.random.default_rng(seed)
    m = rng.uniform(-10, 10, n)
    p = 0.4 + 0.01 * m + jump * (m >= 0)
    return pd.DataFrame({"margin": m, "party_next": (rng.random(n) < p).astype(float), "seat": rng.integers(0, 800, n).astype(str)})


def test_rd_finds_planted_jump_only():
    r = RD.rd(_rd_frame(-0.15), h=5.0, n_boot=300)
    assert -0.25 < r["est"] < -0.05 and r["p"] < 0.05 and r["lo"] < r["est"] < r["hi"]
    r0 = RD.rd(_rd_frame(0.0, seed=1), h=5.0, n_boot=300)
    assert r0["p"] > 0.05


def test_onset_day_definition():
    days = pd.date_range("2020-06-01", "2020-10-31")
    rain = pd.Series(0.0, days)
    assert onset_day(rain, 2020) == pd.Timestamp("2020-08-31").dayofyear           # never: 31 Aug
    rain[pd.Timestamp("2020-06-10")] = 30                                            # a burst, then dry: doesn't stick
    assert onset_day(rain, 2020) == pd.Timestamp("2020-08-31").dayofyear
    wet = rain.copy()
    wet[pd.date_range("2020-07-01", "2020-09-30")] = 6.0                             # steady rain from 1 July
    assert onset_day(wet, 2020) == pd.Timestamp("2020-07-01").dayofyear


def test_lognormal_range_wider_than_climatology():
    rng = np.random.default_rng(3)
    past = pd.Series(np.exp(rng.normal(6.3, 0.35, 60)), index=range(1950, 2010))
    a, b = lognormal_all(past), climatology()(past)
    assert a[1] < a[0] < a[2] and (a[2] - a[1]) > (b[2] - b[1])


def test_cautious_and_weights():
    assert cautious("supported", "mixed") == "mixed" and cautious("not supported", "supported") == "not supported"
    songs = pd.DataFrame({"year": [2000] * 4, "peak": [1, 5, 50, 60], "x": [1.0, 2.0, np.nan, 3.0]})
    w = match_weights(songs, "x")
    assert w.iloc[0] == 1 and np.isnan(w.iloc[2]) and w.iloc[3] == 2      # one of two low-peak songs matched -> weight 2


def test_toss_like_control_is_quiet():
    rng = np.random.default_rng(4)
    units = np.repeat(np.arange(200), 30)
    x = (rng.random(len(units)) < 0.5).astype(float)
    r = streak_excess(x, units, x > 0, units, n=500, seed=1)
    assert r["p"] > 0.01
