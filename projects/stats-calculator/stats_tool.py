#!/usr/bin/env python3
"""
stats_tool.py - A simple statistics calculator.

Enter numbers by typing them (separated by commas or spaces) or by loading
a .txt/.csv file. The program prints the results you'd typically need:
descriptive statistics, spread, quartiles, outliers, a 95% confidence
interval, and (for two variables) correlation and linear regression.

It also works from summary statistics (n, x-bar, s, sigma, p-hat) for the
inference problems in an intro stats course:
  - hypothesis tests for a mean (z or t), a proportion (z), and a
    variance or standard deviation (chi-square), printed in the standard
    5-part format (hypotheses, test statistic, critical value and P-value,
    decision, conclusion)
  - confidence intervals at any level, and minimum sample size
  - critical value and P-value lookup for z, t and chi-square

Uses only Python's standard library, so no installs are needed. The normal,
t and chi-square distributions are computed directly (see the
"distributions" section), so there are no printed tables to run out of.
Run it with:  python stats_tool.py
"""

import math
import os
import re
import statistics as st

# ------------------------------------------------------- distributions ---
# The normal, t and chi-square distributions, built from the math module.
# CDFs (area to the left) use the error function and the regularized
# incomplete beta and gamma functions. Inverses (critical values) are found
# by bisection on the CDF, which is slow by math-library standards but still
# instant here and accurate to far more decimals than a printed table.

def norm_cdf(z):
    """Area under the standard normal curve to the left of z."""
    return 0.5 * math.erfc(-z / math.sqrt(2))


def _betacf(a, b, x):
    """Continued fraction for the incomplete beta function (Lentz's method)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 500):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return h


def betainc(a, b, x):
    """Regularized incomplete beta function I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                     + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1 - front * _betacf(b, a, 1 - x) / b


def gammainc(a, x):
    """Regularized lower incomplete gamma function P(a, x)."""
    if x <= 0:
        return 0.0
    log_front = -x + a * math.log(x) - math.lgamma(a)
    if x < a + 1:                       # series converges fast here
        term = total = 1 / a
        ap = a
        for _ in range(1000):
            ap += 1
            term *= x / ap
            total += term
            if abs(term) < abs(total) * 1e-16:
                break
        return total * math.exp(log_front)
    tiny = 1e-300                       # continued fraction for the upper tail
    b = x + 1 - a
    c, d = 1 / tiny, 1 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1 / (d if abs(d) > tiny else tiny)
        c = b + an / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-16:
            break
    return 1 - math.exp(log_front) * h


def t_cdf(t, df):
    """Area under the t-distribution (df degrees of freedom) left of t."""
    t2 = t * t
    if t2 < df:     # near the center, use the complementary form for accuracy
        tail = 0.5 * (1 - betainc(0.5, df / 2, t2 / (df + t2)))
    else:
        tail = 0.5 * betainc(df / 2, 0.5, df / (df + t2))
    return 1 - tail if t >= 0 else tail


def chi2_cdf(x, df):
    """Area under the chi-square distribution left of x."""
    return gammainc(df / 2, x / 2)


def _invert(cdf, p, lo, hi):
    """Find x with cdf(x) = p by bisection (cdf must be increasing)."""
    while cdf(hi) < p:                  # widen the bracket if needed
        hi *= 2
    for _ in range(200):
        mid = (lo + hi) / 2
        if cdf(mid) < p:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-12:
            break
    return (lo + hi) / 2


def norm_ppf(p):
    """z with area p to its left (inverse of norm_cdf)."""
    return _invert(norm_cdf, p, -40.0, 40.0)


def t_ppf(p, df):
    """t with area p to its left."""
    return _invert(lambda t: t_cdf(t, df), p, -1e4, 1e4)


def chi2_ppf(p, df):
    """Chi-square value with area p to its left."""
    return _invert(lambda x: chi2_cdf(x, df), p, 0.0, max(10.0, 10 * df))


# The three distributions behind one interface, so the test code below can
# treat z, t and chi-square the same way.
def dist_cdf(dist, x, df=None):
    return {"z": lambda: norm_cdf(x), "t": lambda: t_cdf(x, df),
            "chi2": lambda: chi2_cdf(x, df)}[dist]()


