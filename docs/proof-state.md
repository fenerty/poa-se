# Four hospital reports checked against public records

[Source records and exact file hashes](../config/proof-state.json) · [National financial review](../site/national.html)

These four comparisons corroborate specific figures or classifications. In each case at least one question about the repeated amount remains open. All Medicare amounts remain as filed.

| Report | Strongest evidence | Remaining question |
| --- | --- | --- |
| [Medical Center of the Rockies](#colorado) | A patient revenue comparison leaves a $1 difference. Two other entries match exactly. | How did the hospital account for retail pharmacy revenue? |
| [UF Health Shands](#florida) | The audit’s broader group reports operating revenue within 0.03% of the comparison total. | Which services and eliminations belong to this provider number? |
| [Northside Hospital Cherokee](#georgia) | A state survey classifies the full flagged amount as non-hospital charges. | What accounts for the equal miscellaneous expense? |
| [St. Joseph’s Medical Center](#minnesota) | The state’s institution-level gross charges match exactly. Net revenue is within $33. | Where does population care management appear in the underlying accounts? |

## Colorado

[CCN 060119 · Report 745084](../site/profile.html?ccn=060119&report=745084) covers July 1, 2019 through June 30, 2020. Both G-2 line 27, outpatient column 2, and G-3 line 24.01 carry $4,709,533 for retail pharmacy.

The [Medical Center of the Rockies Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202111349349306776_public.xml) covers the same period. Schedule H lists one hospital in Loveland. In Part VIII line 2, the filer reports $500,584,661 of net patient service revenue. Part IX lists $21,986,926 of bad debt expense. The Schedule D explanations for Parts XI and XII, line 4b, identify that same provision in both revenue and expense adjustments between the financial statements and the tax return.

| Calculation | Dollars |
| --- | ---: |
| Form 990 patient service revenue less the uncollectible provision | $478,597,735 |
| CMS net patient revenue | $473,888,203 |
| CMS net patient revenue plus one pharmacy amount | $478,597,736 |
| Remaining difference, CMS comparison less tax comparison | $1 |

Two other dollar matches support the choice of filing. The $20,495,357 provider fee in Part VIII matches G-3 line 23. A $59,847,192 cash grant to UC Health Medical Group in Schedule I, Part II matches G-3 line 27.01, labeled as a physician allocation.

This arithmetic tests whether the change in revenue classification could explain the difference. The return does not separately identify the $4,709,533. Schedule D also mentions a $4,369 pharmacy adjustment for unrelated business income, a different figure. Establishing the treatment of the larger amount would require the pharmacy ledger and the reconciliation used to prepare G-2 and G-3.

## Florida

[CCN 100113 · Report 807878](../site/profile.html?ccn=100113&report=807878) covers July 1, 2018 through June 30, 2019. G-2 line 27, inpatient column 1, and G-3 line 24 both show $24,041,628 of other operating revenue.

The [UF financial report, PDF page 60](https://www.fa.ufl.edu/wp-content/uploads/2019/06/2019_Shands_Teaching_Hospital_Audited_FS.pdf#page=60) separates the hospital from the obligated group. That group combines the hospital, psychiatric, rehabilitation and home care columns after eliminations. The audit presents figures in thousands. The following comparisons convert them to dollars.

| Revenue measure | CMS calculation | UF hospital column | UF obligated group |
| --- | ---: | ---: | ---: |
| Net patient service revenue | $1,564,731,842 | $1,521,614,000 | $1,563,894,000 |
| Other operating revenue used here | $24,041,628 | $25,367,000 | $25,351,000 |
| Sum | $1,588,773,470 | $1,546,981,000 | $1,589,245,000 |

The subtotal uses only G-3 lines 3 and 24. Line 7 adds a separate $6,484,322, which is outside this comparison. The subtotal is $471,530 below the group and $41,792,470 above the hospital column. Another point of comparison is the group’s $67,469,000 in university support, $609 below CMS G-3 line 27 for affiliate contributions. Rounding and scope prevent an exact tie.

The [Shands Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202041959349300419_public.xml) identifies Gainesville in Schedule H and reports $1,571,355,353 of patient service revenue in Part VIII. The [Florida FHURS page](https://ahca.myflorida.com/health-quality-assurance/bureau-of-health-facility-regulation/financial-analysis/hospital-financial-data-florida-hospital-uniform-reporting-system-fhurs/fhurs.html) describes its filing process. We could not verify a public facility reconciliation for this period. The closest amount comes from the broader group, which limits its use as evidence for a single provider.

## Georgia

[CCN 110008 · Report 844075](../site/profile.html?ccn=110008&report=844075) covers October 1, 2023 through September 30, 2024. Physician services on G-2 line 27 combine $26,522,704 inpatient and $297,011,351 outpatient. The $323,534,055 total equals G-3 line 27 miscellaneous expense.

The [Northside Cherokee DSH survey, PDF page 2](https://compliance.northside.com/docs/librariesprovider128/2026/nh-cherokee/disproportionate-share-hospital-survey.pdf#page=2) places the entire $323,534,055 under non-hospital charges in section F-3, line 26. The survey also assigns $238,350,808 of contractual adjustments to that category.

| Section F-3 | Hospital | Non-hospital | Total |
| --- | ---: | ---: | ---: |
| Charges | $3,754,920,296 | $323,534,055 | $4,078,454,351 |
| Adjustments | $2,766,287,729 | $238,350,808 | $3,004,638,537 |
| Net revenue | $988,632,567 | $85,183,247 | $1,073,815,814 |

The $85,183,247 net component explains why excluding the full gross charge alone would give a different result from the state survey. The gross, adjustment and net totals agree with CMS. The survey also reports 102,446 inpatient days. Page 1 identifies an earlier as-submitted cost report processed February 28, 2025. The current report was processed September 23, 2026. The form allows prefilled HCRIS values and formulas. It supports the classification but cannot independently verify the expense.

The [preceding survey, PDF page 3](https://compliance.northside.com/docs/librariesprovider128/2025/nh-cherokee/disproportionate-share-hospital-survey.pdf#page=3) reports $304,913,669 of non-hospital charges for the year ended September 30, 2023. That matches [report 828428](../site/profile.html?ccn=110008&report=828428), G-2 line 27. Its G-3 other expense is blank. The hospital’s [annual questionnaire](https://compliance.northside.com/docs/librariesprovider128/2025/nh-cherokee/annual-hospital-questionnaire.pdf#page=1) confirms CCN 110008 and the Canton address but covers calendar 2024. The [consolidated audit](https://compliance.northside.com/docs/librariesprovider128/2025/audited-financial-statement.pdf#page=6) covers Northside and subsidiaries, with $6,607,292,000 of net patient revenue. The [tax return](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202522279349302587_public.xml) lists Cherokee as facility four of five. Neither supplies a separate Cherokee expense reconciliation.

## Minnesota

[CCN 240075 · Report 825229](../site/profile.html?ccn=240075&report=825229) covers July 1, 2023 through June 30, 2024. Both G-2 line 27.05, outpatient column 2, and G-3 line 27 show $2,556,098 for population care management.

The [Minnesota directory](https://www.health.state.mn.us/data/economics/hccis/docs/hosplist.xlsx), row 103, and the [2024 reporting form](https://www.health.state.mn.us/data/economics/hccis/docs/har2024.xlsx), HCCIS_ID row 100, identify Brainerd as hospital 142. The [complete 2024 data](https://www.health.state.mn.us/data/economics/hccis/docs/hccis2024.xlsx) has a sheet labeled “Hosp 2023.” Cell A1 and the reporting year in column B identify 2024. Use hospital 142, rows 81685–81702, matching the codes in column C to values in D.

| Measure | State code | Institution | CMS |
| --- | --- | ---: | ---: |
| Gross charges | 0210 | $738,644,396 | $738,644,396 |
| Adjustments and uncollectibles, absolute value | 0220 | $432,325,372 | $432,325,405 |
| Net patient revenue | 0219 | $306,319,024 | $306,318,991 |
| Excess over expenses or net income | 0300 | $28,237,204 | $28,237,218 |

The state’s institution figures combine $670,854,628 of hospital charges with $67,789,768 of clinic charges. The reporting form distinguishes the institution section at rows 67–90 from the hospital-only statement beginning at row 95. Its instructions direct institutions lacking a hospital-specific certified audit to complete the broader section. The [hospital-only workbook](https://www.health.state.mn.us/data/economics/hccis/docs/bottomline.xlsx), 2024 tab row 23, reports $267,711,437 of net patient revenue and $33,109,914 in excess of expenses for the same year-end. Mixing these scopes would obscure the close institution-level comparison.

The [St. Joseph’s Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202541269349300824_public.xml), Schedule H Part VI, describes population care management in a discussion of community needs. That narrative confirms program activity but provides no separate accounting amount. A reconciliation by program would be needed to explain the matching expense.

## Source handling

All 13 originals were captured on December 20, 2026 UTC. Each [source entry](../config/proof-state.json) gives the URL, locator, local path, byte count, UTC capture time and SHA-256. The Form 990 files are public e-file XML from [GivingTuesday’s 990 Data Lake](https://990data.givingtuesday.org/access-via-aws-account-2/). Missing publication dates remain empty. Audit signatures, return timestamps, file modification times and CMS processing dates describe separate events.
