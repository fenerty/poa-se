# Did a stray digit reach Medicare’s payment system?

Austin P. Fenerty · Present on Admission: Standard Error · December 20, 2026 · Local edition `70afea75f13c05e9`

[Try the calculation](../site/payments.html) · [Aspirus](../site/ancillary.html#fund) · [Source receipts](../site/tracker.html#payments) · [Row locations and results](../site/payments-data.js) · [Replay](../pipeline/payment_path.py)

**Seven rates matched.** I traced three suspect hospital charges to the calculations behind the interim amounts Medicare contractors load for inpatient claims. Changing the charges in a replay shifts $372,741.03 toward the three hospitals over three federal years. The public records establish the rates. Confirming the proposed charges would require ledgers or authoritative revisions. Confirming a payment difference would also require settlement records.

## From charges to costs

The [national review](ancillary.md) tested 72,558 comparable filings and found seven where deleting one digit reconciles a discrepancy of at least $1 million within $5 on the inpatient side, outpatient side and total at both ancillary and hospital levels. Those are candidates. The screen cannot estimate a national error rate. The three largest also have state financial records supporting the lower revenue amounts and adjacent years supporting the scale of the proposed charges.

For these three filings, divide Worksheet C part I line 202 column 3 costs by column 8 charges. Round the ratio to six places. Follow [S-10 instructions](https://www.cms.gov/files/document/r18p240ipdf.pdf#page=128) for the charity care and bad debt components of line 30. Apply the ratio only to the charge-based components. Preserve other costs, deductions and receipts. The term uncompensated care here excludes the separate worksheet calculations of Medicaid and other public program shortfalls.

| Provider and year | Original ratio | Tested ratio | Line 30 as filed | Replayed line 30 |
|---|---:|---:|---:|---:|
| 050324 Scripps 2021 | 0.120732 | 0.154442 | $4,996,579 | $6,047,517 |
| 050775 Temecula 2021 | 0.120290 | 0.129440 | $4,041,087 | $4,332,612 |
| 050007 Mills 2019 | 0.213277 | 0.265553 | $7,700,647 | $9,309,375 |

There are two checks on the proposed reductions. Substituting gross revenue for charges produces the same rounded line 30 results. A [March 2023 CMS extract](https://www.cms.gov/files/zip/fy2024-ipps-fr-hcris-data-file.zip) predates all three payment tables. Its 2021 observations 441 and 2,312 (report IDs 715401 and 720931) have the same charges, relevant cost components and S-10 totals as the later filings 760320 and 799640. This establishes persistence across versions. I cannot identify the exact source report IDs in each intervening CMS freeze.

**Merger check.** The FY2025 workbook’s Mergers sheet row 8 adds $17,251 from acquired provider 050754 to Mills. The combined 2019 amount is $7,717,898. Keep this partial period fixed in the test. FY2023 and FY2024 instead start with $7,712,854 for Mills before adding the same $17,251. I excluded both earlier years. The workbook labels give differing vintages for mergers and payment data.

## Which hospitals receive a share?

Under [42 CFR 412.106](https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-B/part-412/subpart-G/section-412.106), the usual disproportionate share hospital test combines the Medicare SSI day fraction and a Medicaid day fraction for people without Medicare Part A entitlement. The usual threshold is at least 15%. An alternative route and special rules also exist. The traditional Medicare DSH payment is generally 25% of the pre-ACA formula amount. The uncompensated care pool uses an estimate of the other 75% and the statutory uninsured adjustment. Factor 3 distributes that pool. The charge test changes neither the eligibility determination nor the pool.

I rebuilt annual national denominators, averaged each projected recipient’s positive annual shares over up to three years, rescaled the shares to sum to one and checked every published projection before changing any input. Zero-dollar projected entries stay in the population. This reproduces these editions. Supplemental payments for certain providers are separate.

| Allocation workbook | Projected rows | Pool | Modeled shift toward affected hospitals | Other rows lower |
|---|---:|---:|---:|---:|
| [FY2025 IFC](https://www.cms.gov/files/zip/fy-2025-ipps-final-medicare-dsh-supplemental-data-file.zip) | 2,398 | $5,705,743,275 | $163,473.32 | 2,361 |
| [FY2026 Data](https://www.cms.gov/files/zip/fy2026-ipps-fr-medicare-dsh-supplemental-data-file.zip) | 2,364 | $7,713,127,500 | $102,585.51 | 2,310 |
| [FY2027 CN](https://www.cms.gov/files/zip/fy2027-ipps-fr-medicare-dsh-supplemental-data-file.zip) | 2,274 | $7,939,472,850 | $106,682.20 | 2,225 |

**Correction to the earlier estimate.** The previous $75,771.10 replay correctly described the FY2025 correction notice, which has 2,400 projected recipients. That ZIP’s text tables omit the subsequent interim rule. The IFC FY2025 Excel tab matches [Table 18](https://www.cms.gov/files/zip/fy-2025-ipps-final-rule-table-18.zip) and the contractor files. Testing only Scripps and Temecula gives $75,762.24 there and $285,029.95 over three years. The three-hospital test replaces that FY2025 scenario. Do not add the scenarios. Recomputing the denominators changes all three projections.

In the combined test other projections fall $372,741.68 in aggregate. Of the other 7,029 rows, 6,896 decrease, 128 are unchanged and five increase after normalization. Rounding individual payments changes the combined residual by 65 cents. Hospital-years can include the same provider several times.

**Controls.** St. Francis 330182, report 819886, matches the FY2027 table’s $10,445,053 cost but has no projected payment. Good Samaritan 330286, report 837478, has a projected payment but reports $14,443,457 compared with $17,868,008 in the table. The available Good Samaritan filing was processed after the March 2026 cutoff. I excluded both from the test.

## What actually reached Medicare pricing?

[CMS Change Request 13734, p. 12](https://www.cms.gov/files/document/r12869cp.pdf#page=12) instructs contractors to enter the estimated payment per claim in field 57. Divide the projection by the rounded historical average discharge count, using two years for FY2025 and three thereafter. The July 2025, July 2026 and November 2026 [inpatient Provider Specific Files](https://www.cms.gov/medicare/payment/prospective-payment-systems/provider-specific-data-public-use-parquet-format) have an effective October 1 entry for every cell below. All 21 applicable records in those snapshots agree to the cent. These are separate operational records of the same rates.

| Hospital | FY2025 file → modeled | FY2026 file → modeled | FY2027 file → modeled |
|---|---:|---:|---:|
| Scripps | $171.22 → $180.62 | $238.63 → $250.72 | $203.63 → $214.96 |
| Temecula | $313.76 → $321.06 | $399.39 → $409.36 | $394.74 → $405.31 |
| Mills | $343.08 → $368.05 | Outside test | Outside test |

Medicare pays interim amounts with claims and reconciles at cost-report settlement. Actual eligibility, mergers and special determinations can matter. Multiplying the estimated change per discharge by observed discharges would not establish a final payment. The [FY2027 rule](https://www.govinfo.gov/content/pkg/FR-2026-08-04/html/2026-15833.htm) discusses the cutoff for amended reports on p. 49828. A later amendment does not automatically reprice earlier years.

I matched Worksheet E part A lines 35.02, 35.03 and 36 to the FY2025 portion of five reports. [Instructions pp. 260–262](https://www.cms.gov/files/document/r18p240ipdf.pdf#page=260) describe proration. Each hospital contributes exactly 365 days, October 1, 2024 through September 30, 2025.

| Hospital | FY2025 IFC | File IDs and portions | FY2025 reported share |
|---|---:|---|---:|
| Scripps | $1,080,232.41 | 830085 full year | $1,080,234 |
| Temecula | $705,952.63 | 841238 $177,939 + 836643 $528,014 | $705,953 |
| Mills | $1,205,600.42 | 812212 $303,878 + 839049 $901,722 | $1,205,600 |

Scripps reports a share of 0.000189324. Multiplication by the pool explains the $1.59 difference. For each calendar-year hospital I used the last 92 days of 2024 and first 273 days of 2025. Rounding day fractions to six decimals reproduces both splits. Exact day fractions shift $1 between Mills periods and leave the sum unchanged. The reports show the claimed adjustment. No determination notices or individual remittances were available.

## How can a bad input survive review?

The [FY2025 rule, pp. 852–865](https://public-inspection.federalregister.gov/2024-17021.pdf#page=852) describes selected audits and multiple screens. One replaces missing ratios or ratios more than three standard deviations above the national geometric mean with state averages. Inflated charges depress a positive ratio. The upper threshold cannot detect this direction of error. Audit details for these hospitals are unknown.

For diagnosis-based weights the [FY2024 rule, 88 FR 58792](https://www.govinfo.gov/content/pkg/FR-2023-08-28/html/2023-16252.htm) screens both tails. I tested the log of each grouped department ratio divided by the hospital ratio. I varied service type and whether positive Medicare charges were required before trimming. Scripps falls outside three standard deviations in four of four runs. Temecula does in one of four. The available extract gave 4,080 base reports and 3,084 general short-term reports. CMS’s internal inclusion decisions are unknown. I assigned no dollars to this pathway. The SAS reader reported a column-count mismatch. I retained the diagnostic and checked 6,002 distinct reports, 5,527 unique columns and the individual values used for S-10 against the later raw reports.

A different program can use the same filing for a different purpose. For the [340B DSH category](https://www.hrsa.gov/opa/registration/hospital-registration-instructions) the relevant adjustment on E part A line 33 must exceed 11.75%. Other conditions apply. [HRSA guidance](https://www.hrsa.gov/about/faqs/does-hrsa-accept-amended-medicare-cost-reports-can-they-be-applied-retroactively) explains loss of eligibility and nonretroactivity. The S-10 changes in this analysis leave that percentage alone.

**Historical controls.** The [Roger Williams audit, PDF pp. 9–10](https://oig.hhs.gov/documents/audit/3349/A-01-01-00517-Complete%20Report.pdf#page=9) held costs at $22,088,961 and ancillary charges at $22,102,908. Replacing $151,957 in routine charges with $15,452,275 reduced the operating ratio from 0.993 to 0.588. One $7,765 outlier supplement no longer qualified. Another fell from $39,021 to $14,261. The $3.1 million estimate for 260 FY1999 claims preceded final reprocessing. The separate [Nantucket audit](https://oig.hhs.gov/reports/all/2017/nantucket-cottage-hospital-did-not-accurately-report-certain-wage-data-resulting-in-overpayments-to-massachusetts-hospitals/) traced inaccurate wages and hours to a statewide floor. OIG estimated $156,000 in excess payments to Nantucket and $133.6 million to 55 other hospitals in 2015.

## Did the Aspirus loss flip?

The same 17 Medicare reports still sum to a $1,748,028,948 loss. The [October 6, 2026 release](https://www.cms.gov/data-research/statistics-trends-and-reports/cost-reports) carries both June 2025 Minnesota reports as submitted. I checked the adjacent file year too. I found no amendment for either or public audited schedules covering that precise roster. Consolidated operating income and the 17-hospital net income sum have different scopes.

[CMS §4040.2](https://www.cms.gov/files/document/r24p240i.pdf#page=357) requires G-1 line 19 column 2 to agree with G line 52 column 1. Both Minnesota reports carry the income from G-3 to G-1 correctly. Both balance sheets balance. The closing amounts disagree.

| General fund | Duluth 837284 | Lake View 825577 |
|---|---:|---:|
| Prior closing G-1 | $202,234,327 | $40,144,099 |
| Current opening G-1 | $202,234,327 | Missing |
| Closing G-1 | −$1,571,375,438 | −$46,045,275 |
| Closing G | $179,558,182 | $39,722,272 |
| Difference | $1,750,933,620 | $85,767,547 |

If Duluth has no omitted transfers, its fund change implies a $22,676,145 loss. Changing only Duluth leaves $2,904,672 of positive income across the 17. This is a diagnostic. Applying the same shortcut everywhere would treat missing opening balances as zero.

The [Duluth](https://www.causeiq.com/organizations/st-lukes-hospital-of-duluth,410714079/) and [Lake View](https://www.causeiq.com/organizations/lake-view-memorial-hospital,410786046/) Form 990 summaries show revenue less expenses of −$25,274,892 and +$3,455,190. Adding the unchanged $71,626,092 for the other 15 gives **+$49,806,390**. Both tax summaries report positive rental income matching the magnitudes of negative Medicare entries. Duluth’s assets agree within $2. Lake View’s tax assets exceed its Medicare assets by $12.48 million. Tax entities and state institutions can include different operations. The [state substitution](ancillary.md) gives **+$59,312,578**. Replacing only patient revenue leaves **−$19,874,265**.

**Why the sign stays open.** Thirteen of 17 closing balances disagree by at least $1 million and five opening balances are absent. In the 2024 file year, 314 of 6,113 reports lacked a closing amount on one or both forms. Among 5,799 comparable reports, 5,004 agree exactly, 5,158 within $1 and 334 differ by $1 million or more. Of the 334, 222 are as submitted, 62 settled without audit, one settled with audit, one reopened and 48 amended. Iroquois Memorial 842397 has status 3, with $4,572,629 on G and $8,060,598 on G-1. Status does not identify the lines audited. This screen counts inconsistencies. Identifying an income or payment error requires additional evidence.

## Reproduce and check

Follow the [offline runbook](runbook.md#patient-origins-and-downstream-use). The [payment lock](../config/payments.lock.json), [annual tables](../config/dsh-years.lock.json), [rate-setting extracts](../config/rates.lock.json) and [Aspirus checks](../config/aspirus-proof.lock.json) add 22 records to the previous edition. The [results](../site/payments-data.js) include cell locations, provider identifiers, competing estimates, dates, source hashes and rejected matches. Check the balance discrepancies against audited fund changes by hospital. For Medicare, the decisive records would be the original departmental ledgers, contractor adjustments and final notices for these hospitals. No outreach, deployment or monitoring change.