def dist_ppf(dist, p, df=None):
    return {"z": lambda: norm_ppf(p), "t": lambda: t_ppf(p, df),
            "chi2": lambda: chi2_ppf(p, df)}[dist]()


def critical_values(dist, alpha, tail, df=None):
    """Critical value(s) for a test. tail is 'left', 'right' or 'two'.
    One-tailed tests have one critical value; two-tailed tests have two."""
    if tail == "left":
        return [dist_ppf(dist, alpha, df)]
    if tail == "right":
        return [dist_ppf(dist, 1 - alpha, df)]
    return [dist_ppf(dist, alpha / 2, df), dist_ppf(dist, 1 - alpha / 2, df)]


def p_value(dist, stat, tail, df=None):
    """P-value of a test statistic. For a two-tailed test this is twice the
    area in the tail the statistic falls in (also right for chi-square,
    which isn't symmetric)."""
    left = dist_cdf(dist, stat, df)
    if tail == "left":
        return left
    if tail == "right":
        return 1 - left
    return min(1.0, 2 * min(left, 1 - left))


# ---------------------------------------------------------------- input ---

def parse_numbers(text):
    """Turn a string like '4, 8 15;16' into a list of floats.
    Returns (numbers, bad_tokens) so the user can see what was skipped."""
    numbers, bad = [], []
    for token in re.split(r"[,\s;]+", text.strip()):
        if not token:
            continue
        try:
            numbers.append(float(token))
        except ValueError:
            bad.append(token)
    return numbers, bad


def get_dataset(label="data"):
    """Ask the user for numbers, either typed in or from a file."""
    while True:
        print(f"\nEnter your {label}:")
        print("  - type numbers separated by commas or spaces, or")
        print("  - type the path to a .txt or .csv file")
        raw = input("> ").strip().strip('"')

        if os.path.isfile(raw):
            with open(raw, encoding="utf-8") as f:
                raw = f.read()
            print(f"  Loaded file.")

        numbers, bad = parse_numbers(raw)
        if bad:
            print(f"  Skipped non-numeric entries: {', '.join(bad[:10])}"
                  + (" ..." if len(bad) > 10 else ""))
        if len(numbers) >= 2:
            print(f"  Read {len(numbers)} values.")
            return numbers
        print("  Need at least 2 numbers. Try again.")


# ------------------------------------------------------------- helpers ---

def fmt(x):
    """Format a number neatly: whole numbers without decimals, others to 4."""
    if isinstance(x, float) and x.is_integer():
        return f"{int(x):,}"
    return f"{x:,.4f}"


def t_critical(df, conf=0.95):
    """Two-tailed t critical value for confidence level conf."""
    return t_ppf((1 + conf) / 2, df)


def skewness(data):
    """Adjusted sample skewness. ~0 = symmetric, >0 = long right tail,
    <0 = long left tail."""
    n = len(data)
    if n < 3:
        return None
    mean, sd = st.mean(data), st.stdev(data)
    if sd == 0:
        return 0.0
    m3 = sum((x - mean) ** 3 for x in data) / n
    m2 = sum((x - mean) ** 2 for x in data) / n
    g1 = m3 / m2 ** 1.5
    return math.sqrt(n * (n - 1)) / (n - 2) * g1


def describe_skew(s):
    if s is None:
        return "n/a (need 3+ values)"
    if abs(s) < 0.5:
        shape = "roughly symmetric"
    elif s > 0:
        shape = "skewed right (long tail of high values)"
    else:
        shape = "skewed left (long tail of low values)"
    return f"{fmt(s)}  -> {shape}"


# ------------------------------------------------------------ analysis ---

