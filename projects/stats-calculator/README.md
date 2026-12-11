# Statistics Calculator

**Status:** Complete (v2.0)
**Category:** Python CLI tool
**Language:** Python 3.10+ (standard library only, no installs)

## Summary

A menu-driven command-line calculator for the statistics I use in my coursework. It started as a descriptive stats tool: you type numbers in or load them from a `.txt`/`.csv` file, and it prints the full set of results you'd normally work out by hand or on a TI-84.

Version 2 adds the inference side of the course. It works straight from summary statistics (n, x̄, s, σ, p̂), runs hypothesis tests, builds confidence intervals at any level, finds minimum sample sizes and looks up critical values and P-values. The hypothesis tests print in the same 5-part format my Math 141 assignments ask for, so the output lines up with how I write the work up.

## Usage

```bash
python stats_tool.py
```

```
Choose an option:
  1) Analyze one dataset
  2) Compare two datasets side by side
  3) Correlation & regression (paired X and Y data)
  4) Hypothesis test (mean, proportion, variance)
  5) Confidence interval or sample size
  6) Critical value / P-value lookup (z, t, chi-square)
  7) Quit
```

## Features

**1. Analyze one dataset**
- Center: mean, median, and mode
- Spread: range, sample and population variance and standard deviation, coefficient of variation
- Five-number summary and IQR (interquartile range)
- Outlier detection with the 1.5 × IQR rule
- Skewness, with a plain-English interpretation
- Standard error and a 95% t-based confidence interval for the mean
- A z-score for every value

**2. Compare two datasets.** Runs the full summary on both and reports the difference in their means.

**3. Correlation and regression**
- Pearson r with a strength label, and R²
- A t-test for whether the correlation is significant
- The least-squares regression line, plus Y predictions with a warning when you extrapolate

**4. Hypothesis tests** (new in v2)
- A mean μ: z-test when σ is known, t-test when only s is known. Takes summary stats or raw data.
- A proportion p: z-test, with the np ≥ 5 and nq ≥ 5 check.
- A variance σ² or standard deviation σ: chi-square (χ²) test.

You enter the claim the way the problem states it (for example μ > 500), and the tool works out which hypothesis is the claim, the tail of the test, and the textbook wording for the conclusion. Every test prints all 5 parts:

1. H₀ and Hₐ, with the claim marked
2. The test statistic, with the formula and numbers plugged in
3. The critical value(s), the rejection region and the P-value, plus the TI-84 function to check it with
4. The decision (reject or fail to reject H₀)
5. The conclusion about the claim

**5. Confidence intervals and sample size** (new in v2)
- Intervals for μ (z or t), p, and σ² / σ at any confidence level
- Minimum sample size to estimate μ or p, rounded up

**6. Lookup** (new in v2): critical values from α and the tail type, P-values from a test statistic, and areas under the curve, for z, t and χ² at any degrees of freedom.

## Example

B7 homework, problem 22: claim μ > 500, α = 0.01, x̄ = 514, σ = 42, n = 75.

```
1. Hypotheses
     H₀: μ ≤ 500
     Hₐ: μ > 500 (claim)

2. Test statistic
     z = (x̄ − μ) / (σ/√n) = (514 − 500) / (42/√75) = 2.887

3. Critical value(s) and P-value
     z₀ = 2.326  (right-tailed, α = 0.01)
     (normal table, 2 decimals: 2.33)
     Rejection region: z > 2.326
     P-value = 0.0019

4. Decision
     z = 2.887 is in the rejection region, and P = 0.0019 ≤ α = 0.01.
     Reject H₀ (μ ≤ 500).

5. Conclusion
     There is enough evidence at the 1% level of significance to support the claim.
```

## How it works

I wanted to keep the no-install design, so instead of pulling in SciPy, the tool computes the normal, t and chi-square distributions itself with Python's `math` module:

- **Normal:** area from the error function (`math.erfc`).
- **t:** area from the regularized incomplete beta function, evaluated with a continued fraction.
- **Chi-square:** area from the regularized incomplete gamma function (a series for small values, a continued fraction for large ones).
- **Critical values:** found by bisection on those areas, so any α and any degrees of freedom work. That means no printed table to run out of rows.

This also fixed a shortcut in v1, which only had a 95% t-table up to 30 degrees of freedom and used 1.96 for anything past that.

## Testing

```bash
pip install pytest scipy   # only needed to run the tests
python -m pytest tests
```

There are 243 tests. They cover:
- **SciPy agreement:** the distribution functions match SciPy across a spread of values and degrees of freedom (to about 1e-8 or better).
- **Table values:** critical values match the textbook tables.
- **Hypothesis setup:** the claim and tail logic works for every operator.
- **Conclusion wording:** all four reject/fail-to-reject and claim combinations come out right.
- **Homework problems:** worked problems from my B6 and B7 assignments give the answers I got by hand and on the TI-84.

## Design choices

- **Standard library only,** so it runs on any machine with Python and needs no dependencies. SciPy is only used to check the math in the tests.
- **Forgiving input:** it accepts commas, spaces or semicolons, skips non-numeric entries and reports what it skipped. Percentages like 95 or 3% are converted automatically.
- **Explains its results:** labels like "skewed right" and "strong positive," the formula with numbers plugged in, and the claim-based conclusion help with understanding, not just calculation.
- **Follows my course's rounding:** test statistics and critical values are shown to 3 decimals and P-values to 4, with z critical values also shown to 2 decimals for comparing against the normal table.

## Changelog

- **v2.0 (December 2026):** added hypothesis tests (mean, proportion, variance/standard deviation), confidence intervals at any level, sample size, critical value and P-value lookup, built-in z/t/χ² distributions, exact t critical values in the dataset summary and correlation test, and a test suite.
- **v1.0 (October 2026):** descriptive statistics, two-dataset comparison, correlation and regression.
