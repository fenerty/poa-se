# Who stood to gain from one hospital’s wage errors?

Austin P. Fenerty · Present on Admission: Standard Error · December 20, 2026

[Interactive comparison](../site/retirement.html) · [Evidence and editions](../site/tracker.html#retirement) · [Results](../site/retirement-data.js) · [Tests](../tests/test_retirement.py)

**About 95 cents on the dollar would have gone to other hospitals.** In Phoenix, a federal audit found pension errors alongside other wage errors at one of the hospitals that set Arizona’s wage floor. Medicare’s contractor corrected the report. A reconstruction using public hospital volumes puts $10.98 million of the $11.52 million potential increase outside the hospital that submitted the report. The public evidence supports an estimate for all findings together. The pension-only amount remains unknown.

## What the auditors established

[HHS OIG report A-01-17-00510](https://oig.hhs.gov/documents/audit/5837/A-01-17-00510-Complete%20Report.pdf#page=13), PDF pages 4 and 13–15, identifies two problems with the home office’s pension allocation. Dignity Health included general ledger pension expense and assigned allowable home office pension costs to hospital employees. The mixed finding also included corporate officers. It accounted for $2,356,524 of excess Part A wages. Assigning that amount to pensions alone would be misleading.

All findings combined inflated wages and related costs by $12,338,804 and hours by 31,827. St. Joseph’s hourly wage would have been $48.31 instead of $46.85. OIG supplies **both** the hypothetical rural index of 1.0627 and the $11.6 million estimate of excess inpatient base payments prevented. Neither is a measure of money paid out. The contractor made the changes with CMS approval.

### Independent check of Arizona’s exposure

1. Match CCN 030024, including its redesignation from Phoenix area 38060 to rural 03. In [CMS’s FY2019 correction](https://www.cms.gov/medicaremedicare-fee-service-paymentacuteinpatientppsacute-inpatient-files-download/files-fy-2019-final-rule-and-correction-notice), Tables 2 and 3 give $46.8457 per hour and an index of 1.0528. The initial published index of 1.0520 is a separate vintage. It is **not** OIG’s without-correction scenario.
2. Of 66 Arizona rows in corrected Table 2, 54 match the rural value. Verify the geographic and redesignated areas and Table 3 floor indicators. Three were geographically rural, six redesignated and 45 urban. Use the corrected Impact file’s post-reclassification fields for cross-checks. Reconcile 63 common providers against the earlier NBER copy using the corresponding initial rates. Three Table 2 records lack Impact volume. All 54 in the analysis match, and no other Arizona rate falls between the two modeled indexes.
3. For each hospital multiply BILLS by TACMIV36. The 146,607 FY2017 MedPAR cases give 279,360.2525 case-mix-weighted cases. At the full-update national rates from corrected Tables 1A and 1D, the difference per weighted case is `3856.27 × (1.0627 − 1.0528) + 459.41 × (1.0627^0.6848 − 1.0528^0.6848)`. The nonlabor amount cancels. Hold other payment inputs fixed. Round each displayed subtotal independently.

| Hospital group | Providers | Modeled increase |
|---|---:|---:|
| St. Joseph’s | 1 | $542,116 |
| All others | 53 | $10,977,869 |
| All affected | 54 | $11,519,986 |
| Of that total, urban hospitals | 45 | $9,180,269 |

Operating payments account for $10,665,157 and capital for $854,829. The total is 0.69% below the rounded audit estimate. [Appendix C](https://oig.hhs.gov/documents/audit/5837/A-01-17-00510-Complete%20Report.pdf#page=23) substitutes earlier volume for 11 unnamed hospitals and removes closures. Our common-vintage estimate uses CMS Impact volumes throughout. It checks the magnitude independently, conditional on OIG’s alternative index. It cannot reconstruct the hospital’s confidential allocation worksheet.

### Classification and payment can diverge

- [Broward General](https://oig.hhs.gov/documents/audit/9745/A-04-07-06034-Complete%20Report.pdf#page=14) misclassified $1,981,685 of thrift costs. Moving those costs did not reduce total allowable costs. The separate $2,132,961 overstatement involved other costs.
- At [Rhode Island Hospital](https://oig.hhs.gov/documents/audit/5835/A-01-17-00509-Complete%20Report.pdf#page=17), a $1,924,021 overstatement and $23,563 understatement net to $1,900,458 of excess pension costs. The combined audit findings had an immaterial index effect.
- [An earlier OIG review](https://oig.hhs.gov/documents/audit/3467/A-01-05-00504-Complete%20Report.pdf#page=15) found pension overstatements at eight of 21 selected hospitals. Nine had pension or other postretirement overstatements totaling $326,432,136 in wage inputs, including $168,504,763 for pensions. These were targeted audits under earlier rules. They cannot establish a national error rate.

## National comparisons

The [projection](../pipeline/retirement_extract.py) retains original numeric row numbers from 14 annual HCRIS archives and the archived April 2025 release of HOSP10FY2023. The national report index has 86,216 current report keys. The earlier edition contributes 6,083. Every one of 967,098 selected cells joins once within vintage. Preserve report number, provider, period, archive year, status, processing date and worksheet coordinates. An archive year refers to the federal fiscal year in which the reporting period **begins**. October 2022 through September 2023 and July 2023 through June 2024 are both in HOSP10FY2023.

The [SQL](../warehouse/retirement.sql) restricts comparisons to unique whole 12-month reports beginning October 2018 through September 2024, within 50 states and DC. Require a positive S-3 Part IV line 24 that equals the sum above it, and positive Part III line 5. Exclude partial periods, unmatched reports, unbalanced subtotals and territories. This yields 20,222 reports at 3,704 Medicare provider numbers. These are provider-period observations. A provider may span campuses or change scope. The screen does not establish payment eligibility for every filing.

Use the [S-3 form, PDF p. 12](https://www.cms.gov/files/document/r23p240f.pdf#page=12) and [CMS §4005.4, pp. 95–97](https://www.cms.gov/files/document/r24p240i.pdf#page=95). Part IV lines 1–4 cover employer 401(k) contributions, tax-sheltered annuities, nonqualified defined benefit pensions and qualified defined benefit pensions. Line 24 is a subtotal. Part III line 5 reflects wage-related costs after other adjustments and line 6 is the wage total.

| Test | Eligible comparisons | Result | Meaning |
|---|---:|---:|---|
| Compare two releases of the same period | 3,360 | 32 (0.95%) | Line 4 and the sum of lines 1–3 moved in opposite directions by at least $1 million each |
| Compare consecutive years | 16,299 | 226 (1.39%) | Line 4 fell at least $1 million while line 1 rose at least $1 million, across 163 providers |
| Test three consecutive positive amounts | 3,560 | 21 (0.59%) | Middle year exceeded the sum of both neighbors by over $2, at 21 providers in 14 states |

The tests overlap. Missing retirement lines contribute zero to the first two arithmetic comparisons only within a reconciled report. In 176 of the 226 year-to-year shifts the pension amount remained positive. Dempsey had the largest line 1 increase among the 226, up $79,219,938 as line 4 fell $38,262,743. Actual changes in benefits and timing can create the same pattern.

### Same-period changes

Match CCN and both dates. Compare [the archived CMS release](https://web.archive.org/web/20250628102414id_/https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2023.ZIP) with the [October 2026 edition](../config/worksheet.lock.json). Of the 3,360 matches, 307 changed the qualified pension line, 89 moved it opposite the other retirement lines, and 11 offset it exactly within retirement. Only one exact offset also had unchanged Part III benefits. Decatur Memorial moved $8,974,838 between lines 4 and 1. Part III line 5 stayed at $37,722,528 even though line 6 changed. A different report ID or unchanged status code does not identify the person who changed the data or the reason.

### Three-year consistency

For three consecutive averages computed from annual employer cash allocations A through E, the neighboring averages together minus the middle average equal `(A + C + E) / 3`. With consistent scope, three equal annual periods and nonnegative contributions, the result cannot be negative. Allow $2 for whole-dollar rounding. New-plan elections, asset reversions, amended allocations and changes in plans or scope can violate the assumptions. No violation identifies which year would need revision.

Of 12,550 complete windows with nonnegative observed amounts and missing cells provisionally set to zero, 165 would flag, including 41 by at least $1 million. Requiring a positive amount all three years leaves 3,560 windows at 1,092 providers. Seven gaps reach $1 million. The proportions describe this selected sample. The newest year has fewer positive windows, and overlapping windows are not independent.

### Identifying the statewide contributors

Rebuild the [three FY2027 rural variants](wage.md) from the correction files. All ties have identical members. Exclude Puerto Rico, DC and the two states with imputed floors. Retain 48 states, including three where the frontier adjustment subsequently applies. Seven campus entries lack an independent numeric S-3 report. Of 847 unique numeric contributors, 833 match an eligible filing on CCN and exact dates. Both Part III dollar totals agree for 803. The public wage file omits the Part IV detail, so the totals cannot establish which plan components were accepted.

- **Revisions.** 832 contributors have matched versions. Twelve show large opposing movements. Eleven of those twelve match on both published totals. Bartlett Regional is the exception.
- **Positive windows.** 200 eligible middle years belong to a winning group. Two flag, John Dempsey at $8,468,518 and UPMC Greene at $16,541. Both have matching totals. Only Dempsey crossed $1 million. Among the other single-hospital groups, Mary Hitchcock passes the test and Nantucket has three blank pension cells.
- **Adjacent years.** The lookup attributes a transition to its starting report, including Dempsey. Thirteen such starting reports are FY2027 contributors. For reproducibility the generated movements summary also counts 16 transitions ending in a contributor year. These are different date alignments.

## Independent plan check in Maine

For Maine Medical Center (200009), a member of Maine’s ten-provider group, the same fiscal year ended September 2023 appears twice. Report 766073 shows $41,722,363 in nonqualified pensions and no qualified pension cell. Report 827392 shows $36,906,216 in qualified costs and a blank nonqualified line. Line 1 stayed at $27,044,885. Retirement fell $4,816,147, Part IV rose $1,274,475 and Part III benefits rose $3,381,925. Other edits matter. The following report, 844101, shows $38,368,143 on the nonqualified line.

[PBGC](https://www.pbgc.gov/sites/default/files/singleemployerlist.xlsx) links the Maine Medical Center plan to MaineHealth, EIN 010238552, plan 001. [Schedule SB and its contribution schedules](https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets) yield 61 dated deposits across five plan years. Reconcile every plan-year total before regrouping by payment date. Employer deposits for fiscal years 2021–24 were $61.17 million, $40 million, $39.6 million and $40 million. The last two match [MaineHealth’s audit](https://app.fac.gov/dissemination/report/pdf/2024-09-GSAFAC-0000372567), Note 13. The sponsor’s three-year means were $46.92 million and $39.87 million. The audit’s periodic accounting costs were $19.195 million and $25.687 million.

The audit describes multiple hospitals under one EIN. The disclosed 457(b) is employee-funded. That does not establish the presence or absence of a separate nonqualified defined benefit plan. A sponsor total cannot be assigned to one CCN. The [FY2028 preliminary file](https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/wage-index-files/fy-2028-wage-index-home-page) matches the next-year Part III lines 5 and 6 for Maine and Connecticut. It supplies neither final rates nor a plan breakdown.

## Connecticut payment scenarios

**Update from the [four original filings](dempsey.md).** The $8.47 million gap only appears when the earlier reports have been revised and the last one remains at its original amount. These stress tests illustrate exposure. The evidence no longer supports using that gap to identify a particular erroneous year.

[The earlier investigation](connecticut.md) supports the state payment to the precision of the audit. Qualified pension amounts in provider 070036’s reports for June 2023, 2024 and 2025 were $29,794,225, $51,844,310 and $13,581,567. If **only the middle amount** changes, subtracting $8,468,518 makes it equal the sum of the two neighbors. This is a mathematical stress test. It assumes a dollar-for-dollar reduction in eligible costs, holding other lines and exclusions fixed. Changing a neighboring allocation instead could leave FY2027 unchanged.

| Assumption | Floor | Standard operating reduction | Other 25 providers |
|---|---:|---:|---:|
| Change a label alone | 1.2980 | $0 | $0 |
| Lower middle-year benefits by $8,468,518 | 1.2702 | $16,210,578 | $15,630,381 |
| Substitute the full earlier benefit total, down $37,300,166 | 1.1755 | $35,487,333 | $33,955,445 |

Recompute Dempsey’s adjusted wages with final hours and occupational mix. In the middle scenario divide $385,864,710.63 by 5,027,623 hours. Round to $76.75, divide by $58.82, round to 1.3048, multiply by 0.973452 and round to 1.2702. Both lower scenarios remain above competing Connecticut variants. National values are held fixed.

For each of 26 matched numeric providers use the greatest of the simulated floor, applicable pre-floor geographic or reclassified rate and 95% of 1.2890 rounded half up to 1.2246. In the middle scenario 20 take 1.2702 and six take 1.2727. In the full reversion 19 take 1.2246, one takes 1.2452 and six take 1.2727. Ignoring these protections would turn the latter estimate into $73.28 million.

Multiply each index difference by $4,519.68 and corrected Impact fields CASETA44 and TACMIV44. These are FY2025 MedPAR volumes and case mix under FY2027 rules. Sum before rounding. Exclude terminated 070012 and assign no additional volume to two campus rows. A campus-specific routing difference cannot be apportioned with these inputs. Omitting the three hospital-specific rate providers gives $15.90 million and $34.80 million. Using October provider-file routing instead gives $16.21 million and $35.42 million. This models the standard operating component only. It omits capital, add-ons, actual payment elections, national redistribution and claim-level effects. The alternatives are neither additive nor a range of overpayments.

### A second test using the following year’s payroll

Report 843452, year ended June 2025, has $295,034,051 of salaries on S-3 Part II, numeric row 15997251. The [hospital’s external audit](https://audit.media.uconn.edu/wp-content/uploads/sites/3222/2023/05/25.12.11-Public-Session-Final-Packet-Revised-Final-Packet.pdf#page=54) reports $295,034,052 on PDF page 54. Part IV line 1, row 15997383, is $88,538,653, exactly equal to the “State of Connecticut-Retirement” amount on A-8-1. That is 30.01% of the Medicare salary figure.

The [state program summary](https://osc.ct.gov/wp-content/uploads/2025/06/ARP-Summary.pdf#page=1) identifies the Alternate Retirement Program as a 401(a) plan. The audit’s pages 84–85 confirm employer rates of 6.5% or 7% depending on tier. Even applying 7% to every salary dollar, regardless of participation and caps, produces only $20,652,383.57. To generate line 1 from regular ARP contributions alone would require $1,264,837,900 of eligible salaries, 4.29 times the reported payroll.

This rejects a single-plan interpretation. Line 1’s label cannot tell us what else was bundled or whether another year’s charges were included. Note 10 on PDF page 92 describes $88.6 million of broader state funding that includes postemployment benefits and administration. The $88,538,653 entry is $11,347 below the lower limit for rounding to $88.6 million. Only the two Medicare cells agree exactly. The FY2028 preliminary wage file carries the same Part III totals. No inference about an allowed FY2028 rate or the earlier FY2027 floor follows from this test.

## Reproduction and next evidence

Follow the [Phase 2 runbook](runbook.md#patient-origins-and-downstream-use). The [source lock](../config/retirement.lock.json) pins 20 additional records plus the report index and 15 derived extracts. The [builder](../pipeline/retirement.py) ties them to the prior edition and verifies the [national screen](../pipeline/retirement_screen.py), [historical audits](../pipeline/retirement_audits.py), [pension deposits](../pipeline/retirement_plans.py) and [Connecticut pricing](../pipeline/retirement_rates.py). The portable edition contains results and source coordinates. Original archives remain local.

The [new review](dempsey.md) recovered the hospital originals, departmental reclassifications and direct-contribution schedules. The smallest decisive record is still Dempsey’s FY2024 S-3 Part IV line 4 worksheet showing contribution dates, plan types and provider allocations for each year, together with the FY2025 roll-forward and contractor adjustments. Seek the equivalent Maine schedule before pricing its line switch. No contemporary reimbursement error has been established.