def summarize(data, title="RESULTS"):
    """Print the standard descriptive statistics for one dataset."""
    n = len(data)
    s = sorted(data)
    mean = st.mean(data)
    median = st.median(data)
    modes = st.multimode(data)
    sample_sd = st.stdev(data)
    pop_sd = st.pstdev(data)
    q1, q2, q3 = st.quantiles(data, n=4, method="inclusive")
    iqr = q3 - q1
    low_fence, high_fence = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    outliers = [x for x in s if x < low_fence or x > high_fence]
    se = sample_sd / math.sqrt(n)
    margin = t_critical(n - 1) * se

    print("\n" + "=" * 52)
    print(f" {title}")
    print("=" * 52)

    print("\nCENTER")
    print(f"  Count (n)             {n}")
    print(f"  Sum                   {fmt(sum(data))}")
    print(f"  Mean                  {fmt(mean)}")
    print(f"  Median                {fmt(median)}")
    if len(modes) == n:
        print("  Mode                  none (every value appears once)")
    else:
        print(f"  Mode                  {', '.join(fmt(m) for m in modes)}")

    print("\nSPREAD")
    print(f"  Minimum               {fmt(s[0])}")
    print(f"  Maximum               {fmt(s[-1])}")
    print(f"  Range                 {fmt(s[-1] - s[0])}")
    print(f"  Variance (sample)     {fmt(st.variance(data))}")
    print(f"  Std dev  (sample)     {fmt(sample_sd)}")
    print(f"  Variance (population) {fmt(st.pvariance(data))}")
    print(f"  Std dev  (population) {fmt(pop_sd)}")
    if mean != 0:
        print(f"  Coeff. of variation   {fmt(sample_sd / abs(mean) * 100)}%")

    print("\nFIVE-NUMBER SUMMARY")
    print(f"  Min / Q1 / Median / Q3 / Max")
    print(f"  {fmt(s[0])} / {fmt(q1)} / {fmt(q2)} / {fmt(q3)} / {fmt(s[-1])}")
    print(f"  IQR                   {fmt(iqr)}")

    print("\nOUTLIERS (1.5 x IQR rule)")
    print(f"  Fences                below {fmt(low_fence)} or above {fmt(high_fence)}")
    print(f"  Outliers              "
          + (", ".join(fmt(x) for x in outliers) if outliers else "none"))

    print("\nSHAPE")
    print(f"  Skewness              {describe_skew(skewness(data))}")

    print("\nINFERENCE")
    print(f"  Standard error        {fmt(se)}")
    print(f"  95% CI for the mean   {fmt(mean - margin)} to {fmt(mean + margin)}")

    print("\nZ-SCORES (how many std devs each value is from the mean)")
    if sample_sd == 0:
        print("  n/a (all values are identical)")
    else:
        shown = data if n <= 20 else data[:20]
        for x in shown:
            print(f"  {fmt(x):>14}  ->  z = {fmt((x - mean) / sample_sd)}")
        if n > 20:
            print(f"  ... ({n - 20} more not shown)")
    print()


def correlate(x, y):
    """Print correlation and a least-squares regression line for paired data."""
    if len(x) != len(y):
        print(f"\n  The two lists must be the same length "
              f"(got {len(x)} and {len(y)}).")
        return
    if st.pstdev(x) == 0 or st.pstdev(y) == 0:
        print("\n  One list has no variation, so correlation is undefined.")
        return

    n = len(x)
    r = st.correlation(x, y)
    slope, intercept = st.linear_regression(x, y)

    # t-test for whether the correlation is significantly different from 0
    if n > 2 and abs(r) < 1:
        t_stat = r * math.sqrt((n - 2) / (1 - r ** 2))
        significant = abs(t_stat) > t_critical(n - 2)
    else:
        t_stat, significant = None, abs(r) == 1

    strength = abs(r)
    if strength >= 0.8:
        word = "very strong"
    elif strength >= 0.6:
        word = "strong"
    elif strength >= 0.4:
        word = "moderate"
    elif strength >= 0.2:
        word = "weak"
    else:
        word = "very weak / none"
    direction = "positive" if r > 0 else "negative"

    print("\n" + "=" * 52)
    print(" CORRELATION & REGRESSION (X vs Y)")
    print("=" * 52)
    print(f"\n  Pairs (n)             {n}")
    print(f"  Pearson r             {fmt(r)}  -> {word} {direction}")
    print(f"  R-squared             {fmt(r ** 2)}  "
          f"({fmt(r ** 2 * 100)}% of Y's variation explained by X)")
    if t_stat is not None:
        print(f"  t statistic           {fmt(t_stat)}  (df = {n - 2})")
    print(f"  Significant at 5%?    {'yes' if significant else 'no'}")
    sign = "+" if intercept >= 0 else "-"
    print(f"\n  Regression line       y = {fmt(slope)}x {sign} {fmt(abs(intercept))}")
    print(f"  Slope meaning         each +1 in X changes Y by {fmt(slope)}")

    guess = input("\n  Enter an X value to predict Y (or press Enter to skip): ").strip()
    if guess:
        try:
            gx = float(guess)
            print(f"  Predicted Y at X = {fmt(gx)}:  {fmt(slope * gx + intercept)}")
            if not min(x) <= gx <= max(x):
                print("  (Careful: that X is outside your data's range, "
                      "so the prediction is less reliable.)")
        except ValueError:
            print("  Not a number, skipped.")
    print()


