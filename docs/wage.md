# Can a hospital change Medicare rates across a state?

Austin P. Fenerty · Present on Admission: Standard Error · Federal payment integrity · December 20, 2026

[Track](../site/federal.html) · [Interactive wage investigation](../site/wage.html) · [Source receipts](../site/tracker.html#wage) · [Machine-readable results](../site/wage-data.js)

**Yes for published rates.** A payroll correction for one hospital changed 69 provider indexes in FY2024. A federal classification mistake had a much larger modeled effect in Ohio in FY2027. Neither case establishes another year of excess payments like the one federal auditors documented in Massachusetts.

## Set the standard of proof

A hospital reports wages and paid hours. The Centers for Medicare & Medicaid Services (CMS) adjusts the data, computes area wages relative to a national average and applies payment rules. The rural floor can raise urban hospitals to a statewide minimum. The index adjusts only the labor portion of the standardized operating amount. A hospital can help set one area's rate and receive another through reclassification.

The strongest evidence here is a federal notice identifying the error, a paired comparison of the actual input records, a published rate change and a corresponding value in the pricing files. A pricing file still leaves open service dates, actual claims, adjustment history and final settlement. Use the word *overpayment* for the estimates attributed to auditors. CMS's corrections also show that checks exist. The open question is how far an error traveled before it was caught.

| Evidence | Finding | Boundary |
| --- | --- | --- |
| [Nantucket OIG, report p. 12](https://oig.hhs.gov/documents/audit/5795/A-01-15-00502-Complete%20Report.pdf#page=19) | Errors in 2011 data raised the Massachusetts floor to 1.3336 versus 1.2363 on audit. Five areas sum to $133,557,039 for 55 other hospitals. | Auditor estimate covering FY2015 inpatient and calendar 2015 outpatient payments. Separate $156,131 estimate at Nantucket. The hospital disputed parts of the findings. |
| [Sierra Nevada OIG](https://oig.hhs.gov/documents/audit/9468/A-09-16-02044-Complete%20Report.pdf#page=12) | Estimated $216,594 extra at 173 other California hospitals, none at Sierra Nevada Memorial. | Inpatient only, October 2016 through March 2017. |
| [Baystate](https://media.cadc.uscourts.gov/opinions/docs/2020/02/18-5264-1828004.pdf) | A later Nantucket challenge alleged $115 million in FY2017 losses across 39 hospitals. | Party estimate. The deadline stood. |
| [Hendrick](https://www.ca5.uscourts.gov/opinions/pub/19/19-10334-CV0.pdf) and [Anson](https://www.ca5.uscourts.gov/opinions/unpub/19/19-10470.0.pdf) | An older wage submission lowered FY2015 Abilene reimbursement including four peers. | Hendrick sought $2 million. Separate from the project's later Texas income case. |

## Wilkes, FY2024

The [October 4 correction](https://www.govinfo.gov/content/pkg/FR-2023-10-04/html/2023-22060.htm) explicitly identifies duplicate hours for CMS Certification Number (CCN) 340064 and applies to discharges beginning October 1, 2023. The [state license list, p. 41](https://info.ncdhhs.gov/dhsr/data/Hllist.pdf?ver=3.0#page=41) identifies Wilkes Medical Center, North Wilkesboro. The impact file uses Wilkes Regional Medical Center. CMS does not assign responsibility for the duplication.

1. Align the July 1, 2020 through June 30, 2021 report across six releases. Worksheet S-3 Part II, line 1, column 5 starts at 1,056,780.55 hours in the preliminary release. January, proposal, April and original final files all show 1,027,471 hours. The [correction file](https://www.cms.gov/files/zip/fy2024-ipps-fr-wage-index-puf.zip) shows 881,261. Original and corrected files share all 3,129 payroll identifiers. Only row 1968 changes, with one date and 17 numeric fields revised. Line 14.02 remains at 146,208 hours. The two-hour gap prevents an exact reconciliation to that line.
2. Confirm every changed number in the later Medicare cost report, HCRIS record 767497, status 2, processed March 27, 2024. Use the [2020 archive](../config/worksheet.lock.json), report row 3638 and the numeric row numbers in `case.settled.cells`. This verifies the revised values within the Medicare reporting system. The hospital's underlying payroll records would be independent evidence.
3. Separate the 146,210-hour line change from the 144,077-hour change on Part III line 6 and the 137,112-hour change in the adjusted provider file. Wages divided by adjusted hours move from $43,774,895.43 / 1,126,918 to $43,786,125.47 / 989,806. The provider's average rises from $38.8448 to $44.2371. The change in dollars and hours across the 24 rural contributors reconciles exactly to Wilkes.
4. Compare [Table 2](https://www.cms.gov/files/zip/fy2024-ipps-fr-tables-2-3-4.zip) column G, including quartile and cap, in Excel and text. The same 3,343 numeric identifiers and 29 separate campus records appear in both versions. All 69 changes are increases. Thirty NC rows follow the 0.8795 → 0.8803 floor. Wilkes uses the Charlotte reclassified rate, 0.9131 → 0.9140. See Table 2 row 2101 and Table 3 rows 58 and 171. CMS also recalculated imputed floors and an out-migration adjustment. The 28 records outside North Carolina are schedule differences, not a separate estimate of dollars attributable to Wilkes.

| NC | RI | DC | DE | SC | TN | Changed campus rows |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 41 of 85 | 10 | 7 | 6 | 4 | 1 | 0 of 29 |

### The same input in other programs

The [skilled nursing correction](https://www.govinfo.gov/content/pkg/FR-2023-10-04/html/2023-22050.htm) names 340064. Compare the [original](https://www.cms.gov/files/zip/cms-1779-f-wage-index-tables-fy-2024-final-revised-3/25/24.zip) and [corrected](https://www.cms.gov/files/zip/cms-1779-cn-wage-index-tables-fy-2024-revised-3/25/24.zip) nursing files with the same March 2024 revision. Rural NC alone changes in Table B, cell C34, from 0.7962 to 0.7992. Urban Table A is unchanged. The index-only effect per $1,000 is $1,000 × 0.711 × 0.0030 = $2.133. Hospital wage file values of 0.7922 and 0.7954 describe a different measure.

The national budget neutrality factor fell from 0.9997 to 0.9996. Comparing the [original rule](https://www.govinfo.gov/content/pkg/FR-2023-08-07/html/2023-16249.htm) and correction yields eight one-cent reductions, one two-cent reduction and three unchanged daily components. Case mix, days and geography determine actual payments. [Rehabilitation](https://www.govinfo.gov/content/pkg/FR-2023-10-04/html/2023-22051.htm) and [psychiatric facilities](https://www.govinfo.gov/content/pkg/FR-2023-10-04/html/2023-22053.htm) also had index revisions. No national expenditure effect was calculated.

## Reconstruction for FY2027

Use the [provider wage files](https://www.cms.gov/files/zip/fy2027-ipps-fr-wage-index-puf.zip) and the **named Excel sheets** in [Tables 2 and 3](https://www.cms.gov/files/zip/fy2027-ipps-fr-tables-2-3-4a-4b.zip). Reconcile occupational-mix adjusted dollars and hours to the area listing, reclassification file and provider average wage before comparing rural cohorts. National coverage rises from 3,033 to 3,034 wage contributors. Table 2 grows from 3,210 to 3,211 records including 32 alphanumeric records. Preserve leading zeroes.

* Compute three overlapping groups per rural area. Begin with rural geography or section 412.103 status (L or P). Compare that group with the subset excluding outbound classifications (N or O) and with the full group plus inbound reclassifications. Take a union within each group. Never sum across groups.
* Divide group wages by hours and round to cents. Choose the highest average hourly wage. Divide by the national wage and round to four places. Multiply by the rural floor budget neutrality factor and round again to four places. Original inputs are $58.83 and 0.973492 ([91 FR 50374](https://www.govinfo.gov/content/pkg/FR-2026-08-04/pdf/2026-15833.pdf#page=805)). Corrected inputs are $58.82 and 0.973452 ([correction pp. 17–18](https://public-inspection.federalregister.gov/2026-19946.pdf#page=17)).
* Match all 49 benchmarks in each edition, covering 48 states plus Puerto Rico. Use pre-frontier values for ND, SD and WY, which are then raised to 1.0000. Exclude imputed DC, NJ and RI from the reconstruction. Rates matching a floor alone cannot establish how much a particular provider gained.

### The Ohio correction

The [September 29 notice](https://www.govinfo.gov/content/pkg/FR-2026-09-29/html/2026-19946.htm) documents two administrative errors. CMS retained rural status for Toledo (360068) despite timely cancellation and excluded Forrest General (250078) as though it had converted to a rural emergency hospital. The original and corrected Ohio groups that set the floor differ by Toledo alone. Their averages were $53.25 for 19 contributors and $53.70 for 18.

The corrected group has $3,660,460,945.64 and 68,159,397 hours. Reinsert $624,704,955.02 and 12,310,803 hours for Toledo. Hold the corrected national figures fixed. The calculation gives 0.8813 with Toledo and 0.8888 without it. The original published value was 0.8812. This test substitutes a floor for providers observed at both published floors. It does not recalculate every alternative rate, national adjustment or assignment.

### Dollar scenarios

Use the original [FY2024 impact file](https://www.cms.gov/files/zip/fy2024-ipps-fr-impact-file.zip) and corrected [FY2027 impact file](https://www.cms.gov/files/zip/fy2027-ipps-fr-impact-file.zip). Each join is one-to-one by numeric CCN. Multiply transfer-adjusted cases (CASETA41 or CASETA44), transfer-adjusted case mix (TACMIV41 or TACMIV44), the full-update labor amount and the change in index. Both ends are at or below 1.0000, so use the 62% labor share in Table 1B, [FY2024](https://www.cms.gov/files/zip/fy2024-ipps-fr-table-1a-1e.zip) or [FY2027](https://www.cms.gov/files/zip/fy2027-ipps-fr-table-1a-1e.zip). Sum before rounding.

| Scenario | Providers | Labor base | Standard operating difference |
| --- | ---: | ---: | ---: |
| NC original to corrected | 39 | $4,028.62 | +$506,779.44 |
| Same, excluding Wilkes | 38 | $4,028.62 | +$503,022.54 |
| NC excluding hospital-specific rate flags | 23 | $4,028.62 | +$326,460.88 |
| OH published change, 0.0076 including Toledo | 51 | $4,245.76 | +$6,629,265.34 |
| OH published change, excluding Toledo | 50 | $4,245.76 | +$6,124,337.59 |
| OH isolated change, 0.0075 excluding Toledo | 50 | $4,245.76 | +$6,043,754.21 |
| Same, also excluding hospital-specific rate flags | 37 | $4,245.76 | +$5,420,338.67 |

The largest Ohio peer is Cleveland Clinic (CCN 360180), impact row 2065. Multiply 11,159.59 × 3.4079 × $4,245.76 × 0.0075 for $1,211,021.31. The published 0.0076 difference yields $1,227,168.26. This provider is part of both subtotals. Read `isolated_cents` for the Toledo scenario and `effect` for the published change, both in cents.

NC excludes 340037 and 340186 without impact rows. Of 123 Ohio numeric providers, 59 moved between the two exact published floors. Six lack volume (360037, 360081, 360090, 360148, 360192, 360262). The provider file shows 360055 and 360080 terminated before October 1, 2026. No volumes are imputed. The 51 remaining include Toledo. In the data, `oh.impact.records` uses the published change and `oh.peers` uses the isolated change. These scenarios overlap and must never be added. Hospital-specific rates can supersede the national amount. Actual utilization, alternative rates, capital, teaching, disproportionate share, quality, outliers and other payment adjustments are outside this model.

### An error in the correction download

On December 20, 2026, the F and CN text members of Tables 2, 3 and 4A were pairwise identical, including their SHA-256 digests. Excel had changed. Compare payment indexes using column G when present and otherwise F. Among 3,178 shared numeric identifiers, 2,671 differ, including 64 by at least 0.0010. Of those, 62 are in Ohio, including all 59 exact floor pairs. The other two are 510023 and 510058 in West Virginia. The threshold is descriptive. These 64 rows and their source positions are in `versions.large`. Using capped column F alone produces 2,707 differences. Forrest General is absent from the original. Among the 3,074 common impact rows, 2,589 indexes differ between releases. Every impact index agrees with the corresponding Excel version, including all 3,075 corrected rows. These differences incorporate the nationwide recalculation.

Check Toledo in original row 2090, corrected row 2091 and impact row 2016. Check Forrest General at corrected row 1568 and impact row 1523. The [IPPS Pricer archive](https://www.cms.gov/files/zip/ipps-pricer-2027-0-v2-14-1-java-source-code.zip) contains area CSVs for FY2024 and FY2027. Only data files were read. They confirm rural NC 0.8803, reclassified Charlotte 0.9140, rural OH 0.8888 and geographic Toledo 0.8690. The [provider file](../config/payments.lock.json) under `ipsf27` gives Toledo geography 45780 with no override and Forrest General wage area 25060. These are separate products of the same agency. A stale research download does not prove a claims processing error.

### Follow-up on the single-hospital floors

[The Connecticut follow-up](connecticut.md) now reconciles the Medicare change and tests published use of the stale text. The notes below describe the earlier wage edition.

Corrected numeric provider rows at the single-hospital floors are Connecticut 27/27 (070036 John Dempsey, 1.2980), Massachusetts 54/54 (220177 Nantucket Cottage, 1.3072) and New Hampshire 10/13 (300003 Mary Hitchcock, 1.1204). Including separate campus records gives 29/29, 55/55 and 10/13. No error has been verified for these hospitals in FY2027.

Dempsey's S-3 Part III line 5, July 2023 through June 2024, reads $91,915,407 in the [preliminary file](https://www.cms.gov/files/zip/fy-2027-preliminary-wage-index-puf.zip), $129,214,371 at [proposal](https://www.cms.gov/files/zip/fy2027-ipps-nprm-wage-index-puf.zip) and $129,215,573 in the correction. Only $1,202 of the $37,300,166 increase came after proposal. Its [proposed Table 2](https://www.cms.gov/files/zip/fy2027-ipps-nprm-tables-2-3-4a-4b.zip) column O showed 35980, later blank. Twenty indexes rose and seven fell. Do not attribute the statewide result to a benefits revision.

For follow-up only, outside the measured releases, [John Dempsey's audited statements, Note 10](https://www.uconnhealth.org/-/media/uch-consumer/consumer-files/about-us/finance/fy25/signed-jdh-final-financial-statements_remediated.pdf#page=56) describe state-funded retirement costs including other postemployment benefits and administration. The [CMS pension instructions](https://www.cms.gov/files/document/r24p240i.pdf#page=96) use a multiyear contribution calculation for qualified defined-benefit plans. The financial statement total cannot validate the Medicare adjustment. The smallest useful addition is the hospital's pension worksheet and the contractor's adjustment schedule.

## Reproduce the local release

Edition `31e0448547562ee3` follows payment edition `70afea75f13c05e9`. See the [runbook](runbook.md#patient-origins-and-downstream-use). The 33 supplemental records are listed under [rates and file versions](../config/wage.lock.json), [Wilkes](../config/wage-case.lock.json), [floor](../config/wage-floor.lock.json) and [precedents](../config/wage-precedents.lock.json). Reuse the selected worksheet, FY2027 final rule and provider file already locked in the project. The full checkout needs the pinned original files. The portable review contains results, receipts, code and tests. A later CMS replacement at the same URL will fail the original digest check.

```powershell
python -B -m pipeline.wage --verify
python -B -m unittest discover -s tests -p "test_wage*.py"
```

[Builder](../pipeline/wage.py) · [Payroll](../pipeline/wage_case.py) · [Rural groups](../pipeline/wage_floor.py) · [Audits and cases](../pipeline/wage_precedents.py) · [Scenario tests](../tests/test_wage.py)
