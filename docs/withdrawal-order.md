# Did hospital ID order matter for other measures, too?

Austin P. Fenerty · Present on Admission: Standard Error

**For 12 of 14 August rate measures, assigning uncertainty in score order fit the published widths better than letting hospitals keep their own.** That includes all six readmission measures, five mortality measures, and hip and knee complications. Stroke mortality and hybrid hospital-wide mortality went the other way. Hybrid hospital-wide readmission had no August intervals to test.

**Could we be adjusting away the error?** Yes. If a program hands the first provider the uncertainty of the lowest-scoring hospital, the second provider the next lowest, and so on, that mix-up can create a smooth pattern in provider order. Removing the pattern changes the question. Do the smaller departures from that curve also line up?

[Try the provider-order check beside its Python source](../site/paired.html?demo=order&v=stories1). Three measures still favor rank on that narrower question. Below, higher correlations mean the remaining fluctuations in predicted and published widths line up more closely.

| After removing the curve | By rank | Hospital’s own | By rank, reversing ties |
| --- | ---: | ---: | ---: |
| Hip and knee readmissions | +0.500 | −0.085 | +0.476 |
| Hip and knee complications | +0.397 | +0.018 | +0.347 |
| Coronary bypass readmissions | +0.106 | −0.005 | +0.171 |

The two joint replacement measures are the clearest leads. The bypass readmission correlation is weak. I would investigate all 12 original matches and keep the three as clues about finer patterns. A higher correlation alone cannot identify a faulty measure.

## How much of the pattern disappears?

For each measure and each series, I divided the variance of the residuals by the original variance across hospitals, then subtracted that fraction from one. The table shows the median percentage removed across the 14 August rates, weighting each measure equally. I measured width as `ln(upper / lower)`. Each adjustment starts from the original values.

| Adjustment | Assigned by rank | Hospital’s own | Published |
| --- | ---: | ---: | ---: |
| Remove a smooth curve in provider order | 73.1% | 0.5% | 59.1% |
| Subtract state means | 87.8% | 11.6% | 72.3% |

**Heart failure readmissions show the tradeoff.** Rank fits the unadjusted widths better (+0.846 versus +0.149). Removing the curve absorbs 89.9% of the rank simulation’s variance and 0.3% of the hospital’s own. The remaining correlation favors own (+0.365 versus +0.100). The original comparison has a limitation too. Assigning the highest score first fits almost as well (+0.840). Several orderings could explain the broad pattern.

These percentages describe variation in widths. They cannot tell us how many errors occurred or how many classifications would change. The [label replay](withdrawal.md) uses a separate calculation.

### Would a different tie break change the result?

The public scores are rounded. For each of the 14 rate measures, I kept the original 1,000 samples, provider positions, and handling of repeated draws. I reversed the order of providers **only within equal scores**. All unequal scores still run from low to high. This is different from reversing the entire ranking.

The same 12 favor rank before detrending. The same three favor rank afterward, and bypass mortality moves just ahead (+0.105 versus +0.093, up from +0.035). The exact count depends on an ordering we cannot reconstruct from rounded scores.

## Can we match both endpoints?

[Run the R comparison](../site/paired.html?demo=joins&v=stories1). I reconstructed the earlier conversion, carried the duplicate-selection key with each simulated adjustment, and compared both percentiles with the public files. [See which ordering came closest](interval-join.md) and why the production question remains open.

## What connects the measures?