# ----------------------------------------------------------- inference ---
# Hypothesis tests, confidence intervals and sample sizes, worked from
# summary statistics. The math functions return plain numbers (so they can
# be tested); the report functions turn them into the 5-part write-up.

# How each claim symbol is written, and its complement.
SYMBOLS = {"=": "=", "!=": "≠", "<": "<", "<=": "≤",
           ">": ">", ">=": "≥"}
COMPLEMENT = {"=": "!=", "!=": "=", "<": ">=", ">=": "<",
              ">": "<=", "<=": ">"}
PARAM_NAMES = {"mu": "μ", "p": "p", "sigma": "σ",
               "var": "σ²"}


def r3(x):
    """Round to 3 decimals, the course default for test statistics."""
    return f"{x:.3f}"


def r4(x):
    """Round to 4 decimals, the course default for areas and P-values."""
    return f"{x:.4f}"


def set_up_hypotheses(op, value):
    """From the claim's operator, work out H0, Ha, the tail and which one
    is the claim. A claim containing equality (=, <=, >=) is H0; a strict
    one (!=, <, >) is Ha. Returns (h0_op, ha_op, tail, claim_is_h0)."""
    if op not in COMPLEMENT:
        raise ValueError(f"unknown operator {op!r}")
    claim_is_h0 = op in ("=", "<=", ">=")
    h0_op = op if claim_is_h0 else COMPLEMENT[op]
    ha_op = COMPLEMENT[h0_op]
    tail = {"!=": "two", "<": "left", ">": "right"}[ha_op]
    return h0_op, ha_op, tail, claim_is_h0


def conclusion(claim_is_h0, reject, alpha):
    """The textbook (section 7.1) wording for the conclusion about a claim."""
    level = f"{alpha * 100:g}%"
    enough = "enough" if reject else "not enough"
    action = "reject" if claim_is_h0 else "support"
    return (f"There is {enough} evidence at the {level} level of "
            f"significance to {action} the claim.")


def z_stat_mean(xbar, mu0, sigma, n):
    return (xbar - mu0) / (sigma / math.sqrt(n))


def t_stat_mean(xbar, mu0, s, n):
    return (xbar - mu0) / (s / math.sqrt(n))


def z_stat_prop(phat, p0, n):
    return (phat - p0) / math.sqrt(p0 * (1 - p0) / n)


def chi2_stat(s2, var0, n):
    return (n - 1) * s2 / var0


def run_test(dist, stat, alpha, tail, df=None):
    """Critical values, P-value and decision for a computed test statistic.
    The decision uses the P-value (reject when P <= alpha); it always agrees
    with the rejection-region check, which is reported too."""
    crit = critical_values(dist, alpha, tail, df)
    p = p_value(dist, stat, tail, df)
    if tail == "left":
        in_region = stat < crit[0]
    elif tail == "right":
        in_region = stat > crit[0]
    else:
        in_region = stat < crit[0] or stat > crit[1]
    return {"crit": crit, "p": p, "reject": p <= alpha,
            "in_region": in_region}


def region_text(var, crit, tail):
    c = [r3(v) for v in crit]
    if tail == "left":
        return f"{var} < {c[0]}"
    if tail == "right":
        return f"{var} > {c[0]}"
    return f"{var} < {c[0]} or {var} > {c[1]}"


