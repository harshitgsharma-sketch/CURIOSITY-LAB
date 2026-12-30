"""Round 2 group C: lakes (L1–L4), monsoon chain (M2) and the vendored red-noise cycle test (C1–C3)."""
import numpy as np
import pandas as pd

from projects.connections.chain import m2_test
from projects.lakes import data as LD
from projects.lakes import l2_recovery, l4_drawdown, panel_frame
from shared import cycle_claims as CC
from shared import cycles as C


def test_parse_jrc_extents():
    raw = (b"date,ratioNoDataMwe,noDataArea,waterArea,landArea,origWaterArea,origNoDataArea,ratioOrigNoData,mweArea,origlandArea,GDW_ID\n"
           b"2001_10,0.0,0,1.5,0.5,1.5,0,0,2.0,0.5,9561\n2001_04,0.2,0,1.0,1.0,1.0,0,0,2.0,1.0,9561\n")
    df = LD.parse(raw)
    assert list(df.index.strftime("%Y-%m")) == ["2001-04", "2001-10"]
    assert df["fill"].tolist() == [0.5, 0.75]
    assert df["gap"].iloc[0] == 0.2


def _lake(fills):
    idx = pd.to_datetime([f"{y}-{m:02d}-01" for y in fills for m in (4, 5, 10, 11)])
    vals = [fills[y][0] if m in (4, 5) else fills[y][1] for y in fills for m in (4, 5, 10, 11)]
    return pd.DataFrame({"fill": vals}, index=idx)


def test_panel_recovery_and_drawdown():
    L = {"A": _lake({2000: (0.6, 0.9), 2001: (0.7, 0.4), 2002: (0.3, 0.5), 2003: (0.4, 0.9), 2004: (0.7, 0.9)})}
    dep = pd.Series({2000: 0.0, 2001: -30.0, 2002: 5.0, 2003: 0.0, 2004: 0.0})
    df = panel_frame(L, dep)
    r = l2_recovery(df)
    assert r["n"] == 1 and r["k"] == 1                       # 2002 (0.5) still below the non-dry median (0.9)
    assert r["recovery"]["monsoons"].tolist() == [2]          # back to normal in 2003
    d = l4_drawdown(df)
    assert d["k"] == d["n"] == 4                              # every Oct–Nov is above the next Apr–May
    assert np.isclose(d["drop"].iloc[0], 20.0)               # 0.9 → 0.7


def test_m2_needs_more_than_four_elections():
    g = pd.DataFrame({"Year": [2004, 2009, 2014, 2019] * 3, "mean": np.linspace(0.3, 0.7, 12)})
    food = pd.Series({2004: 0.1, 2009: -0.05, 2014: 0.2, 2019: 0.0})
    out = m2_test(g, food)
    assert len(out["elections"]) == 4 and not np.isfinite(out["p"])


def test_vendored_spectral_test_finds_a_real_cycle_and_not_noise():
    t = np.arange(400)
    y = np.sin(2 * np.pi * t / 12) + np.random.default_rng(0).normal(0, 0.5, 400)
    assert CC.has_cycle(y, 11, 13, seed=1)["cycle"]
    z = np.random.default_rng(2).normal(0, 1, 400)
    assert not CC.has_cycle(z, 11, 13, seed=1)["cycle"]
    assert C.verdict_for(C.spectral_test(y, kind="ar1", n_sur=200)) == "supported"


def test_births_control_on_synthetic_weekly_series():
    days = pd.date_range("2000-01-01", periods=6 * 365, freq="D")
    rng = np.random.default_rng(3)
    b = pd.Series(10000 - 2000 * (days.dayofweek >= 5) + 300 * np.sin(2 * np.pi * days.dayofyear / 365) + rng.normal(0, 100, len(days)),
                  index=days)
    out = CC.births_control(b)
    assert out["weekly"]["cycle"]