The [mortality and complication](https://qualitynet.cms.gov/inpatient/measures/complication/resources), [readmission](https://qualitynet.cms.gov/inpatient/measures/readmission/resources), and [excess days](https://qualitynet.cms.gov/inpatient/measures/edac/resources) R packages each contain the **same modeling notebook, byte for byte**. The SHA-256 of `4_modeling_v2026_final.r` is `ae3e498bf4469fbcbcbdb685a8382208d65ee93af8af105b09903da1377c9f88`. I inspected the files without running publisher code.

- In the 2026 templates, the [mortality and complication pack](https://qualitynet.cms.gov/files/6a836358019f38352002faf9?filename=2026-Mortality-Complication-IQR.zip) calls the logistic bootstrap on lines 59 and 105. The [readmission pack](https://qualitynet.cms.gov/files/6aa1756b8f3395fafef8bd80?filename=2026-Readmission-RPack.zip) calls it on line 59. The [excess days pack](https://qualitynet.cms.gov/files/6a835e21019f38352002f5bf?filename=2026-EDAC-RPack.zip) calls the binomial version on line 61.
- In the shared notebook, lines 13–16 record an undated revision to three functions. Reading an R factor's internal position as the sample ID could give a hospital another hospital's random adjustment. The edited joins on lines 454, 525, and 583 read the label first. [Follow a worked example](benchmark.md#could-one-hospital-inherit-another-hospitals-uncertainty).
- The [withdrawal notice](https://www.qualityreportingcenter.com/globalassets/listserves/2026/iqr/2026-89-ip-508.pdf) identifies affected measures. It does not identify a production revision or assign a cause. An identical file in three packages is evidence of shared implementation. It cannot tell us which code ran in August.

## What exactly did we compare?

I ran the [same ordering experiment](interval-order.md) separately for every measure with intervals in both a training and target edition. I checked that the disclosed rows for each measure strictly increase by facility ID, as the sampling step on lines 413–416 sorts by provider ID before numbering. The order among disclosed rows is all we can see. Lines 104–109 build a sample frame from the analysis records, while the example on lines 186–195 applies the small-volume rule at classification. Hospitals without public intervals could still affect the true sample order.

For each target edition, I estimated a full interval width for each scored hospital from the preceding edition's relationship between precision and exposure. Then I sampled hospitals with replacement 1,000 times, using the [original seed and assignment routine](../pipeline/interval_order.py). I used published scores to approximate the order of the unavailable fitted hospital effects. For each original hospital, I averaged its assigned widths across draws in which it appeared. Each correlation compares those averages with the widths the hospital actually received in the target file.

**Read each pair as own / rank.** Own keeps the hospital's modeled width. Rank assigns the width from the lowest-scoring draw to the first position in provider order, the next lowest to the second, and so on. Higher Pearson correlations mean closer agreement in the pattern. Matching levels would require a separate check. Reverse assigns the highest score first. The [script](../pipeline/withdrawal_order.py) also checks shuffled widths, two ways of sorting IDs as text, and neighboring widths in the source.

- **May** uses April 30, 2025, to estimate May 13, 2026. Those reporting windows can overlap. April has neither hybrid. The historical test favors own for all 13 comparable rates.
- **August** uses May 13, 2026, to estimate August 13, 2026. Reverse order beats ascending for three of the 12 apparent wins, including heart attack mortality, COPD mortality, and heart attack readmission. Heart failure readmission is almost tied at +0.846 and +0.840.
- **Within state** subtracts each state's mean separately from the August published and modeled widths. Only six of 14 rates still favor rank. Facility numbers cluster by geography.
- **After trend** separately removes a quadratic curve in disclosed row position from each series before correlating the residuals. It asks whether the two series share anything beyond a broad slope or bend. Both adjustments can remove real effects of an ordering error too. Neither identifies the actual assignment.

### Rate measures

The 35,197 rows count hospital–measure comparisons. A hospital can contribute to several measures. For each rate, the width is the log of the ratio of the upper to the lower bound. The earlier regression predicts inverse squared width from case count times the published rate as a fraction. That product is an exposure proxy. I never interpret it as an observed event count.

| Measure | August rows | May | August | August reverse | Within state | After trend |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `COMP_HIP_KNEE` | 1,706 | +0.948 / −0.028 | −0.003 / +0.773 | +0.416 | −0.029 / +0.323 | +0.018 / +0.397 |
| `Hybrid_HWM` | 4,261 | — | +0.483 / +0.245 | +0.405 | +0.561 / +0.259 | +0.565 / +0.093 |
| `MORT_30_AMI` | 1,935 | +0.843 / −0.040 | −0.011 / +0.519 | +0.647 | −0.014 / +0.168 | −0.007 / −0.049 |
| `MORT_30_CABG` | 861 | +0.881 / −0.021 | +0.025 / +0.545 | +0.444 | +0.122 / +0.219 | +0.093 / +0.035 |
| `MORT_30_COPD` | 2,623 | +0.911 / −0.072 | +0.047 / +0.624 | +0.670 | +0.160 / +0.123 | +0.174 / +0.031 |
| `MORT_30_HF` | 3,049 | +0.980 / +0.029 | +0.035 / +0.684 | +0.188 | +0.107 / −0.036 | +0.082 / −0.001 |
| `MORT_30_PN` | 3,639 | +0.965 / +0.089 | +0.291 / +0.552 | +0.151 | +0.371 / −0.003 | +0.428 / +0.029 |
| `MORT_30_STK` | 2,422 | +0.899 / −0.024 | +0.391 / −0.096 | −0.005 | +0.479 / +0.003 | +0.425 / −0.094 |
| `READM_30_AMI` | 1,971 | +0.917 / −0.060 | +0.007 / +0.739 | +0.791 | −0.020 / +0.219 | +0.006 / −0.047 |
| `READM_30_CABG` | 938 | +0.926 / −0.108 | −0.041 / +0.583 | +0.527 | −0.043 / +0.203 | −0.005 / +0.106 |
| `READM_30_COPD` | 3,086 | +0.900 / −0.122 | +0.256 / +0.580 | +0.463 | +0.353 / +0.195 | +0.414 / +0.090 |
| `READM_30_HF` | 3,253 | +0.979 / −0.041 | +0.149 / +0.846 | +0.840 | +0.255 / +0.160 | +0.365 / +0.100 |
| `READM_30_HIP_KNEE` | 1,695 | +0.939 / −0.065 | −0.080 / +0.780 | +0.526 | −0.113 / +0.349 | −0.085 / +0.500 |
| `READM_30_PN` | 3,758 | +0.972 / −0.050 | +0.287 / +0.790 | +0.562 | +0.461 / +0.152 | +0.536 / +0.086 |

### Excess days in acute care

Scores and endpoints can cross zero. For these 8,292 comparisons, I used upper minus lower in days per 100 discharges and fit inverse squared width on volume alone. This simple check of ordering answers a different question from the [two-sided classification scenario](../warehouse/withdrawal_replay.sql), which fits the lower and upper distances separately. The earlier EDAC method also changed between the April and May editions. Treat these three comparisons as exploratory.

Heart failure and pneumonia look more consistent with ascending order in the raw August file. After removing the broad trend, their rank correlations are −0.118 and +0.006. Comparing those with even more negative own correlations could exaggerate the case for a coding error.

| Measure | August rows | May | August | August reverse | Within state | After trend |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `EDAC_30_AMI` | 1,532 | +0.853 / +0.016 | +0.035 / −0.064 | −0.076 | +0.053 / −0.019 | +0.046 / −0.046 |
| `EDAC_30_HF` | 3,108 | +0.866 / +0.005 | −0.123 / +0.359 | +0.322 | −0.090 / +0.098 | −0.132 / −0.118 |
| `EDAC_30_PN` | 3,652 | +0.822 / −0.038 | −0.276 / +0.569 | −0.066 | −0.237 / +0.076 | −0.301 / +0.006 |

### Outpatient comparison measures

These four measures were outside the September notice. All four continued to favor own in August. Their reporting windows and methods differ from the inpatient measures, so they mainly help rule out an extraction artifact affecting every series.

| Measure | August rows | May | August | August reverse | Within state | After trend |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `OP_32` | 3,137 | +0.955 / 0.000 | +0.955 / +0.004 | +0.010 | +0.953 / 0.000 | +0.955 / −0.034 |
| `OP_35_ADM` | 1,506 | +0.951 / −0.034 | +0.950 / −0.032 | −0.017 | +0.953 / −0.018 | +0.951 / +0.017 |
| `OP_35_ED` | 1,506 | +0.966 / −0.011 | +0.965 / −0.014 | −0.016 | +0.966 / −0.024 | +0.965 / −0.033 |
| `OP_36` | 2,712 | +0.870 / −0.026 | +0.904 / −0.019 | −0.055 | +0.903 / −0.033 | +0.905 / −0.037 |

## How to check it

The [source register](../config/benchmark.lock.json) identifies the CMS archives, member names, encodings, and digests. The script reads the hospital files directly to recover the state for each disclosed interval. Provider IDs and locations stay local. Each row is keyed by edition and measure in the aggregate output. The flags from the [classification replay](../warehouse/withdrawal_replay.sql) do not enter this diagnostic.

```powershell
python -B -m pipeline.benchmark --fetch
python -B -m pipeline.withdrawal_order --verify
python -B -m unittest tests.test_withdrawal_order
```

The 41 tested panels share providers, and some periods overlap. Their counts describe this archive and carry no independent-trial significance. The most informative next evidence would be the exact production revision and a rerun for the same periods. A later file for a different population would answer a different question.