def report_test(param, value, op, alpha, dist, stat, df, formula,
                notes=(), calculator=None):
    """Print a hypothesis test in the 5-part format and return the result."""
    h0_op, ha_op, tail, claim_is_h0 = set_up_hypotheses(op, value)
    res = run_test(dist, stat, alpha, tail, df)
    sym = PARAM_NAMES[param]
    var = {"z": "z", "t": "t", "chi2": "χ²"}[dist]
    tag0 = " (claim)" if claim_is_h0 else ""
    taga = "" if claim_is_h0 else " (claim)"
    h0 = f"{sym} {SYMBOLS[h0_op]} {value:g}"
    tail_word = {"left": "left-tailed", "right": "right-tailed",
                 "two": "two-tailed"}[tail]
    test_word = {"z": "z-test", "t": "t-test", "chi2": "chi-square test"}[dist]

    print("\n" + "=" * 60)
    print(f" HYPOTHESIS TEST  ({tail_word} {test_word}, α = {alpha:g})")
    print("=" * 60)
    for line in notes:
        print(f"  Note: {line}")
    print("\n1. Hypotheses")
    print(f"     H₀: {h0}{tag0}")
    print(f"     Hₐ: {sym} {SYMBOLS[ha_op]} {value:g}{taga}")
    print("\n2. Test statistic")
    print(f"     {var} = {formula} = {r3(stat)}")
    print("\n3. Critical value(s) and P-value")
    df_text = f", d.f. = {df}" if df is not None else ""
    crits = " and ".join(r3(v) for v in res["crit"])
    print(f"     {var}₀ = {crits}  ({tail_word}, α = {alpha:g}{df_text})")
    if dist == "z":
        table = " and ".join(f"{v:.2f}" for v in res["crit"])
        print(f"     (normal table, 2 decimals: {table})")
    print(f"     Rejection region: {region_text(var, res['crit'], tail)}")
    print(f"     P-value = {r4(res['p'])}")
    if calculator:
        print(f"     TI-84: {calculator}")
    print("\n4. Decision")
    where = "is" if res["in_region"] else "is not"
    compare = "≤" if res["reject"] else ">"
    print(f"     {var} = {r3(stat)} {where} in the rejection region, "
          f"and P = {r4(res['p'])} {compare} α = {alpha:g}.")
    verb = "Reject" if res["reject"] else "Fail to reject"
    print(f"     {verb} H₀ ({h0}).")
    print("\n5. Conclusion")
    print(f"     {conclusion(claim_is_h0, res['reject'], alpha)}")
    print()
    res.update(tail=tail, claim_is_h0=claim_is_h0, stat=stat)
    return res


def ci_mean(xbar, sd, n, conf, sigma_known):
    """Confidence interval for a mean. Returns (crit, E, low, high)."""
    if sigma_known:
        crit = norm_ppf((1 + conf) / 2)
    else:
        crit = t_ppf((1 + conf) / 2, n - 1)
    e = crit * sd / math.sqrt(n)
    return crit, e, xbar - e, xbar + e


def ci_prop(phat, n, conf):
    crit = norm_ppf((1 + conf) / 2)
    e = crit * math.sqrt(phat * (1 - phat) / n)
    return crit, e, phat - e, phat + e


def ci_variance(s2, n, conf):
    """Confidence interval for a variance. Returns (chi2_R, chi2_L, low, high);
    take square roots of low and high for the standard deviation."""
    chi_r = chi2_ppf((1 + conf) / 2, n - 1)
    chi_l = chi2_ppf((1 - conf) / 2, n - 1)
    return chi_r, chi_l, (n - 1) * s2 / chi_r, (n - 1) * s2 / chi_l


def sample_size_mean(sigma, e, conf):
    zc = norm_ppf((1 + conf) / 2)
    return zc, (zc * sigma / e) ** 2


def sample_size_prop(e, conf, phat=0.5):
    zc = norm_ppf((1 + conf) / 2)
    return zc, phat * (1 - phat) * (zc / e) ** 2


# ----------------------------------------------------- inference input ---

def ask_number(prompt, check=None, err="Please enter a valid number."):
    """Ask until the user types a number that passes check."""
    while True:
        raw = input(f"  {prompt}: ").strip()
        try:
            x = float(raw)
        except ValueError:
            print(f"  {err}")
            continue
        if check is None or check(x):
            return x
        print(f"  {err}")


def ask_int(prompt, minimum=2):
    x = ask_number(prompt, lambda v: v.is_integer() and v >= minimum,
                   f"Please enter a whole number of at least {minimum}.")
    return int(x)


def ask_choice(prompt, options):
    """options: list of (key, label). Returns the chosen key."""
    print(f"\n{prompt}")
    for i, (_, label) in enumerate(options, 1):
        print(f"  {i}) {label}")
    while True:
        raw = input("> ").strip()
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1][0]
        print(f"  Please enter a number from 1 to {len(options)}.")


