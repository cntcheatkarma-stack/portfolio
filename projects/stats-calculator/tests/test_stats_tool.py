"""Tests for stats_tool.py.

Run from the stats-calculator folder:  python -m pytest tests
The distribution checks compare against SciPy when it's installed (it's only
needed for testing; the tool itself uses the standard library). The worked
problems come from my Math 141 homework, checked by hand and on a TI-84.
"""

import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import stats_tool as tool  # noqa: E402

try:
    from scipy import stats as scipy_stats
except ImportError:
    scipy_stats = None

needs_scipy = pytest.mark.skipif(scipy_stats is None, reason="SciPy not installed")


# ------------------------------------------------- distributions vs SciPy ---

@needs_scipy
@pytest.mark.parametrize("z", [-6, -3.1, -1.96, -0.5, 0, 0.25, 1.645, 2.33, 5])
def test_norm_cdf(z):
    assert tool.norm_cdf(z) == pytest.approx(scipy_stats.norm.cdf(z), abs=1e-12)


@needs_scipy
@pytest.mark.parametrize("p", [0.0005, 0.005, 0.01, 0.025, 0.05, 0.3, 0.5, 0.9, 0.995])
def test_norm_ppf(p):
    assert tool.norm_ppf(p) == pytest.approx(scipy_stats.norm.ppf(p), abs=1e-9)


@needs_scipy
@pytest.mark.parametrize("df", [1, 2, 5, 11, 21, 35, 100, 1000])
@pytest.mark.parametrize("t", [-12.7, -2.5, -1, 0, 0.7, 1.563, 3.2])
def test_t_cdf(t, df):
    assert tool.t_cdf(t, df) == pytest.approx(scipy_stats.t.cdf(t, df), abs=1e-10)


@needs_scipy
@pytest.mark.parametrize("df", [1, 3, 14, 19, 21, 35, 120])
@pytest.mark.parametrize("p", [0.005, 0.01, 0.05, 0.5, 0.95, 0.99, 0.995])
def test_t_ppf(p, df):
    assert tool.t_ppf(p, df) == pytest.approx(scipy_stats.t.ppf(p, df), abs=1e-8)


@needs_scipy
@pytest.mark.parametrize("df", [1, 2, 4, 9, 24, 60, 200])
@pytest.mark.parametrize("x", [0.01, 0.5, 2, 9.3, 24, 50, 260])
def test_chi2_cdf(x, df):
    assert tool.chi2_cdf(x, df) == pytest.approx(scipy_stats.chi2.cdf(x, df), abs=1e-10)


@needs_scipy
@pytest.mark.parametrize("df", [1, 5, 9, 24, 99])
@pytest.mark.parametrize("p", [0.005, 0.025, 0.05, 0.95, 0.975, 0.995])
def test_chi2_ppf(p, df):
    assert tool.chi2_ppf(p, df) == pytest.approx(scipy_stats.chi2.ppf(p, df), abs=1e-7)


# ------------------------------------------------ textbook table values ---
# These don't need SciPy: they're the values printed in the course tables.

@pytest.mark.parametrize("alpha,tail,expected", [
    (0.05, "right", [1.645]),
    (0.05, "left", [-1.645]),
    (0.025, "left", [-1.96]),
    (0.01, "right", [2.326]),
    (0.05, "two", [-1.96, 1.96]),
    (0.01, "two", [-2.576, 2.576]),
])
def test_z_critical_values(alpha, tail, expected):
    got = tool.critical_values("z", alpha, tail)
    assert [round(v, 3) for v in got] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("alpha,tail,df,expected", [
    (0.02, "two", 35, [-2.438, 2.438]),   # B7 #23
    (0.05, "left", 19, [-1.729]),         # B7 #24
    (0.01, "right", 21, [2.518]),         # B7 #25
    (0.05, "right", 14, [1.761]),
    (0.01, "two", 11, [-3.106, 3.106]),
])
def test_t_critical_values(alpha, tail, df, expected):
    got = tool.critical_values("t", alpha, tail, df)
    assert [round(v, 3) for v in got] == pytest.approx(expected, abs=0.0005)


def test_chi2_critical_values():
    lo, hi = tool.critical_values("chi2", 0.05, "two", 9)
    assert round(lo, 3) == 2.700 and round(hi, 3) == 19.023


# ----------------------------------------------------------- hypotheses ---

@pytest.mark.parametrize("op,h0,ha,tail,claim_h0", [
    ("=", "=", "!=", "two", True),      # "the mean is 289"
    ("!=", "=", "!=", "two", False),
    (">=", ">=", "<", "left", True),    # H0: mu >= 680 -> left-tailed
    (">", "<=", ">", "right", False),   # "more than 28 minutes"
    ("<", ">=", "<", "left", False),
    ("<=", "<=", ">", "right", True),
])
def test_set_up_hypotheses(op, h0, ha, tail, claim_h0):
    assert tool.set_up_hypotheses(op, 1) == (h0, ha, tail, claim_h0)


