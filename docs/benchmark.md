# Why did 1,706 hospital comparisons disappear?

Austin P. Fenerty · Present on Admission: Standard Error

**The complication rates stayed put.** On August 13, 2026, CMS flagged six hospitals as better and eight as worse than the national rate after hip or knee replacement. By September 30, every comparison and its uncertainty interval had disappeared. All 1,706 published hospital rates, their case counts, and the 4.1% national rate stayed the same. Would you still use the August labels to choose a hospital? I’d leave them out.

## What did CMS actually correct?

Two announcements a week apart describe different problems.

- **[September 11, CMS notice 2026-84-IP, p. 1](https://www.qualityreportingcenter.com/globalassets/listserves/2026/iqr/2026-84-ip-508.pdf).** Hospital-specific reports contained duplicate complication rows for the same patient, ineligible discharges shown as eligible, mismatched numerator and denominator counts across files, and inconsistent date formats. CMS corrected the reports and said the risk-adjusted rates, measure results, and scoring were unaffected.
- **[September 18, CMS notice 2026-89-IP, pp. 1–2](https://www.qualityreportingcenter.com/globalassets/listserves/2026/iqr/2026-89-ip-508.pdf).** CMS announced that it would withhold national comparisons and confidence intervals across 18 measures, including hip and knee complications. CMS said the issues did not affect individual hospital rates. The [January 2027 preview guide, printed p. 15](https://www.qualityreportingcenter.com/globalassets/2026/11/iqr/pr_january-2027-combined-public-reporting-preview-help-guide_vfinal_508.pdf#page=18) gives July 2027 as the planned return.

Neither notice connects the duplicate rows to the withdrawal. A different clue turns up in the code that calculates uncertainty.

## Could one hospital inherit another hospital’s uncertainty?

**Yes, with one change to a join.** The [2026 Hospital IQR R pack](https://qualitynet.cms.gov/files/6a836358019f38352002faf9?filename=2026-Mortality-Complication-IQR.zip) contains a Yale/YNHH CORE Databricks notebook. Its revision history records a change from `as.integer(grp)` to `as.integer(as.character(grp))` in three bootstrap functions. That extra conversion matters because R can store a hospital’s sampling ID as a label with a different internal number.

### Follow three imaginary hospitals through one draw

In this example, the model estimates a different effect for each hospital. [The documented version of lme4](https://github.com/cran/lme4/blob/1.1-37/R/lmer.R#L2376-L2417) orders the levels of `grp` by those fitted effects when converting the random effects to a table. The [data.table conversion](https://github.com/Rdatatable/data.table/blob/1.15.4/R/as.data.table.R#L8-L9) uses that data-frame method. [R’s factor rules](https://stat.ethz.ch/R-manual/R-patched/library/base/html/factor.html) explain the two numbers.

| Sample ID on the label | Fitted effect | Internal code after ordering | Earlier join sends this hospital’s noise to | Revised join sends it to |
| ---: | ---: | ---: | ---: | ---: |
| 1 | +0.2 | 3 | 3 | 1 |
| 2 | −0.5 | 1 | 1 | 2 |
| 3 | +0.1 | 2 | 2 | 3 |

Both joins return three rows. Both have three unique keys. Yet the earlier conversion hands hospital 1 a random adjustment scaled to hospital 2’s uncertainty. Converting the label to text first recovers its original ID. These IDs identify draws within a sample. They are separate from the permanent CMS facility identifiers.

### Where the rates and intervals part ways

1. **Rate.** Lines 213–254 fit a hierarchical logistic model to individual admissions. For each hospital, the model divides predicted risk using that hospital’s fitted effect by expected risk using a common effect, then multiplies by the national observed complication rate.
2. **Uncertainty.** Lines 407–468 sample hospitals with replacement, bring along their admissions, and refit the model. Each sampled hospital gets a random adjustment on the log-odds scale, drawn from a normal distribution with mean zero and that hospital’s conditional standard deviation. Line 454 joins those draws back to predictions. The code recalculates rates using the sample’s national rate and randomly keeps one result per sampled hospital if it appears more than once. A misplaced adjustment here could erase much of the usual relationship between volume and interval width while leaving the original rate intact.
3. **Comparison.** The notebook’s commented quality check on lines 142–156 and 186–195 takes each hospital’s 2.5th and 97.5th percentiles across draws. It rounds the endpoints and the original national rate to three decimals as probabilities, equivalent to one decimal as percentages. Only a strict difference puts an interval entirely above or below the benchmark. Both August endpoints that touch 4.1% count as “no different” under this rule. The archived labels let us verify this last step.

**What remains unknown.** The revision note on lines 13–16 leaves the date blank. The separate June 5 note concerns a different function. [QualityNet lists the IQR pack](https://qualitynet.cms.gov/inpatient/measures/complication/resources) on September 9, after the August public release. The pack shows how a key mismatch could happen. It does not identify the production revision used for August or establish that CMS attributed the withdrawal to it. Only the production code and data, or an official rerun of that cohort, could settle the exact number of changed classifications.

### Check the source

- In the IQR ZIP, open `R_codes_Mortality-Complication_IQR.zip`, then `Mortality-Complication_IQR/0-overall_setup_varAssign_func/4_modeling_v2026_final.r`. The line references above use that file. The sibling `3-modeling_bootstrapping/bootstrap_v2026_ template.r`, lines 86–105, selects hip and knee complications and calls the logistic bootstrap. Its ten-iteration example is a test. The production draw count cannot be identified from that example.
- The bundled **2026 R Pack Documentation**, p. 6, Table 3, specifies Databricks Runtime 16.4 LTS, Spark 3.5.2, R 4.4.0, and lme4 1.1-37. Pages 12–13, Table 10 and §5.1, describe the required admission, subsequent inpatient, diagnosis history, and procedure history files. The [CMS FAQ, pp. 26 and 39](https://qualitynet.cms.gov/files/69c59e5d4110de9e75d8df9e?filename=2026_CBM_FAQ.pdf) describes the comparison rule, the transition from SAS to R, and the need for linked patient and national data. The [hospital-specific reports](https://qualitynet.cms.gov/inpatient/measures/complication/reports) require authenticated access.
- The locally retained `data/benchmark/methods/2026-IQR.zip` is 630,521 bytes. Its SHA-256 is `cab84cc09f7dd182e43e565cc57c45699ae7d0f65a8531af4a19fcd588dd9e36`. This review inspected the published code without executing it. The warehouse builds from the dated public results independently of that ZIP.

## Is the problem confined to hip and knee surgery?

The [datavibes query](../site/paired.html?demo=quality&v=interval1) under **Did this happen beyond joint replacements?** compares 19 measures from the two hospital CSVs. These are the hip and knee complication measure, six mortality measures, six readmission measures, two hybrids, and four outpatient comparisons. The three excess-days measures in the September notice use different units and can cross zero, so they are outside this log-scale check. One hybrid, hospital-wide readmission, has no August interval to compare.

For each measure separately, calculate the Pearson correlation of log case count with the log ratio of upper to lower interval endpoints. A strong negative correlation means larger hospitals by case count tend to have relatively narrower intervals. The association weakened in all 14 affected series with estimates in both editions. All four outpatient measures still had intervals in September and had the same May and August correlations to three decimals.

| Selected check | May | August | September intervals |
| --- | ---: | ---: | ---: |
| Hip and knee complications | −0.898 | +0.042 | 0 |
| Hip and knee readmissions | −0.900 | +0.099 | 0 |
| Heart attack mortality | −0.815 | +0.037 | 0 |
| Unplanned visits after colonoscopy | −0.874 | −0.874 | 3,137 |

This exploratory check makes a label error confined to one procedure less plausible. The outpatient reporting windows did not advance in lockstep with the inpatient windows. These measures are a check on extraction and display, not a causal control. [Run the calculation](catalog.md#query-all-53-tables-online).

## Compare the same period first

Open the [CMS hospital archives](https://data.cms.gov/provider-data/archived-data/hospitals). In each `Complications_and_Deaths-Hospital.csv`, filter to `COMP_HIP_KNEE`. Match on facility ID as text, measure ID, start date, and end date. The [July release went live August 13](https://community.qualityreportingcenter.com/globalassets/listserves/2026/iqr/2026-70-ip-july-2026_go-live_datrel__ovrvw.updated-dviqr_08_12-final-508.pdf). It and September 30 both cover April 1, 2023, through March 31, 2025.

| Hospital file | August 13 | September 30 |
| --- | ---: | ---: |
| Unique facility records | 4,790 | 4,790 |
| Published rate and case count | 1,706 | 1,706 |
| Published interval | 1,706 | 0 |
| Better / no different / worse | 6 / 1,692 / 8 | Withheld |
| Too few cases | 1,331 | Withheld |
| Comparison marked “Not Available” | 1,753 | 4,790 |

All 4,790 keys matched once. Only three fields changed. The comparison label changed on 3,037 rows, including the 1,331 low-volume records. Both interval endpoints changed on 1,706. The [November 12 release](https://ecqi.healthit.gov/october-2026-hospital-quality-data-published-november) and December 7 archive still withheld comparisons, with 1,703 rates among 4,787 records in each. The roster changed, which is why the first two files give the cleaner comparison.

Keep CMS’s national and state files separate. The August national file lists 1,706 hospitals in the **same** category alone, versus 1,692 in the hospital detail. It lists 1,387 with too few cases, versus 1,331 in the detail. The public files leave those count differences unresolved. September withholds the category counts while retaining the national rate.

## A clue in the width of the intervals

[CMS compares the entire 95% interval](https://data.cms.gov/provider-data/topics/hospitals/complications-deaths) with the national rate. An interval wholly below it earns “better,” wholly above earns “worse,” and one containing it earns “no different.” Fewer than 25 cases get a separate category. Applying that rule to August’s displayed values reproduces all 1,706 classifications, including two with an endpoint at 4.1%. A label can agree perfectly with an unreliable interval.

How wide was the interval compared with the rate? For each hospital with a published interval, calculate `100 × (Higher Estimate − Lower Estimate) / Score`. Take the median per case-count group, giving each hospital one vote. A width of 100% means the distance between the endpoints equals the rate itself.

| Cases | May 13, 2026 · median (hospitals) | August 13, 2026 · median (hospitals) |
| --- | ---: | ---: |
| 25–49 | 132.3% (512) | 128.9% (559) |
| 50–99 | 123.1% (493) | 128.9% (533) |
| 100–199 | 110.4% (348) | 129.7% (353) |
| 200–499 | 93.5% (236) | 131.0% (210) |
| 500+ | 74.6% (66) | 133.3% (51) |

In May, intervals narrowed as case counts rose. In August, that pattern disappeared. Even among the **35 hospitals with at least 500 cases in both editions**, the median rose from 71.0% to 132.4%.

That’s a reason to investigate how CMS estimated uncertainty. It cannot identify a specific bug. May covers April 2021 through March 2024. [CMS changed the measurement window, added Medicare Advantage, and updated its risk model](https://qualitynet.cms.gov/inpatient/measures/complication/methodology) for the August release. The displayed inputs are rounded, and patients can differ even at the same hospital.

## Can claims reconstruct the answer?

The [measure specification, §§1.10 and 1.18](https://www.p4qm.org/measure-pdf-export/1550), covers elective primary **inpatient** procedures for Medicare beneficiaries aged 65 or older. It counts whether a patient experienced a qualifying complication within a specified window of up to 90 days. The hospital rate is the ratio of model-predicted to expected complications multiplied by the national observed rate.

Our fee-for-service discharge summaries lack the linked patient histories, Medicare Advantage encounters, and risk factors needed to repeat that model. Outpatient replacements belong in the volume analysis. For hospital comparisons, retain August as historical evidence only. Check the next CMS release for the same dates and population before treating any new interval as a correction.

## How many hospital labels might move?

[Run the six scenarios](../site/paired.html?demo=quality&v=interval1) or select any result to open the [actual SQL](../warehouse/interval_replay.sql). This is a sensitivity analysis. **Only the final comparison rule can be reproduced exactly.** The missing patient records and fitted effects prevent us from recalculating CMS’s bootstrap intervals. We can ask what happens if the relationship between volume, rate, and interval width resembles the one in a previous edition.

| Earlier pattern → target | Compare endpoints | Changes | Better | Worse | Lost flags |
| --- | --- | ---: | ---: | ---: | ---: |
| May 2026 → August 2026 | One decimal | **31** | 35 | 10 | 0 |
| April 2025 → August 2026 | One decimal | **31** | 35 | 10 | 0 |
| May 2026 → August 2026 | Before rounding | 32 | 36 | 10 | 0 |
| April 2025 → August 2026 | Before rounding | 36 | 39 | 11 | 0 |
| April 2025 → May 2026 | One decimal | 8 | 31 | 11 | 3 |
| April 2025 → May 2026 | Before rounding | 8 | 33 | 11 | 2 |

“Better” and “worse” count all modeled flags. “Changes” counts hospitals whose classification differs from the target archive. The default uses the most recent prior window and the published notebook’s example rounding convention. Both rounded August scenarios keep all 14 withdrawn flags and add the same 29 better and two worse. No hospital switches directly from better to worse or vice versa. The scenarios leave 1,661 of 1,706 hospitals in the middle. Among 261 hospitals with at least 200 eligible cases, 30 change. Only one of the other 1,445 does. The bands follow the earlier [volume comparison](#a-clue-in-the-width-of-the-intervals).

### How the estimate works

1. Use only scored hospitals with published interval endpoints and at least 25 cases. Keep each release separate. The April 2025, May 2026, and August 2026 files supply 1,725, 1,655, and 1,706 observations.
2. For each hospital, compute **x = cases × rate / 100**. This is an exposure proxy. Multiplying a risk-standardized rate by the denominator does not recover observed complications.
3. Approximate the interval as symmetric on a log scale. Its estimated log standard error is **ln(upper / lower) / 3.92**. Regress the inverse of its square on x with an intercept, giving each hospital one vote. This simple precision model allows an intercept for pooling and an increase with volume. It is exploratory and does not estimate CMS’s underlying random effects.
4. May’s fitted precision is approximately **8.799 + 0.984 x**. It accounts for 94.5% of the variation in that edition’s precision proxy. Refitting within August accounts for only 0.028%. These are within-edition diagnostics. The August fit never supplies the estimated intervals.
5. Hold the target hospital’s published rate fixed. Multiply it by **exp(±1.96 / √fitted precision)** using the earlier coefficients and its own x. Compare to the target national rate, 4.1% for August or 3.6% for May. Round both endpoints to one decimal percentage point first in the default scenario. The sensitivity skips this last rounding step. Even then, the inputs were already rounded in the public files.

### How reliable is the shortcut?

In the historical test, April’s fitted relationship recovers **37 of 40** May flags, misses three, and adds five. Only 37 of 42 projected flags agree. Both periods include April 2021 through March 2023, and 1,570 of the 1,655 scored May hospitals were also in April’s file. This is a check against known labels with overlapping data. It does not establish accuracy after the methodology change. The four August counts are sensitivity scenarios, not a confidence range or evidence about individual hospitals.

### Does the code change fit the published pattern?

Among scored hospitals in source order, neighboring log widths correlate at **+0.036 in May** and **+0.813 in August**. The records are ordered by provider ID, which also groups hospitals geographically. I used this observation to investigate a possible ordering problem. In [1,000 resamples](interval-order.md), letting each hospital keep its own modeled width tracked May well (correlation +0.948) and August poorly (−0.003). Assigning uncertainty by score rank instead yielded −0.028 in May and +0.773 in August. This approximation uses rounded scores as a proxy for the unavailable fitted effects. It missed a sharp change partway through the file. A high correlation cannot establish which code produced August’s intervals.

The order experiment and the label replay answer separate questions. The first tests a failure mechanism. The second estimates what different widths would mean for classifications. Neither reruns the production model. A corrected set of intervals and labels for **the same reporting period** would settle the count. Compare that file by facility, measure, and reporting dates before assessing the model.

## How can I reproduce the check?

**Bronze.** The [source register](../config/benchmark.lock.json) pins ten CMS archives from February 2025 through December 2026. The CMS index listed **13,697,132 bytes** for [August 13](https://data.cms.gov/provider-data/sites/default/files/dataset-archives/theme/hospitals/hospitals_2026-08-13.zip). Three downloads each returned **14,114,406 bytes** with the same SHA-256 digest. The register preserves both sizes. The [loader](../pipeline/benchmark.py) verifies the downloaded size, ZIP digest, and each selected CSV digest. The reason for the index discrepancy remains unknown.

**Silver.** [`warehouse.quality_intervals`](../pipeline/benchmark.py) keeps the edition, reporting period, measure, case count, score, interval, comparison, footnote, and source locator. The CSV header counts as row one. September’s `august_row` points to the matching August record. Facility IDs stay local. [`warehouse.quality_national`](../config/benchmark.lock.json) preserves the national rate and category counts separately for each edition. A withheld value stays null. Filter to `COMP_HIP_KNEE` before counting, since the three comparison editions also include other measures.

**Gold.** [The SQL](../warehouse/medicare_checks.sql) builds `quality_diff` for the August–September comparison and `quality_widths` for the May–August volume bands. The shared [chart data](../site/checks-data.js) also use [facility activity](outpatient-sources.md), [enrollment](enrollment.md), and [geographic spending](geography.md). Restore missing sources from the repository root with the first four commands. The remaining commands build the reviewed chart, compare it byte for byte with a fresh calculation, and run the [independent CSV checks](../tests/test_benchmark.py) offline.

```powershell
python -B -m pipeline.outpatient --fetch
python -B -m pipeline.enrollment --fetch
python -B -m pipeline.geography --fetch
python -B -m pipeline.benchmark --fetch
python -B -m pipeline.benchmark
python -B -m pipeline.benchmark --verify
python -B -m pipeline.interval_replay --verify
python -B -m pipeline.interval_order --archives --verify
python -B -m unittest tests.test_benchmark tests.test_interval_replay tests.test_interval_order
```