def ask_alpha():
    return ask_number("Level of significance α (e.g. 0.05)",
                      lambda a: 0 < a < 1, "α must be between 0 and 1.")


def ask_conf():
    c = ask_number("Confidence level (e.g. 0.95 or 95)",
                   lambda v: 0 < v < 100 and v != 1,
                   "Enter a level like 0.95 or 95.")
    return c / 100 if c > 1 else c


def ask_claim(param):
    sym = PARAM_NAMES[param]
    op = ask_choice(f"What does the claim say about {sym}?",
                    [(k, f"{sym} {SYMBOLS[k]} value") for k in
                     ("=", "!=", "<", "<=", ">", ">=")])
    value = ask_number(f"The claimed value of {sym}")
    return op, value


def ask_mean_stats():
    """Sample mean, sd, n and whether sigma is known, typed or from data."""
    source = ask_choice("Do you have the raw data or summary statistics?",
                        [("summary", "Summary statistics (n, x̄, s or σ)"),
                         ("raw", "Raw data values")])
    if source == "raw":
        data = get_dataset()
        n, xbar = len(data), st.mean(data)
        print(f"  n = {n}, x̄ = {r3(xbar)}, s = {r3(st.stdev(data))}")
        known = ask_choice("Is the population standard deviation σ known?",
                           [(False, "No, use the sample s (t-test)"),
                            (True, "Yes, I'll enter σ (z-test)")])
        sd = ask_number("σ", lambda v: v > 0) if known else st.stdev(data)
        return n, xbar, sd, known
    n = ask_int("Sample size n")
    xbar = ask_number("Sample mean x̄")
    known = ask_choice("Which standard deviation do you have?",
                       [(True, "Population σ (known) -> z"),
                        (False, "Sample s only -> t")])
    sd = ask_number("σ" if known else "s", lambda v: v > 0,
                    "The standard deviation must be positive.")
    return n, xbar, sd, known


def test_mean():
    n, xbar, sd, known = ask_mean_stats()
    op, mu0 = ask_claim("mu")
    alpha = ask_alpha()
    sd_name = "σ" if known else "s"
    formula = (f"(x̄ − μ) / ({sd_name}/√n) = "
               f"({xbar:g} − {mu0:g}) / ({sd:g}/√{n})")
    notes = []
    if known and n < 30:
        notes.append("n < 30, so the z-test assumes the population is normal.")
    if not known and n < 30:
        notes.append("n < 30, so the t-test assumes the population is normal.")
    _, ha_op, _, _ = set_up_hypotheses(op, mu0)
    ineq = {"!=": "≠μ₀", "<": "<μ₀",
            ">": ">μ₀"}[ha_op]
    if known:
        stat = z_stat_mean(xbar, mu0, sd, n)
        calc = (f"STAT > TESTS > Z-Test (Stats): μ₀={mu0:g}, "
                f"σ={sd:g}, x̄={xbar:g}, n={n}, μ:{ineq}")
        report_test("mu", mu0, op, alpha, "z", stat, None, formula, notes, calc)
    else:
        stat = t_stat_mean(xbar, mu0, sd, n)
        calc = (f"STAT > TESTS > T-Test (Stats): μ₀={mu0:g}, "
                f"x̄={xbar:g}, Sx={sd:g}, n={n}, μ:{ineq}")
        report_test("mu", mu0, op, alpha, "t", stat, n - 1, formula, notes, calc)


def ask_phat():
    n = ask_int("Sample size n")
    how = ask_choice("How is the sample result given?",
                     [("x", "Number of successes x"),
                      ("p", "Sample proportion p̂ (or a percent)")])
    if how == "x":
        x = ask_number("x", lambda v: 0 <= v <= n and v.is_integer(),
                       f"x must be a whole number from 0 to {n}.")
        return n, x / n
    p = ask_number("p̂", lambda v: 0 <= v <= 100)
    return n, (p / 100 if p > 1 else p)


