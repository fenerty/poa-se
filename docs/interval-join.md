# Can we recreate the interval error in R?

Austin P. Fenerty · Present on Admission: Standard Error

**I could recreate the key mix-up. I could not reproduce the published intervals as a set.** In the August 2026 archive, the earlier conversion gave a smaller average miss than the revised conversion on all 12 measures. Even so, it matched both published endpoints for only 851 of 28,514 comparisons (2.98%). In May, the revised conversion fit better on every measure.

[Compare the joins beside the R code](../site/paired.html?demo=joins&v=rosters2) · [R experiment](../pipeline/interval_join.R) · [Published aggregate results](../site/interval-join-data.js)

## What code survived?

I found the earlier conversion written as a comment at line 582 of `4_modeling_v2026_final.r`, right above the revised version. That example is in the **hospital-wide** function. In the separate logistic function used here, line 454 contains the revised conversion. The undated history at lines 13–16 explicitly names the same edit in all three functions. The June 5 note covers a different edit.

Five QualityNet downloads contained the same 31,521-byte notebook, SHA-256 `ae3e498bf4469fbcbcbdb685a8382208d65ee93af8af105b09903da1377c9f88`. I inspected these as text. The [IQR](https://qualitynet.cms.gov/files/6a836358019f38352002faf9?filename=2026-Mortality-Complication-IQR.zip), [readmission](https://qualitynet.cms.gov/files/6aa1756b8f3395fafef8bd80?filename=2026-Readmission-RPack.zip), [VBP](https://qualitynet.cms.gov/files/6a83637b10de309ba0bca0c4?filename=2026-Mortality-Complication-VBP.zip), [excess-days](https://qualitynet.cms.gov/files/6a835e21019f38352002f5bf?filename=2026-EDAC-RPack.zip), and [hybrid](https://qualitynet.cms.gov/files/6af77bf81f79dd3805125731?filename=2026-Hybrid.zip) packages are copies of one implementation. They do not supply five independent replications.

Open the nested R code ZIP in either of the first two packages, then the folder ending in `0-overall_setup_varAssign_func`. The IQR archive SHA-256 is `cab84cc09f7dd182e43e565cc57c45699ae7d0f65a8531af4a19fcd588dd9e36`. The readmission archive is `f52f17c7883b4de4ca0d161ac1e58dfe59de5fe5004c8429c50e310c70cba19e`. The member timestamp is September 2. The [September 7 archived listing](https://web.archive.org/web/20260907222346id_/https://qualitynet.cms.gov/publicgateway/public/inpatient/measures/readmission/resources) still showed the R download as forthcoming. [QualityNet](https://qualitynet.cms.gov/inpatient/measures/readmission/resources) dates the ZIP September 9. None of those dates establishes when CMS ran a particular revision.

Nine earlier methodology and resource archives, the public repository search, and the web archive search yielded no dated pre-change notebook. This leaves open the possibility of an earlier delivery to CMS or a requester. The [public announcement](https://ecqi.healthit.gov/october-2026-hospital-quality-data-published-november) describes suppression. It gives no code-level attribution.

## How a join can pass row-count checks and fail

Within a draw, sample IDs follow provider order. The [lme4 1.1-37 conversion](https://github.com/cran/lme4/blob/1.1-37/R/lmer.R#L2375-L2418) reorders the levels of the grouping factor by fitted effect. An [R factor](https://stat.ethz.ch/R-manual/R-patched/library/base/html/factor.html) has an integer code and a label. With effects +0.2, −0.5, and +0.1, the labels 1, 2, and 3 have codes 3, 1, and 2.

- The earlier `as.integer(grp)` routes hospital 2’s adjustment to hospital 1, 3’s to 2, and 1’s to 3.
- The revised `as.integer(as.character(grp))` preserves all three IDs.

Both return three rows with three unique keys. A test of **which donor reached which recipient** catches the difference. [The R fixture](../tests/interval_join.R) checks the fast simulation against a literal factor conversion, including duplicate recipients, tied values, and double-digit labels.

## What can we estimate with public data?

The [previous diagnostic](withdrawal-order.md) identified these 12 measures by their August width correlations. Reusing August to evaluate endpoints makes this exploratory. The earlier diagnostic averaged assigned widths over 1,000 draws. Here I simulated both endpoints from the distribution of perturbed probabilities. Neither calculation changes the [separate classification scenario](withdrawal.md).

1. Use the [pinned public archives](../config/benchmark.lock.json). Retain published intervals in increasing provider order, with one row per hospital, measure, and release. The [driver](../pipeline/interval_join.py) exports only case count, score, lower bound, and upper bound. No IDs enter R.
2. For each measure, fit uncertainty on the prior edition. Let p be the score divided by 100, W the difference between the logits of the upper and lower probabilities, and z the 97.5th standard normal percentile. Regress (2z/W)² on cases × p × (1 − p), with an intercept. This uses approximate binomial information. Predict a standard deviation from the inverse square root of fitted precision. Target endpoints enter only during evaluation.
3. Run 4,500 resamples with replacement per measure and target. The two bootstrap templates recommend 4,500 draws at line 61, and IQR repeats it at line 107. The setup file sets the seed offset to 123456 at line 88. I used consecutive iterations 1–4,500, with that offset plus iteration as the R seed. These are public template settings. The production iteration schedule is unknown.
4. Use the published score to approximate the order of the unavailable fitted effects. Within tied scores, use the text label of the sample position. Carry the normal perturbation and uniform duplicate-selection key together. Compare the earlier ascending assignment, the revised own-hospital assignment, descending order, and a fresh random permutation. All four share the same sampled positions and random adjustments.
5. In each scenario, keep the smallest assigned duplicate-selection key per recipient. Exclude absent draws. Apply the perturbation to the logit of the hospital’s published rate, then transform back to probability. This approximates a single risk group with a fixed baseline. The production procedure instead refits a hierarchical patient model, recalculates expected risk, and uses a new national outcome rate each draw.
6. Take R type 7 percentiles at 2.5% and 97.5%. Round each probability to three decimals. Compare both ends on the same record at the published tenth of a percentage point. Average absolute error pools both endpoints over all disclosed comparisons. Small rounding coincidences count as matches. A match does not certify a hospital’s result.

## How close did we get?

| Join or control | August pairs matched | August mean miss | May pairs matched | May mean miss |
| --- | ---: | ---: | ---: | ---: |
| Earlier conversion | 851 (2.98%) | 0.309 pp | 407 (1.47%) | 0.588 pp |
| Revised conversion | 379 (1.33%) | 0.637 pp | 1,393 (5.03%) | 0.204 pp |
| Highest score first | 732 (2.57%) | 0.349 pp | 417 (1.51%) | 0.593 pp |
| Random shuffle | 603 (2.11%) | 0.373 pp | 440 (1.59%) | 0.577 pp |

The average miss is in percentage points (pp). August uses May 13, 2026, as the reference and has 28,514 intervals. May uses April 30, 2025, and has 27,695. Scores, cohorts, and reporting windows change between editions. The May measure periods can overlap with the earlier reference.

| August measure | Intervals | Earlier pairs | Revised pairs | Earlier miss | Revised miss | Reverse miss | Shuffle miss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `COMP_HIP_KNEE` | 1,706 | 30 | 45 | 0.2752 | 0.3669 | 0.2973 | 0.3036 |
| `MORT_30_AMI` | 1,935 | 22 | 17 | 0.4331 | 0.5422 | 0.4307 | 0.4494 |
| `MORT_30_CABG` | 861 | 67 | 34 | 0.1637 | 0.2766 | 0.1707 | 0.1884 |
| `MORT_30_COPD` | 2,623 | 34 | 31 | 0.3713 | 0.5914 | 0.3639 | 0.4029 |
| `MORT_30_HF` | 3,049 | 22 | 15 | 0.5743 | 1.1139 | 0.7061 | 0.6769 |
| `MORT_30_PN` | 3,639 | 35 | 9 | 0.5299 | 1.2817 | 0.6635 | 0.6368 |
| `READM_30_AMI` | 1,971 | 122 | 36 | 0.1399 | 0.3322 | 0.1353 | 0.1914 |
| `READM_30_CABG` | 938 | 2 | 11 | 0.4179 | 0.5011 | 0.4184 | 0.4207 |
| `READM_30_COPD` | 3,086 | 123 | 61 | 0.1797 | 0.3456 | 0.1926 | 0.2099 |
| `READM_30_HF` | 3,253 | 123 | 33 | 0.1906 | 0.6430 | 0.1937 | 0.3260 |
| `READM_30_HIP_KNEE` | 1,695 | 96 | 48 | 0.1391 | 0.2997 | 0.1577 | 0.1630 |
| `READM_30_PN` | 3,758 | 175 | 39 | 0.1650 | 0.4936 | 0.2098 | 0.2385 |

**Which explanation fits best?** The earlier conversion has a smaller average miss than the revised conversion and shuffling on all 12 August measures. It ranks first on nine. Reversing the order does better for heart attack readmission, heart attack mortality, and COPD mortality. Even random assignment beats the revised join in August. In May, the revised join has the smallest miss on all 12. These panels share providers. They are not independent trials.

A useful exception is hip and knee complications. The earlier conversion lowers the average miss, yet it matches only 30 pairs exactly, compared with 45 for the revised version. The extra stroke mortality comparison, outside the selected 12, is a warning. Its August log-width correlation is −0.207 for the earlier conversion and +0.360 for the revised one, even though the former has a slightly smaller average endpoint error. The hybrid measure uses a different function.

## What if we restore the low-volume positions?

[Try the follow-up simulation](../site/paired.html?demo=roster&v=rosters2). The [1–24 case experiment](roster.md) holds the scoring cohort fixed. Mean error drops in August, while exact pairs fall to 729. The original comparison above uses only visible rows.

## What is missing?

The August hospital files have 57,480 rows for these 12 measures. Of these, 28,514 have intervals, 12,636 are marked too small, and the remaining 16,330 have no comparison or score. The national tables report 28,983 categorized comparisons, 469 more than the hospital files show, plus 13,691 low-volume entries. The [CMS preview guide, PDF pages 13, 18, and 19](https://hqr.qualityreportingcenter.com/globalassets/2026/11/iqr/pr_january-2027-combined-public-reporting-preview-help-guide_vfinal_508.pdf#page=13) says low-volume hospitals contribute to calculations. We cannot reconstruct the exact bootstrap roster by sorting only visible records. I left out unavailable rows.

The [CMS FAQ, pages 4–6 and 39](https://qualitynet.cms.gov/files/69c59e5d4110de9e75d8df9e?filename=2026_CBM_FAQ.pdf) describes the input and method changes. The readmission and complication cohorts include Medicare Advantage and use two years. The mortality cohorts use three. The published provider scores cannot recover national patient histories, risk factors, exact fitted effects, or unrounded predictions. The fixed-rate approximation isolates an assignment mechanism. It cannot prove which software ran in August.

## How to check the results

The browser shows aggregate results computed offline using base R 4.4.1 in webR 0.4.2. The IQR documentation lists R 4.4.0 and lme4 1.1-37. The experiment calls neither the CMS program nor lme4. With the repository’s study requirements, the pinned archives, and R on PATH, run the following from the project root.

```sh
python -B -m pipeline.benchmark --fetch
Rscript --vanilla tests/interval_join.R
python -B -m pipeline.interval_join --run
python -B -m pipeline.interval_join --verify
python -B -m unittest tests.test_interval_join
```

For a separate runtime, use `--export` with a new directory, source the project's R file, and call `run_file(directory, measure, training, target)` for both date pairs and all 13 measures. Pass that directory to `--collect`. The driver checks the CSV inputs against the pinned archive rows and requires the reviewed result hash. The standalone `--verify` command checks the release and source fingerprints without repeating the simulation.

## How to request the original

The [CMS FAQ, questions 33 and 36](https://qualitynet.cms.gov/files/69c59e5d4110de9e75d8df9e?filename=2026_CBM_FAQ.pdf) directs researchers to [QualityNet Q&A](https://cmsqualitysupport.servicenowservices.com/qnet_qa). Choose **Inpatient Claims-Based Measures**, the relevant Mortality, Readmission, or Complication topic, and **Understanding measure methodology**. A dated delivery and production manifest would help identify the cause. A same-cohort rerun or releasable bootstrap draws would let us check the endpoints. The official posting alone cannot settle either question.
