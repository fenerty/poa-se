# Could a switch in hospital order explain August’s unusual intervals?

Austin P. Fenerty · Present on Admission: Standard Error

**It reproduces part of the pattern.** In August, keeping each hospital’s modeled width with its own record gave a correlation of **−0.003** with the published widths. Assigning those same widths by score rank instead gave **+0.773**. In May, keeping widths with their own records was the stronger match.

This tests one possible explanation for [the withdrawn Medicare hip and knee comparisons](benchmark.md). The diagnostic produces no hospital ratings. It cannot identify which code CMS ran.

## Why try score rank?

In the [2026 Hospital IQR R pack](https://qualitynet.cms.gov/files/6a836358019f38352002faf9?filename=2026-Mortality-Complication-IQR.zip), the logistic bootstrap resamples hospitals, sorts them by provider ID, and assigns sequential sample IDs. It then joins a random adjustment to each sampled hospital. The revision note describes a change in how that join recovers the sample ID. See `4_modeling_v2026_final.r`, lines 13–16 and 407–468, in [the source walkthrough](benchmark.md#check-the-source).

With the documented [lme4 conversion](https://github.com/cran/lme4/blob/1.1-37/R/lmer.R#L2376-L2417), [R factor codes](https://stat.ethz.ch/R-manual/R-patched/library/base/html/factor.html) can follow the rank of a fitted hospital effect. Using a code in place of its label could give the first hospital in sample order the uncertainty associated with the lowest fitted effect, the second hospital the next lowest, and so on.

We lack the fitted effects. The published risk-standardized rate supplies a rough ordering for a sensitivity test. Rounding, risk adjustment, and refitting on each resample can all change the actual order.

## What would we expect to see?

If earlier relationships persisted, a hospital’s own volume and score should help predict the width of its interval. If rank determined who received each adjustment, the positions of records in the file might become informative instead. These are Pearson correlations across hospitals between published log widths and the mean widths assigned by each method. A higher value means the patterns move together. It says nothing about whether the levels agree.

| Assignment in each draw | May 2026 using April 2025 | August 2026 using May 2026 | August 2026 using April 2025 |
| --- | ---: | ---: | ---: |
| Each record keeps its own width | +0.948 | −0.003 | −0.003 |
| Lowest score first | −0.028 | +0.773 | +0.773 |
| Highest score first | −0.058 | +0.416 | +0.414 |
| Random shuffle | +0.006 | +0.027 | +0.027 |
| Sample ID sorted as text | −0.023 | +0.348 | +0.349 |
| Inverse of that text order | −0.043 | +0.078 | +0.080 |

The text-order checks test a different mistake, such as putting ID 10 before ID 2. A fresh random shuffle on each draw assigns nearly the same average width to every record, so its small correlation is sensitive to the seed. The May comparison checks whether this test always favors rank order. Its historical measurement windows overlap, so it offers limited independent validation.

## Where does the explanation fall short?

The rank assignment captures relatively narrow intervals near the beginning of the August file and broader intervals toward the middle. It **understates both the average width and the variation across hospitals**. In the May-trained test, the observed mean log width was 1.226 and its standard deviation was 0.091. The simulated values were 1.103 and 0.050.

There is also a local drop the simulation largely misses. Among August records with published intervals, the median log width fell from **1.337 to 1.214** between positions 901–1,000 and 1,001–1,100. The simulated median moved from **1.128 to 1.125**. This example was chosen after inspecting the pattern. The positions count only scored records in source order.

The archive groups nearby provider IDs, which can also group hospitals by state. File position and geography are therefore difficult to separate. Coverage, the measurement window, and the risk model changed too. CMS would need to confirm the production code or rerun the same cohort with both joins to establish the cause.

## How the diagnostic works

1. **Select disclosed records.** From `quality_intervals`, select `COMP_HIP_KNEE` with at least 25 cases, a positive score, and two positive, ordered endpoints. Keep CSV `source_row` order. The [pinned editions](../config/benchmark.lock.json) yield 1,725 rows for April 30, 2025, 1,655 for May 13, 2026, and 1,706 for August 13, 2026. The simulation omits low-volume and unavailable records. No suppressed values are inferred.
2. **Learn the earlier volume relationship.** For each earlier row, set `W = ln(upper / lower)` and `X = cases × score / 100`. The risk-standardized score makes X an exposure proxy. It cannot tell us how many complications occurred. Fit `(3.92 / W)² = a + bX` by ordinary least squares with one vote per hospital. The [companion SQL](../warehouse/interval_replay.sql) uses the same approximation. May gives `a = 8.79858` and `b = 0.98436`.
3. **Calculate one width per target record.** An approximately symmetric 95% interval on the log scale extends roughly 1.96 standard errors to each side. The modeled radius is `1.96 / sqrt(a + bX)`. Double it to obtain the full log width used here. This test never computes alternative endpoints or labels.
4. **Vary who receives each width.** Sample the disclosed target positions with replacement, drawing as many positions as there are records. Sort those positions. Assign the sampled widths in each of the six orders above. Tied scores retain their original order. For a repeated recipient, pick one appearance uniformly and use that same appearance in every scenario. An absent recipient contributes nothing to that draw.
5. **Compare shapes.** Repeat 1,000 times with NumPy’s default generator, resetting seed 9427 for each comparison. For each recipient, average the assigned widths over the draws in which it appears. Correlate the averages with its edition’s published log widths. This isolates ordering. The actual CMS procedure refits a patient-level model, draws random adjustments, and estimates endpoints from percentiles. Averaging proxy widths cannot reproduce those steps.

## Reproduce offline

The [Python diagnostic](../pipeline/interval_order.py) uses DuckDB 1.5.6 and NumPy 2.3.5 from `requirements-study.txt`. With the reviewed Parquet file in `data/public-warehouse`, run the first command. The second rebuilds Silver from the ten [retained hospital ZIPs](benchmark.md#how-can-i-reproduce-the-check) as a separate input check. Both paths print only aggregate results. The [tests](../tests/test_interval_order.py) also replay tied scores and duplicate selections with a small independent example.

```sh
python -B -m pipeline.interval_order --verify
python -B -m pipeline.interval_order --archives --verify
python -B -m unittest tests.test_interval_order
```