def test_prop():
    n, phat = ask_phat()
    op, p0 = ask_claim("p")
    if not 0 < p0 < 1:
        p0 = p0 / 100
    alpha = ask_alpha()
    notes = [f"p̂ = {r3(phat)}."]
    np0, nq0 = n * p0, n * (1 - p0)
    if np0 < 5 or nq0 < 5:
        notes.append(f"np = {np0:g} and nq = {nq0:g}; both need to be at "
                     "least 5 for the normal approximation, so this z-test "
                     "isn't valid.")
    else:
        notes.append(f"np = {np0:g} ≥ 5 and nq = {nq0:g} ≥ 5, "
                     "so the normal approximation applies.")
    formula = (f"(p̂ − p) / √(pq/n) = ({r3(phat)} − {p0:g})"
               f" / √({p0:g}·{1 - p0:g}/{n})")
    stat = z_stat_prop(phat, p0, n)
    report_test("p", p0, op, alpha, "z", stat, None, formula, notes,
                "STAT > TESTS > 1-PropZTest")


def test_variance():
    param = ask_choice("Is the claim about the variance or standard deviation?",
                       [("var", "Variance σ²"),
                        ("sigma", "Standard deviation σ")])
    n = ask_int("Sample size n")
    given = ask_choice("Which sample value do you have?",
                       [("s", "Sample standard deviation s"),
                        ("s2", "Sample variance s²")])
    v = ask_number(given == "s" and "s" or "s²", lambda x: x > 0)
    s2 = v * v if given == "s" else v
    op, value = ask_claim(param)
    alpha = ask_alpha()
    var0 = value * value if param == "sigma" else value
    formula = (f"(n − 1)s² / σ² = ({n} − 1)({r3(s2)}) "
               f"/ {var0:g}")
    notes = ["The chi-square test assumes the population is normal."]
    report_test(param, value, op, alpha, "chi2", chi2_stat(s2, var0, n),
                n - 1, formula, notes)


def hypothesis_menu():
    kind = ask_choice("Test a claim about:",
                      [("mean", "A mean μ (z-test or t-test)"),
                       ("prop", "A proportion p (z-test)"),
                       ("var", "A variance σ² or standard deviation "
                        "σ (chi-square test)")])
    {"mean": test_mean, "prop": test_prop, "var": test_variance}[kind]()


def interval_menu():
    kind = ask_choice("What do you need?",
                      [("mean", "Confidence interval for a mean μ"),
                       ("prop", "Confidence interval for a proportion p"),
                       ("var", "Confidence interval for σ² and σ"),
                       ("n_mean", "Minimum sample size to estimate μ"),
                       ("n_prop", "Minimum sample size to estimate p")])
    print()
    if kind == "mean":
        n, xbar, sd, known = ask_mean_stats()
        conf = ask_conf()
        crit, e, lo, hi = ci_mean(xbar, sd, n, conf, known)
        name = "z_c" if known else f"t_c (d.f. = {n - 1})"
        sd_name = "σ" if known else "s"
        print(f"\n  {name} = {r3(crit)}")
        print(f"  E = {name.split()[0]} · {sd_name}/√n = "
              f"{r3(crit)} · {sd:g}/√{n} = {r3(e)}")
        print(f"  {conf * 100:g}% CI: x̄ ± E = {xbar:g} ± {r3(e)}"
              f"  ->  ({r3(lo)}, {r3(hi)})")
        print(f"  TI-84: STAT > TESTS > {'ZInterval' if known else 'TInterval'}\n")
    elif kind == "prop":
        n, phat = ask_phat()
        conf = ask_conf()
        crit, e, lo, hi = ci_prop(phat, n, conf)
        print(f"\n  p̂ = {r3(phat)}, q̂ = {r3(1 - phat)}")
        if n * phat < 5 or n * (1 - phat) < 5:
            print("  Note: np̂ or nq̂ is under 5, so the normal "
                  "approximation isn't valid.")
        print(f"  z_c = {r3(crit)}")
        print(f"  E = z_c · √(p̂q̂/n) = {r3(e)}")
        print(f"  {conf * 100:g}% CI: ({r3(lo)}, {r3(hi)})")
        print("  TI-84: STAT > TESTS > 1-PropZInt\n")
    elif kind == "var":
        n = ask_int("Sample size n")
        s = ask_number("Sample standard deviation s", lambda v: v > 0)
        conf = ask_conf()
        chi_r, chi_l, lo, hi = ci_variance(s * s, n, conf)
        print(f"\n  d.f. = {n - 1}: χ²_R = {r3(chi_r)}, "
              f"χ²_L = {r3(chi_l)}")
        print(f"  {conf * 100:g}% CI for σ²: ({r3(lo)}, {r3(hi)})")
        print(f"  {conf * 100:g}% CI for σ:  ({r3(math.sqrt(lo))}, "
              f"{r3(math.sqrt(hi))})\n")
    elif kind == "n_mean":
        sigma = ask_number("Population standard deviation σ", lambda v: v > 0)
        e = ask_number("Margin of error E", lambda v: v > 0)
        conf = ask_conf()
        zc, n = sample_size_mean(sigma, e, conf)
        print(f"\n  n = (z_c · σ / E)² = ({r3(zc)} · {sigma:g}"
              f" / {e:g})² = {r3(n)}")
        print(f"  Round up: n = {math.ceil(n - 1e-9)}\n")
    else:
        e = ask_number("Margin of error E (e.g. 0.03 or 3 for 3%)", lambda v: v > 0)
        e = e / 100 if e >= 1 else e
        conf = ask_conf()
        has = ask_choice("Is there a preliminary estimate p̂?",
                         [(False, "No, use p̂ = 0.5"), (True, "Yes")])
        phat = ask_number("p̂", lambda v: 0 < v < 1) if has else 0.5
        zc, n = sample_size_prop(e, conf, phat)
        print(f"\n  n = p̂q̂(z_c / E)² = {phat:g}·{1 - phat:g}"
              f"·({r3(zc)} / {e:g})² = {r3(n)}")
        print(f"  Round up: n = {math.ceil(n - 1e-9)}\n")


