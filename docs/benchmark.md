# Why did 1,706 hospital comparisons disappear?

Austin P. Fenerty · Present on Admission: Standard Error

**The complication rates stayed put.** On August 13, 2026, CMS flagged six hospitals as better and eight as worse than the national rate after hip or knee replacement. By September 30, every comparison and its uncertainty interval had disappeared. All 1,706 published hospital rates, their case counts, and the 4.1% national rate stayed the same. Would you still use the August labels to choose a hospital? I’d leave them out.

## What did CMS actually correct?

Two announcements a week apart describe different problems.

- **[September 11, CMS notice 2026-84-IP, p. 1](https://www.qualityreportingcenter.com/globalassets/listserves/2026/iqr/2026-84-ip-508.pdf).** Hospital-specific reports contained duplicate complication rows for the same patient, ineligible discharges shown as eligible, mismatched numerator and denominator counts across files, and inconsistent date formats. CMS corrected the reports and said the risk-adjusted rates, measure results, and scoring were unaffected.
- **[September 18, CMS notice 2026-89-IP, pp. 1–2](https://www.qualityreportingcenter.com/globalassets/listserves/2026/iqr/2026-89-ip-508.pdf).** CMS announced that it would withhold national comparisons and confidence intervals across 18 measures, including hip and knee complications. CMS said the issues did not affect individual hospital rates. The [January 2027 preview guide, printed p. 15](https://www.qualityreportingcenter.com/globalassets/2026/11/iqr/pr_january-2027-combined-public-reporting-preview-help-guide_vfinal_508.pdf#page=18) gives July 2027 as the planned return.

CMS did **not** say the duplicate rows caused the withdrawal. The public files let us check the published results. The patient-level reports, model inputs, and a technical explanation of the interval error are missing from that evidence.

## Is the problem confined to hip and knee surgery?

The [datavibes query](../site/paired.html?demo=quality&v=quality1) under **Did this happen beyond joint replacements?** compares 19 measures from the two hospital CSVs. These are the hip and knee complication measure, six mortality measures, six readmission measures, two hybrids, and four outpatient comparisons. The three excess-days measures in the September notice use different units and can cross zero, so they are outside this log-scale check. One hybrid, hospital-wide readmission, has no August interval to compare.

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
python -B -m unittest tests.test_benchmark
```
