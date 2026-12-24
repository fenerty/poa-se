# How far did the withdrawn hospital comparisons reach?

Austin P. Fenerty · Present on Admission: Standard Error

**A hospital could keep its rate and still lose its comparison.** I opened the [August 13 and September 30, 2026, hospital archives](https://data.cms.gov/provider-data/archived-data/hospitals) and followed all 18 measures in [CMS notice 2026-89-IP](https://www.qualityreportingcenter.com/globalassets/listserves/2026/iqr/2026-89-ip-508.pdf). I matched each facility ID, measure, and reporting window. The hospital scores and case counts stayed the same. Every one of the 43,489 published intervals disappeared.

[Run the replay](../site/paired.html?demo=withdrawals&v=stories1) · [Inspect the SQL](../warehouse/withdrawal_replay.sql) · [Check the source code hypothesis](withdrawal-order.md)

## What if the earlier pattern still held?

I estimated August intervals using each measure’s May 2026 relationship between case volume, score, and uncertainty. This keeps August’s scores fixed. The primary comparison rounds the modeled endpoints to one decimal before comparing them with August’s benchmark. Each observation represents **one hospital on one measure**. One hospital can appear on several measures.

| August 2026 hospital file | Scored labels | Different | Newly favorable | Newly adverse | Back to average | Distinct IDs with a change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hip and knee complications | 1,706 | 31 | 29 | 2 | 0 | 31 |
| Six mortality rates | 14,529 | 1,050 | 537 | 475 | 38 | 826 |
| Six readmission rates | 14,701 | 233 | 90 | 136 | 7 | 207 |
| Hybrid hospital-wide mortality | 4,261 | 385 | 206 | 144 | 35 | 385 |
| **Fourteen rates** | **35,197** | **1,699** | **862** | **757** | **80** | **1,173** |
| Three excess-days measures | 8,292 | 3,143 | 1,142 | 1,911 | 90 | 2,050 |
| **All 17 with comparisons** | **43,489** | **4,842** | **2,004** | **2,668** | **170** | **2,351** |
| Hybrid hospital-wide readmission | Unavailable | — | — | — | — | — |

Of 4,273 reporting IDs with at least one published interval, 2,351 have a change in the broad scenario. The rates alone include 4,270 IDs. No label flips directly between favorable and adverse. The counts indicate **model sensitivity**. They cannot tell us how many errors CMS made, identify a hospital whose rating was incorrect, or support a patient decision.

The national CSVs list 44,268 comparisons across the 17 measures. Only 43,489 have scored hospital rows with intervals. The difference is 598 rate comparisons and 181 excess-days comparisons. I left those 779 out. The reason for that gap remains open. The [build](../pipeline/withdrawal.py) counts IDs on a local connection using facility identifiers as text. The site uses rows without facility IDs and keeps source locators to rerun the label calculations. Distinct reporting IDs refer to the CMS reporting unit and can cover multiple locations.

## How sensitive is that answer?

| Earlier file → target | Measure coverage | Rate differences | Excess-days differences | Combined |
| --- | --- | ---: | ---: | ---: |
| May 2026 → August 2026 | 14 rates and 3 days | 1,699 | 3,143 | 4,842 |
| Same, before endpoint rounding | 14 rates and 3 days | 1,865 | 3,151 | 5,016 |
| April 2025 → August 2026 | 13 rates and 3 days | 1,344 | 1,903 | 3,247 |
| Same, before endpoint rounding | 13 rates and 3 days | 1,432 | 1,911 | 3,343 |
| April 2025 → May 2026, historical check | 13 rates and 3 days | 263 | 1,365 | 1,628 |
| Same, before endpoint rounding | 13 rates and 3 days | 275 | 1,359 | 1,634 |

**Compare like with like.** April has neither hybrid measure. For the same 13 rates and 30,936 August labels, May’s model changes 1,314 and April’s changes 1,344. The two models agree on **1,291 specific changes**, including direction. When tested on the older May release, the April model disagrees with 263 of 29,908 published rate labels. The windows overlap, eligibility varies, and the method changed for several measures. This check cannot certify the August scenarios.

**The most fragile part dominates the total.** Excess days are signed days per 100 discharges. I estimated each side of the interval separately, using the log of the distance to the endpoint, log case volume, and the signed score. They account for 3,143 of 4,842 changes. An earlier CMS method change makes the April-based test particularly difficult to interpret. Read the [separate validation, including held-out states](edac.md). The scenario totals above are neither a confidence range nor counts of confirmed errors.

## Did the same code run?

All three CMS packages inspected contain the same R modeling notebook with an undated change to the hospital ID conversion. After the [ordering simulation](withdrawal-order.md), 12 of 14 August rate measures favor assigning uncertainty by score rank over keeping each hospital’s own modeled width. None of the 13 May rate checks or four August outpatient checks favor rank. Centering the values within states leaves six. Separately removing a smooth trend in provider order leaves three. That step absorbs a median 73.1% of the variance in simulated rank widths and 0.5% in each hospital’s own widths. [Try both checks](../site/paired.html?demo=order&v=stories1). The narrower test can hide the very pattern an order error would produce. None of these checks enters the label counts.

The rate model follows the [hip and knee calculation](benchmark.md#how-the-estimate-works). For each rate measure I fit inverse squared log standard error to case count times the risk-standardized score as a fraction. This product approximates exposure. Observed complication or death counts cannot be recovered from it. I compare the modeled rate interval to the national rate and the signed interval to zero. The lower side is favorable, and touching the benchmark counts as average. I use the archived label as the baseline in every case.

That simple rule recovers **all 35,197 August rate labels** using the printed intervals. It disagrees at six rounded zero boundaries for excess days. An additional 117 hospital-wide mortality estimates lie outside their own intervals in August, compared with zero in May. A percentile interval can exclude the original estimate. This observation alone cannot identify a defect.

## Can I reproduce it?

The [source register](../config/benchmark.lock.json) pins the archives and every selected CSV. April 2025 and May, August, and September 2026 each contribute hospital and national files for complications, deaths, and unplanned visits. Reporting periods remain attached to each measure. The earlier fit never sees August intervals. No modeled label is written into a Silver table or used in a hospital ranking.

```powershell
python -B -m pipeline.benchmark --fetch
python -B -m pipeline.withdrawal --verify
python -B -m unittest tests.test_withdrawal tests.test_withdrawal_order tests.test_withdrawal_days
```

The original patient histories, model fits, and production revision remain unavailable. The strongest next check would be to match a corrected CMS release on the same hospital, measure, and exact reporting window. A later reporting period would answer a different question.