def lookup_menu():
    dist = ask_choice("Which distribution?",
                      [("z", "Standard normal (z)"), ("t", "t"),
                       ("chi2", "Chi-square (χ²)")])
    df = ask_int("Degrees of freedom (n − 1)", 1) if dist != "z" else None
    task = ask_choice("Find:",
                      [("crit", "Critical value(s) from α and the tail"),
                       ("p", "P-value from a test statistic"),
                       ("area", "Area to the left of a value")])
    var = {"z": "z", "t": "t", "chi2": "χ²"}[dist]
    if task == "area":
        x = ask_number(f"{var} value")
        left = dist_cdf(dist, x, df)
        print(f"\n  Area left of {var} = {x:g}:  {r4(left)}")
        print(f"  Area right:             {r4(1 - left)}\n")
        return
    tail = ask_choice("Type of test:", [("left", "Left-tailed"),
                                        ("right", "Right-tailed"),
                                        ("two", "Two-tailed")])
    if task == "crit":
        alpha = ask_alpha()
        crit = critical_values(dist, alpha, tail, df)
        print(f"\n  {var}₀ = " + " and ".join(r3(v) for v in crit))
        if dist == "z":
            print("  (normal table, 2 decimals: "
                  + " and ".join(f"{v:.2f}" for v in crit) + ")")
        print(f"  Rejection region: {region_text(var, crit, tail)}\n")
    else:
        x = ask_number(f"Test statistic {var}")
        print(f"\n  P-value = {r4(p_value(dist, x, tail, df))}\n")


# ---------------------------------------------------------------- menu ---

def main():
    print("\n  STATISTICS CALCULATOR")
    while True:
        print("\nChoose an option:")
        print("  1) Analyze one dataset")
        print("  2) Compare two datasets side by side")
        print("  3) Correlation & regression (paired X and Y data)")
        print("  4) Hypothesis test (mean, proportion, variance)")
        print("  5) Confidence interval or sample size")
        print("  6) Critical value / P-value lookup (z, t, chi-square)")
        print("  7) Quit")
        choice = input("> ").strip()

        if choice == "1":
            summarize(get_dataset())
        elif choice == "2":
            a = get_dataset("first dataset (A)")
            b = get_dataset("second dataset (B)")
            summarize(a, "DATASET A")
            summarize(b, "DATASET B")
            diff = st.mean(a) - st.mean(b)
            print(f"Difference in means (A - B): {fmt(diff)}\n")
        elif choice == "3":
            x = get_dataset("X values")
            y = get_dataset("Y values (same order and count as X)")
            correlate(x, y)
        elif choice == "4":
            hypothesis_menu()
        elif choice == "5":
            interval_menu()
        elif choice == "6":
            lookup_menu()
        elif choice in ("7", "q", "quit", "exit"):
            print("Goodbye.")
            break
        else:
            print("  Please enter a number from 1 to 7.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye.")
