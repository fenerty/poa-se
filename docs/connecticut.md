# What changed in Connecticut’s Medicare wage data?

Austin P. Fenerty · Present on Admission: Standard Error · December 20, 2026

[Follow-up with the hospital’s original reports](dempsey.md) · [National pension screen and protected payment scenarios](retirement.md) · [Interactive comparison](../site/connecticut.html) · [Federal payment integrity](../site/federal.html) · [Source receipts](../site/tracker.html#connecticut) · [Results](../site/connecticut-data.js)

Two questions share a Medicare release. One concerns the legitimacy of a hospital input. The other concerns the effect of using a stale text file in an unrelated research project. There is no evidence that a Connecticut reporting error caused the file discrepancy.

## A state payment was in both filings

**The amount has substantial independent support. The allocation remains unresolved.** John Dempsey Hospital, CCN 070036, reported one fiscal period from July 1, 2023 through June 30, 2024. The FY2023 HCRIS archive groups reports by start year. Those wages enter the federal FY2027 payment calculation.

The [June 28, 2025 snapshot](https://web.archive.org/web/20250628102414id_/https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2023.ZIP) preserves the April 15, 2025 CMS archive. The [selected archive](../config/worksheet.lock.json) has a different digest and an October 5, 2026 modification date. Match each by provider, service period, contractor 13001 and file creation date. Both give November 25, 2024 as receipt date and status 1. The second record establishes a revision. These records alone do not establish a formal provider amendment, a final audit or who made the adjustment.

| Field | Earlier version | Later version | Change |
| --- | ---: | ---: | ---: |
| Report number | 793196 | 830234 | |
| Report row | 4531 | 4007 | |
| Processed | Dec 12, 2024 | Feb 27, 2026 | |
| A-8-1, line 4.09, col 4, state retirement | $98,153,779 | $98,153,779 | $0 |
| S-3 Part II line 1 col 2, salaries | $264,042,862 | $264,042,862 | $0 |
| S-3 Part IV line 1, 401(k) employer contributions | Blank | $9,318,715 | +$9,318,715 |
| Part IV line 4, qualified defined benefit plan | $22,213,836 | $51,844,310 | +$29,630,474 |
| Part IV line 24, total | $95,733,967 | $134,683,156 | +$38,949,189 |
| Amount excluded from the wage subtotal | $3,818,560 | $5,467,583 | +$1,649,023 |
| Part III line 5, wage-related costs | $91,915,407 | $129,215,573 | **+$37,300,166** |

Use the A-8-1 label in alpha rows 2734634 and 2429718 and the associated numeric rows 14377789 and 12468373. The earlier Part IV line 4 is numeric row 14382596. The later lines 1 and 4 are rows 12473193 and 12473194. No earlier line 1 numeric cell is present. Its contribution to the sum is zero. All other reported detail lines in Part IV are unchanged. Part II lines 19, 23 and 25 change by +$1,018,025, +$694,228 and −$63,230. Subtract their net change from the Part IV increase. Part II lines 17 and 22 independently sum to Part III line 5 in each release. A-8-1 is a cross-check within each filing. Never add it to S-3.

The [original hospital statements](https://health.uconn.edu/wp-content/uploads/2024/12/Signed-JDH-Financial-Statement.pdf#page=18) show $264,042,860 of salaries, $2 below both reports. Compare the original period on its original accounting basis. The [subsequent audit packet](https://audit.media.uconn.edu/wp-content/uploads/sites/3222/2023/05/25.12.11-Public-Session-Final-Packet-Revised-Final-Packet.pdf#page=67) restated FY2024 salaries by $1,794,878 and fringe benefits by $137,260.

## What can be verified independently?

The [Connecticut statewide audit, PDF p. 47](https://wp.cga.ct.gov/apa/wp-content/cgacustom/reports/FullReports/STATEWIDE%20FULL_20250327_FY2024.pdf#page=47) confirms state funding began July 1, 2023. The [hospital’s subsequent audited statements, Note 10](https://audit.media.uconn.edu/wp-content/uploads/sites/3222/2023/05/25.12.11-Public-Session-Final-Packet-Revised-Final-Packet.pdf#page=92) identify $98.2 million for the hospital in FY2024 and $88.6 million in FY2025. These figures include other postemployment benefits and administration.

The [reporting instructions, §4005.4](https://www.cms.gov/files/document/r24p240i.pdf#page=96) generally average three years of qualifying cash contributions, including contributions paid on behalf of a hospital. For a shared plan the hospital’s allocation is determined separately for each year. The [form, PDF p. 12](https://www.cms.gov/files/document/r23p240f.pdf#page=12) distinguishes retirement plans and administrative expenses.

If only one year of that average changed, the implied additional contribution is 3 × $29,630,474 = $88,891,422. Add the separate $9,318,715 entry once. The resulting **$98,210,137** and the A-8-1 **$98,153,779** both fall within the $98,150,000 to under $98,250,000 interval that rounds to $98.2 million. The two reconstructions differ by **$56,358**. Nothing located assigns that residual to a specific cost. This inference assumes unchanged earlier contributions and allocation, full years and no other pension adjustments.

Three checks limit the conclusion.

1. The [Comptroller’s FY2024 memo](https://osc.ct.gov/wp-content/uploads/2023/08/2023-16.pdf#page=1) explains that retirement rates bundle other benefits. The funding disclosure cannot identify the portion eligible on each Medicare line.
2. For July 2024 through June 2025, record 843452, status 1, processed September 15, 2026, A-8-1 and Part IV line 1 both show $88,538,653. The line 4 pension amount is $13,581,567. Three times that is $40,744,701, less than the single $88,891,422 contribution inferred above for a year still inside the averaging window. An unchanged allocation of nonnegative contributions cannot explain both results. The next report may use a different classification or reflect a revision. Its state amount also falls $11,347 short of rounding to the audit’s $88.6 million. Keep the periods separate.
3. The FY2024 audit reports an $89,392,316 operating loss. Six pension and other postemployment accounting entries on PDF p. 20 sum to $122,832,257. Excluding them yields $33,439,941 of operating income, consistent with [management’s own reconciliation, PDF p. 4](https://health.uconn.edu/wp-content/uploads/2024/12/Signed-JDH-Financial-Statement.pdf#page=4). Those entries measure accounting changes and do not identify eligible cash contributions.

The decisive records would be the FY2022–25 plan allocation and contribution worksheets, with any prefunding and reclassification entries, and the Medicare contractor’s adjustment schedule. No outreach was made.

## How much did that input matter?

| FY2027 release | Source row | Part III line 5 |
| --- | ---: | ---: |
| Preliminary | 535 | $91,915,407 |
| January 30 and proposal | 523 | $129,214,371 |
| April 30 | 523 | $129,215,573 |
| Final rule and correction | 521 | $129,215,573 |

Only $1,202 changed after proposal. Dempsey’s payment classification also changed. For a one-input comparison use the corrected classification and hold the rest of the data fixed. The [calculation](../pipeline/dempsey.py) follows [91 FR 49795–97](https://www.govinfo.gov/content/pkg/FR-2026-08-04/pdf/2026-15833.pdf#page=228). It applies the provider’s excluded-hours fraction 0.03614 and overhead fraction 0.31689, the 1.00721 time adjustment, a nursing share of 0.35554 and an occupational mix factor of 1.00502. The adjusted wage difference is $37,205,129.47 for 5,027,623 hours.

Using the earlier subtotal would give $71.03 per hour and a 1.1755 benchmark. The revised input reproduces $78.43 and 1.2980. Both hold the national average at $58.82 and the multiplier at 0.973452. The second rate matches all 27 numeric Connecticut providers. The first is hypothetical. A statewide payment estimate would also need alternative classifications, caps, national adjustments and volume. See the [national reconstruction](wage.md).

## Did a published analysis use the stale CMS text?

**Yes, in public exploratory research.** The November 12, 2026 [perfRDD write-up, section 6](https://github.com/daniel-j-zou/perfRDD/blob/7b3c55e64046ddb93a0eb308ca808ffa6e19b569/experiments/datasets/simulations/dose_schedule/dose_applications_eval.tex#L331-L346) reports an inconclusive Medicare wage result. The report credits Claude for Daniel Zou. Its [source selection](https://github.com/daniel-j-zou/perfRDD/blob/7b3c55e64046ddb93a0eb308ca808ffa6e19b569/experiments/datasets/medicare_wage_index/adapter.py#L54-L69) specifies the exact member `CMS-1849-CN Table 2.txt`. The [research notes](https://github.com/daniel-j-zou/perfRDD/blob/7b3c55e64046ddb93a0eb308ca808ffa6e19b569/experiments/datasets/medicare_wage_index/README.md#L213-L242) identify the download date and edition. The publicly available text, code and reproduced results strongly support use. There is no separate log attesting to the original run. No peer-reviewed paper or news article using that file was identified in the searches of public code, research and trade coverage.

The research used Table 2 annual hourly wages for prior cost reports. It did not use the FY2027 payment index as the exposure in this regression. The 2,671 rate differences from the [file comparison](wage.md) are a separate count.

### Independent linear check

The [published linear check](https://github.com/daniel-j-zou/perfRDD/blob/7b3c55e64046ddb93a0eb308ca808ffa6e19b569/experiments/datasets/medicare_wage_index/README.md#L168-L175) measures the log wage difference per point of Medicare’s low-wage adjustment. The project’s broader non-linear models are outside this replay. Publisher code was inspected as text only.

1. Read CMS Table 2 for FY2016–27 and [NBER impact data](https://data.nber.org/cms/impact/) for FY2016–23. Preserve the selected member for each year in `replay.editions`. Use unique numeric CCNs, omit blank identifiers and exclude Maryland, Puerto Rico and binding caps for the analysis. Match annual impact rows once. Preserve the most recent nonblank hourly wage by CCN and cost-report start year. A wage labeled FY2027 measures the FY2023 outcome.
2. Reproduce the [design and filters](https://github.com/daniel-j-zou/perfRDD/blob/7b3c55e64046ddb93a0eb308ca808ffa6e19b569/experiments/datasets/medicare_wage_index/adapter.py#L243-L320). The award is half the positive gap to the year’s threshold, measured in points of 0.01 each. Use zero before FY2020 and thresholds of 84.57, 84.69, 84.37 and 84.27 through FY2023. Use the documented hospital, lagged wage, region and year controls. Filter to prior index below 1.00, then trim score residuals to the 0.5th through 99.5th percentiles among recipients. Refit the score on retained observations. Estimate a linear award coefficient with the controls and a cubic in the residual. Cluster standard errors by hospital and use 1.96 standard errors for the displayed interval.
3. Replace FY2027 H–J with the named correction worksheet, including restored CCN 250078. Keep wage precision at four decimals. Columns H and I are unchanged for shared numeric CCNs. Column J changes for 2,396 of 3,178. Hold the original cohort for a separate sensitivity test.

| Version | Complete rows | Retained | With adjustment | Slope | Standard error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Text | 23,163 | 14,547 | 2,495 | −0.00135747 | 0.00102800 |
| Corrected, filters reapplied | 23,164 | 14,549 | 2,496 | −0.00135777 | 0.00102749 |
| Corrected, original cohort | 23,164 | 14,547 | 2,495 | −0.00135742 | 0.00102797 |

All three estimates round to −0.0014 with a 0.0010 standard error across 2,213 providers. All three intervals include zero. The 1,302 changes in retained wages include 532 increases and 770 decreases, all for FY2023. The largest absolute change was $0.0101 an hour. Restoring 250078 adds its FY2023 observation and changes trimming enough to admit 450097 for FY2019. No original records dropped. The linear check offers no evidence of a reversal. It cannot prove absence of an effect.

### Older numbers and corrected controls

[Brian Cotter’s September 3 Cleveland projection](https://www.linkedin.com/posts/briandcotter_hfma-rcm-cms-activity-7501232545099853824-n06q) used the then-current 0.8812 for 20 of 21 hospitals. [Bright Spot Insights](https://brightspotinsights.com/drg-impact-fy2027/) identifies the July release. The [September 29 correction](https://www.govinfo.gov/content/pkg/FR-2026-09-29/html/2026-19946.htm) came later. For Cleveland Clinic, the increase over 0.8767 became 0.0121 instead of 0.0045, or 2.69 times the original increase. This is a comparison of index changes only. The original post cannot prove use of the later text member.

[Hospital Reimbursement](https://hospitalreimbursement.org/hospitals/360180) shows Cleveland Clinic at 0.8888. [MedicaidRate](https://medicaidrate.com/medicare-rates/ipps/ohio) cites the corrected workbook. Its Youngstown-Warren amount reproduces as $4,245.76 × 0.8888 + $2,602.24 = $6,375.87. Holding the corrected base constant and using the stale index would give $6,343.60.

## Replay and scope

Local edition `e5520d7a1f285ae9` depends on wage edition `31e0448547562ee3`. The [35 additional receipts](../config/connecticut.lock.json) include source digests and capture dates. The [runbook](runbook.md#patient-origins-and-downstream-use) describes the offline review. In the full checkout, run `python -B -m pipeline.connecticut --verify` and `python -B -m unittest discover -s tests -p "test_connecticut.py"`. The review package contains the results, code and locators. Raw archives remain local.

[Evidence checks](../pipeline/connecticut.py) · [Medicare reconciliation](../pipeline/dempsey.py) · [Research reconstruction](../pipeline/wage_replay.py) · [Tests](../tests/test_connecticut.py)
