# Did one hospital inflate Connecticut’s Medicare wage floor?

Austin P. Fenerty · Present on Admission: Standard Error · December 20, 2026

[Interactive comparison](../site/dempsey.html) · [Source receipts](../site/tracker.html#dempsey) · [Results](../site/dempsey-data.js) · [Earlier investigation](connecticut.md) · [National comparison](retirement.md)

**The revision raised the benchmark under the final rules. The evidence does not establish that the higher rate was wrong.** Comparing Dempsey’s original filings removes an $8.47 million warning. Two earlier reports changed while the newest one still agrees with the original submission. The public Medicare files show the dollars that reached the wage calculation. They do not establish who initiated the changes or the amount allowable for each retirement plan.

## Start with the hospital’s copies

Connecticut’s [Office of Health Strategy](https://dphhrswebportal.ct.gov/FinancialDocuments) retains Medicare reports by hospital and year. Select John Dempsey Hospital, facility 026, then the fiscal year and the as-filed Medicare PDF. The direct links below may require an active portal session. The state holds copies of hospital submissions. The copies provide independent custody of an earlier version, not independent verification of the dollars.

Match Medicare CCN 070036 and exact July–June periods. Each date below is the hospital’s fiscal end. Compare S-3 Part IV line 4 with the October 2026 editions of the CMS cost report archives. Preserve blank fields. For June 2024 the hospital printed $0 on line 1 and the early CMS numeric extract omitted that cell.

| June end and original | Original pension | Later CMS amount | Change | Later report ID | Wage cycle |
|---|---:|---:|---:|---|---|
| [2022 p. 20](https://dphhrswebportal.ct.gov/FinancialDocuments/HRSAttachment_Download?aid=5714#page=20) | $23,139,191 | $24,200,517 | +$1,061,326 | 840948 | FY2025 |
| [2023 p. 20](https://dphhrswebportal.ct.gov/FinancialDocuments/HRSAttachment_Download?aid=7008#page=20) | $24,863,822 | $29,794,225 | +$4,930,403 | 791656 | FY2026 |
| [2024 p. 19](https://dphhrswebportal.ct.gov/FinancialDocuments/HRSAttachment_Download?aid=8409#page=19) | $22,213,836 | $51,844,310 | +$29,630,474 | 830234 | FY2027 |
| [2025 p. 19](https://dphhrswebportal.ct.gov/FinancialDocuments/HRSAttachment_Download?aid=9684#page=19) | $13,581,567 | $13,581,567 | $0 | 843452 | FY2028 preliminary |

Under [Medicare’s usual three-year averaging method](https://www.cms.gov/files/document/r24p240i.pdf#page=95), with equal years, consistent allocations and nonnegative inputs, the middle average cannot exceed its neighbors combined. The original FY2024 figure sits $16,231,553 below that sum. Using the latest reports puts it $8,468,518 above. The swing is exactly $29,630,474 minus $4,930,403. This is a change in the evidence available for testing, not an adjudication of any of the reports.

If both earlier amounts hold, FY2025 line 4 would need to reach $22,050,085 to pass this test. That threshold is not a forecast. The [national screen](retirement.md) accurately identifies the mixed-version gap. Its $16.21 million example assumed only the middle figure fell. The originals show why treating that assumption as a correction would be premature. The other national flags also require review of editions before drawing conclusions.

## What reached the wage files?

The [state report reader](../pipeline/dempsey_ohs.py) checks all four submissions and two state variance reports. The [comparison](../pipeline/dempsey_records.py) then matches Part III lines 5 and 6 independently to seven federal S-3 files. Each join is one CCN and one exact reporting period. The public wage files omit Part IV lines 1 and 4. The CMS cost reports supply that split.

| Wage file | Preliminary row | Final or corrected row | Original benefits | Later benefits |
|---|---:|---:|---:|---:|
| [FY2025](https://www.cms.gov/medicare/medicare-fee-service-payment/acuteinpatientpps/wage-index-files/fy-2025-wage-index-home-page) | 546 | 526 | $93,577,282 | $95,726,247 |
| [FY2026](https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/wage-index-files/fy-2026-wage-index-home-page) | 541 | 530 | $106,373,633 | $110,725,626 |
| [FY2027](https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/wage-index-files/fy-2027-wage-index-home-page) | 535 | 521 | $91,915,407 | $129,215,573 |
| [FY2028](https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/wage-index-files/fy-2028-wage-index-home-page) | 533 | Pending | $175,200,311 | Pending |

For FY2027 the interim January release, updated in February, reports $129,214,371. The April file adds $1,202. The respective file creation dates were October 9, 2025 and February 23, 2026. They are not decisions or approval dates. The original HCRIS record 793196 and its replacement 830234 both retain status 1 and the same receipt date. [The earlier reconciliation](connecticut.md) accounts for every dollar of the $37,300,166 change in benefits. Total wages increased $38,897,238.

### Visible adjustments and missing support

The hospital’s Worksheet A-6 group Q moves in-kind retirement expenses between cost centers. FY2024’s $93,291,538 across 45 centers agrees with both federal versions. FY2025’s $85,392,614 spans 47. These amounts cannot be added to the A-8-1 state payments or used as pension deposits.

In the later FY2024 HCRIS file two new A-6 groups carry the label “WAGE INDEX.” The [builder](../pipeline/dempsey_records.py) checks the actual coordinates rather than assuming consecutive lines. WI skips line 38.

| Group | Alpha rows | Numeric rows | What reconciles |
|---|---|---|---|
| Q | 2429418–2429507 | 12467899–12467992 | Same amount and distribution in both editions |
| WI | 2429520–2429611 | 12468032–12468219 | Salaries rise $55,723 and other costs fall by the same amount |
| WJ | 2429612–2429619 | 12468220–12468237 | $5,012,879 in salaries moves out of administrative center 5.06 |

WJ assigns $2,761,678 to plant operations, $1,035 to laundry, $1,776,321 to housekeeping and $473,845 to medical records. All three groups balance. The wage labels establish that reclassifications were recorded. They cannot identify who requested them, explain the retirement revision or substitute for an adjustment letter.

## How much did the choice of inputs matter?

Dempsey was the only contributor to the winning FY2027 rural group in Connecticut. Replace the complete wage and hour inputs with the preliminary version while holding final geography, occupational survey, midpoint, national denominator and normalization fixed. In a separate calculation change only benefits. Neither result is a historical rate that CMS paid.

| Input choice | Adjusted wages | Adjusted hours | Hourly wage | Floor |
|---|---:|---:|---:|---:|
| All original wage inputs | $356,366,601.19 | 5,042,118 | $70.68 | 1.1697 |
| Earlier benefits only | $357,106,522.35 | 5,027,623 | $71.03 | 1.1755 |
| Published basis | $394,311,651.82 | 5,027,623 | $78.43 | 1.2980 |

Round hourly wages to cents, divide by $58.82, round the index to four places, multiply by 0.973452 and round again. The other Connecticut groups cannot overtake the winner under either reduction. All 26 matched providers have local rates or annual decline limits above both low scenarios. Applying [the protected payment model](retirement.md#connecticut-payment-scenarios) gives exactly the same result under either alternative.

At fixed FY2025 volume the difference in standard inpatient operating amounts is $35,487,333.36, including $33,955,445.23 outside Dempsey. Excluding three providers with hospital-specific rates gives $34,802,299.49. The calculation holds national factors constant and excludes one terminated provider, separate campus volume, add-ons, capital and actual claim elections. A correction of previously omitted eligible payments could produce the entire increase legitimately.

## Can the contribution schedules settle the question?

[The FY2023 audit, PDF p. 50](https://health.uconn.edu/wp-content/uploads/2024/10/Signed-JDH-Financials-FY2023.pdf#page=50) shows hospital SERS contributions of $36,809,634, $43,644,786 and $55,514,986 in FY2021–23. [The FY2024 audit, pp. 47 and 71](https://health.uconn.edu/wp-content/uploads/2024/12/Signed-JDH-Financial-Statement.pdf#page=47) corroborates the last two. From July 2023, state funding replaced direct hospital payments. [The FY2025 packet, pp. 81, 97 and 99](https://audit.media.uconn.edu/wp-content/uploads/sites/3222/2023/05/25.12.11-Public-Session-Final-Packet-Revised-Final-Packet.pdf#page=81) shows zero direct payments and separate schedules for other postemployment benefits. Zero direct contributions cannot be read as zero contributions on behalf of the provider.

**The missing reconciliation starts before the change in payer.** The two earlier SERS amounts alone sum to $99,159,772. If both count in full, three times the original FY2024 pension average is already $32,518,264 short before adding any current-year contribution. The revised average would require a further $56,373,158. Even the FY2021–23 SERS mean, about $45.32 million, differs from the $29.79 million revised Medicare figure. Scope, allocation, timing and permitted costs must be reconciled first.

The $88,891,422 in the earlier analysis was three times the **change** in the pension line. Interpreting that as a newly included payment requires unchanged prior allocations. The $56,373,158 above assumes the earlier SERS schedule counts in full. Neither calculation measures a verified FY2024 plan deposit.

### State payroll check

[Connecticut OpenPayroll](https://data.ct.gov/Government/State-Employee-Payroll-Data-Calendar-Year-2015-thr/9m78-yc88/about) covers the whole University of Connecticut Health Center under UHC72000. Use department ID even where the text label is blank. The [state verifier](../pipeline/dempsey_state.py) compares aggregates by year, status and sign. No person-level records enter the review package. The payroll data have no hospital fund field. The separate spending extract for Fund 21002 has only an operating expense account for the years checked.

For FY2025 the hospital alone reported $88,538,653 on the 401(k) line. The entire center recorded $27,738,626.69 of ARP fringe net and $27,748,139.96 counting every positive entry before offsets. The hospital line exceeds that larger figure by $60,790,513.04. The payroll field cannot explain the line on its own. The hospital already showed $88,538,653 in its original state-hosted Medicare filing.

These are payroll recovery charges. The [federal agreement](https://osc.ct.gov/wp-content/uploads/2024/06/FY-2024-SWCAP-Federal-Agreement-Information.pdf#page=3) gives a FY2024 ARP rate of 12.23%. For FY2025, 42,094 of 42,359 positive ARP entries match the 11.51% rate within two cents. The [Comptroller](https://osc.ct.gov/wp-content/uploads/2024/06/2024-12.pdf#page=2) explains that recovery rates include other costs and later accounting transfers can be absent from payroll. These percentages differ from the 6.5% and 7% employer contributions to participant accounts.

All retirement payroll components total $195,659,610 across the agency in FY2025, outside the rounding interval for the broader audited $195.5 million. The extracted gross and earnings components differ by $95,400 and $132,700 in FY2024 and FY2025, respectively. The fringe components balance separately. No difference here can be interpreted as a disallowance or used to price a prior year.

## Who reviewed the wage data?

[CMS’s FY2027 final rule, 91 FR 49790–94](https://www.govinfo.gov/content/pkg/FR-2026-08-04/html/2026-15833.htm) states that the contractors did not perform desk reviews of wage data in that cycle. CMS performed its own checks for unusual data. Contractors still transmitted changes and handled correction requests. This statement does not apply to all forms of review or other payment years.

The [review verifier](../pipeline/dempsey_mac.py) joins the included and deleted files by provider. All 3,072 identifiers reconcile. January’s 66 exclusions became 59 after eight restorations and one new exclusion. Dempsey was included both times. CMS can change data and still include a provider. The public lists do not establish whether its pension calculation was examined. An unrelated appeal, 23-0027, concerns June 2019 Medicaid days.

### Records that could resolve the case

1. **UConn Health.** The completed Wage Index Pension Cost Schedule or equivalent, allocated yearly receipts for each plan, FY2025 roll-forward, reconciliation to the $98,153,779 state retirement entry, journal transfers, submission attachments and responses. The [UConn records site](https://publicrecords.uconn.edu/make-a-request/) returned no matches for four targeted searches. Its request log cannot establish that records do not exist.
2. **CMS and National Government Services.** Seek CMS-held copies of revision submissions, HCRIS HDT transmissions, supporting schedules, any CMS review findings and any reconsideration or appeal records. Contract 75FCMC22C0003 covers Jurisdiction K. 13001 is a two-state roll-up and 13101 identifies Connecticut Part A. [CMS guidance, pp. 36–38](https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/ge101c06.pdf#page=37) limits direct contractor disclosure of certain records. An [agency records request](https://www.cms.gov/medicare/regulations-guidance/legislation/freedom-information-act-foia-service-center/how-file-privacy-act-request) permits CMS to review releasability.
3. **Next public check.** The [FY2028 timetable](https://www.cms.gov/files/document/fy2028-hospital-wage-index-development-time-table.pdf#page=1) schedules revised public files for January 29, 2027. Check for a changed June 2025 record, then verify the underlying pension split before rerunning the three-year comparison. A change in total benefits alone would be insufficient.

[Reproduction instructions](runbook.md#patient-origins-and-downstream-use) · [33 additional receipts](../config/dempsey.lock.json) · [Independent tests](../tests/test_dempsey_records.py). This edition is local. The offsets, conditional estimates and two different output years must remain separate.