@pytest.mark.parametrize("claim_h0,reject,text", [
    (True, True, "enough evidence at the 5% level of significance to reject the claim."),
    (True, False, "not enough evidence at the 5% level of significance to reject the claim."),
    (False, True, "enough evidence at the 5% level of significance to support the claim."),
    (False, False, "not enough evidence at the 5% level of significance to support the claim."),
])
def test_conclusion_wording(claim_h0, reject, text):
    assert tool.conclusion(claim_h0, reject, 0.05).endswith(text)
    assert tool.conclusion(claim_h0, reject, 0.05).startswith("There is ")


# -------------------------------------------------------- worked problems ---

def test_b7_problem_12_to_14():
    # left-tailed, z = -1.66, alpha = 0.05: P = 0.0485, reject H0
    res = tool.run_test("z", -1.66, 0.05, "left")
    assert round(res["p"], 4) == 0.0485
    assert res["reject"] and res["in_region"]


def test_b7_problem_16():
    # two-tailed P-value 0.0658 -> z = +/-1.84
    z = tool.norm_ppf(0.0658 / 2)
    assert round(z, 2) == -1.84


def test_b7_problem_22():
    z = tool.z_stat_mean(514, 500, 42, 75)
    assert round(z, 3) == 2.887
    res = tool.run_test("z", z, 0.01, "right")
    assert round(res["p"], 4) == 0.0019 and res["reject"]


def test_b7_problem_25():
    t = tool.t_stat_mean(155, 150, 15, 22)
    assert round(t, 3) == 1.563
    res = tool.run_test("t", t, 0.01, "right", 21)
    assert round(res["crit"][0], 3) == 2.518
    assert not res["reject"] and not res["in_region"]


@pytest.mark.parametrize("xbar,mu0,s,n,expected", [
    (7.2, 6.9, 0.8, 15, 1.452),
    (21.7, 22.2, 2.1, 12, -0.825),
])
def test_t_statistics(xbar, mu0, s, n, expected):
    assert round(tool.t_stat_mean(xbar, mu0, s, n), 3) == expected


def test_proportion_test():
    # p-hat = 0.45, p0 = 0.5, n = 200
    z = tool.z_stat_prop(0.45, 0.5, 200)
    assert round(z, 3) == -1.414


def test_chi_square_statistic():
    assert round(tool.chi2_stat(2.5 ** 2, 3 ** 2, 25), 3) == 16.667


@pytest.mark.parametrize("stat,tail,df", [
    (1.563, "right", 21), (-0.825, "two", 11), (2.887, "two", None)])
def test_decision_matches_rejection_region(stat, tail, df):
    dist = "z" if df is None else "t"
    for alpha in (0.01, 0.02, 0.05, 0.1, 0.2, 0.5):
        res = tool.run_test(dist, stat, alpha, tail, df)
        assert res["reject"] == res["in_region"]


# ------------------------------------------------------ intervals / size ---

def test_ci_mean_z_b6_problem_4():
    _, e, lo, hi = tool.ci_mean(79.73, 2.29, 26, 0.99, sigma_known=True)
    assert (round(lo, 3), round(hi, 3)) == (78.573, 80.887)


def test_ci_mean_t():
    crit, e, lo, hi = tool.ci_mean(74.76, 4.47, 27, 0.99, sigma_known=False)
    assert round(crit, 3) == 2.779
    assert round(e, 3) == 2.390


def test_ci_prop():
    _, e, lo, hi = tool.ci_prop(0.5, 1000, 0.95)
    assert round(e, 3) == 0.031


def test_ci_variance_brackets_s2():
    _, _, lo, hi = tool.ci_variance(4.0, 20, 0.95)
    assert lo < 4.0 < hi


def test_sample_size_mean_b6_problem_7():
    _, n = tool.sample_size_mean(4.79, 3.10, 0.90)
    assert math.ceil(n) == 7


def test_sample_size_prop_no_estimate():
    _, n = tool.sample_size_prop(0.03, 0.95)
    assert math.ceil(n) == 1068


# ------------------------------------------------- original features ---

def test_summary_ci_uses_exact_t():
    # The old version used a 1.96 fallback past 30 d.f.; now it's exact.
    assert round(tool.t_critical(40), 3) == 2.021
    assert round(tool.t_critical(10), 3) == 2.228


def test_parse_numbers_reports_bad_tokens():
    nums, bad = tool.parse_numbers("4, 8 15;x 16")
    assert nums == [4, 8, 15, 16] and bad == ["x"]
