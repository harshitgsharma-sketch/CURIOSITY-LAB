"""The shared statistics behave: real effects found, chance mostly rejected, reproducible."""
import numpy as np

from shared.stats import (auroc, binom_ci, binom_p, bootstrap_corr, emp_p, holm, luck_share,
                          mantel_haenszel_rr, permutation_gap, poisson_binomial_z, regularity_p,
                          seed_for, shuffle_within, two_prop)


def test_seed_is_stable_and_label_sensitive():
    assert seed_for("cricket", "IPL") == seed_for("cricket", "IPL")
    assert seed_for("cricket", "IPL") != seed_for("cricket", "ODI")


def test_binomial_helpers():
    lo, hi = binom_ci(5, 100)
    assert lo < 0.05 < hi
    assert binom_p(50, 100) > 0.9
    assert binom_p(70, 100) < 0.001
    d, p = two_prop(60, 100, 40, 100)
    assert abs(d - 0.2) < 1e-9 and p < 0.01


def test_permutation_gap_detects_difference_and_not_noise():
    rng = np.random.default_rng(6)
    v = np.concatenate([rng.normal(1, 1, 200), rng.normal(0, 1, 200)])
    g = np.array(["a"] * 200 + ["b"] * 200)
    gap, p = permutation_gap(v, g, "a", "b", n=2000)
    assert gap > 0.5 and p < 0.01
    _, p0 = permutation_gap(rng.normal(0, 1, 400), g, "a", "b", n=2000)
    assert p0 > 0.01


def test_holm_and_nan():
    assert np.allclose(holm([0.01, 0.04, 0.5]), [0.03, 0.08, 0.5])
    adj = holm([0.01, np.nan, 0.04])
    assert np.isnan(adj[1]) and np.allclose(adj[[0, 2]], [0.02, 0.04])


def test_shuffle_within_keeps_blocks():
    rng = np.random.default_rng(1)
    blocks = np.array(["x", "y", "x", "y", "x", "z"])
    idx = shuffle_within(blocks, rng)
    assert sorted(idx) == list(range(6))
    assert all(blocks[i] == blocks[j] for i, j in zip(range(6), idx))


def test_luck_share_coin_flip_league_is_mostly_luck():
    """A league where every match is a coin flip should show a luck share near 100%;
    a league with big real differences should show much less."""
    rng = np.random.default_rng(2)

    def league(strength, seasons=30, teams=8, games=14):
        recs = []
        for _ in range(seasons):
            s = rng.normal(0, strength, teams)
            for t in range(teams):
                p = 1 / (1 + np.exp(-s[t]))
                recs.append(rng.binomial(games, p) / games)
        return np.var(recs, ddof=1)

    null = [league(0.0) for _ in range(200)]
    share_luck, p_luck = luck_share(league(0.0), null)
    share_skill, p_skill = luck_share(league(1.5), null)
    assert share_luck > 0.7 and p_luck > 0.05
    assert share_skill < 0.5 and p_skill < 0.01


def test_poisson_binomial_and_emp_p():
    rng = np.random.default_rng(4)
    q = rng.uniform(0.2, 0.8, 2000)
    o = rng.random(2000) < q
    _, _, _, p = poisson_binomial_z(o, q)
    assert p > 0.01
    _, _, z, p2 = poisson_binomial_z(np.ones(200), np.full(200, 0.5))
    assert z > 0 and p2 < 0.001
    assert emp_p([1, 2, 3], 10) == 0.25  # never exactly zero


def test_misc_helpers():
    assert auroc([3, 4, 1, 2], [True, True, False, False]) == 1.0
    assert abs(mantel_haenszel_rr([10, 20], [100, 100], [5, 10], [100, 100]) - 2.0) < 1e-9
    r, lo, hi = bootstrap_corr(np.arange(50), np.arange(50) + np.random.default_rng(0).normal(0, 5, 50), n=500)
    assert r > 0.8 and lo < r < hi
    cv, p = regularity_p([0, 10, 20, 30, 40, 50])
    assert cv == 0 and p < 0.01


def test_rayleigh_detects_bunching():
    from shared.stats import rayleigh
    rng = np.random.default_rng(3)
    R, mu, p = rayleigh(rng.normal(1.0, 0.3, 20))
    assert R > 0.8 and p < 0.001 and abs(mu - 1.0) < 0.3
    _, _, p2 = rayleigh(rng.uniform(0, 2 * np.pi, 20))
    assert p2 > 0.01


def test_block_trend():
    from shared.stats import block_trend
    rng = np.random.default_rng(1)
    r, p = block_trend(np.arange(60) + rng.normal(0, 5, 60), n=2000)
    assert r > 0.8 and p < 0.01
    r0, p0 = block_trend(rng.normal(0, 1, 60), n=2000)
    assert p0 > 0.01
