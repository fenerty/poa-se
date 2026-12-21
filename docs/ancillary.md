# How often did the Hendrick discrepancy recur?

Austin P. Fenerty · Present on Admission: Standard Error · December 20, 2026 · Local edition `7cd01484055bd1d0`

[Interactive audit](../site/ancillary.html) · [Input receipts](../site/tracker.html#ancillary) · [Test results](../site/ancillary-data.js) · [Replay](../pipeline/ancillary.py)

Only Hendrick’s year ended August 2018 passed the exact three-department test among **20,300 reports** with positive operating room, recovery room and delivery charges totaling at least $1 million. The largest comparable discrepancies point the other way. In California the state accounts support Medicare’s revenue figures. Treating a charge discrepancy as missing income would compound the error.

A separate review of extreme revenues found two Minnesota records behind a published $1.75 billion loss. The California cases also connect directly to inputs in a federal payment calculation. I found no academic study or signed news analysis whose central conclusion demonstrably changes.

[Follow-up](payments.md) checks the two closing balances and tax summaries, the later FY2025 interim rule, two more payment years and the contractor files. The calculations below retain the earlier correction notice for comparison.

## National search

I kept one row per report ID, including short periods and multiple reports for a provider. A Medicare provider number may cover multiple locations. File years 2011–24 are the CMS archive labels. A report in the last archive can end in 2025.

| Check | Reports | Provider numbers |
|---|---:|---:|
| Original [CMS archives](../config/worksheet.lock.json) | 86,216 | 7,131 |
| Comparable inpatient and outpatient splits, positive totals and ancillary activity | 72,558 | 6,213 |
| Worksheet C ancillary charges exceed G-2 ancillary revenue by at least $1 million | 14,274 | 3,192 |
| Of those, hospital-wide totals agree within $1 | 1,942 | 810 |
| Of the 14,274, hospital-wide and ancillary gaps agree within $1 | 180 | 97 |
| One to three consecutive departments explain the combined ancillary gap within $1 | 291 | 144 |
| First two or three Hendrick lines pass that combined test | 7 | 3 |
| Any one to three departments pass both ancillary sides and the whole hospital total within $1 | 2 | 2 |
| Exact match on those checks at $1 million or more | 1 | 1 |

The tests overlap. The $1 million floor is a screening choice for consequential discrepancies. It applies to the ancillary gap in the table. For the preselected denominator I required positive charges in each department and at least $1 million in their sum, regardless of the discrepancy. There were 27,862 eligible for the first two lines and 27,872 for either group. A match is a reason to investigate. The counts cannot estimate the prevalence of accounting errors.

**Coverage.** The [extractor](../pipeline/ancillary_extract.py) checks archive SHA-256 values, reads 5,262,829 unique worksheet C cells with their physical NMRC CSV row numbers and preserves the three charge columns separately. The [SQL](../warehouse/ancillary.sql) and [screen](../pipeline/ancillary_screen.py) retain the original number of reports and sums of charges, gross revenue, net patient revenue and income. All charge totals reconcile to the parent projection. The mutually exclusive exclusions are 3,494 missing totals, 10 nonpositive totals, 2,595 lacking positive ancillary charges, 15 charge rollup failures, 6,510 missing or nonpositive hospital splits and 1,034 lacking positive ancillary revenue. Annual results and reasons appear in the local edition.

**Definition.** I compared worksheet C part I columns 6, 7 and 8, lines 50 through 87 including sublines, with G-2 line 18 columns 1, 2 and 3. Lines 88 and 89 are outpatient centers in the [CMS form](https://www.cms.gov/files/document/r22p240f.pdf#page=40). The previous Hendrick helper included those lines. Neither Hendrick period has an amount there. The [reporting instructions](https://www.cms.gov/files/document/r17p240i.pdf#page=318) describe accounting revenue. The two worksheets may classify services differently.

I first required all reported detail to add to C line 200 and G-2 line 28 in each column. G-2 gross must match G-3 line 1. Unreported single sides of a detail row contribute no dollars only when the other cells reconcile. I then tested all contiguous blocks of one to three positive base lines, grouping sublines with their parent and skipping no departments. For an exact match each block must account separately for both ancillary splits and the combined gap between hospital totals. I also saved hospital-wide split residuals. These tests distinguish the question of missing services from the allocation of unrelated items between inpatient and outpatient care.

* [Hendrick](retained.md) 765141 explains $300,885,037. Its ancillary sides match exactly. At hospital level $5,485 moves between sides and cancels. The next year, 763441, fails the split test by more than $58 million despite a combined ancillary match within $1. Two Altus and three Baytown filings match the first two lines in total while the entire hospitals balance within $1. The latter five cannot support a lost-income claim.
* Mercy Medical Center Des Moines 841342, year ended June 2022, matches occupational therapy within $1. Even adding the entire $1,630,813 gap would leave a loss. Another 24 exact matches fall below the dollar floor. One filing has two distinct $480 explanations. Multiple testing and small numbers warrant caution.
* Cleveland Clinic 838419 has $9.65 billion more ancillary charges than corresponding revenue, but total gross revenue exceeds charges and G-2 lists $10.24 billion in physician revenue. Compass Senior Care 829258 has a nearly $8 billion overall gap concentrated on C line 30, outside ancillary services. Neither belongs in the Hendrick count.

## Which side is wrong?

I ranked the 180 cases by absolute dollars, then checked the four largest against other accounts. For the digit test I deleted one digit from one positive C department entry. I required a reduction of at least $1 million, with no more than $5 remaining on either side or in total for **both** the department comparison and the entire hospital. Seven reports passed. Deleting a digit from an observed value is a hypothesis, especially when several entries can explain the same difference.

| Hospital and fiscal end | C charges | Medicare gross revenue | State gross revenue | State net income |
|---|---:|---:|---:|---:|
| Scripps Memorial La Jolla 2021 | $5,465,380,040 | $4,272,448,053 | $4,265,673,789 | $119,835,280 |
| Mills-Peninsula 2019 | $2,325,126,039 | $1,867,406,041 | $1,832,435,184 | $55,986,176 |
| Temecula Valley 2021 | $1,414,560,004 | $1,314,560,004 | $1,314,560,003 | $31,394,405 |

These are the three largest digit matches. The [California hospital disclosures](https://hcai.ca.gov/data/cost-transparency/hospital-financials/) use the same Medicare numbers and exact dates. The locked state API responses include every row, 449 in the April 2022 extract for 2019 and 443 in the October 2023 extract for 2021. I checked gross less deductions plus capitation against state net patient revenue. The differences between gross and charges are far larger than the differences between state and Medicare revenue.

* **Scripps** 050324, HCAI 106370771 row ID 348, CMS 760320. Respiratory therapy inpatient charges at C 65 column 6, NMRC 3,595,642, are $1,325,479,988. Remove a repeated 8 and the result is $132,547,998. The surrounding years show $110,447,354 and $119,638,854. The inpatient gap closes exactly, and the total misses by $3.
* **Mills-Peninsula** 050007, HCAI 106410852 row ID 259, CMS 832075. Implantable devices at C 72 column 6, NMRC 16,639,848, go from $51,739,879 to $508,579,486 to $46,802,391. Removing a 7 gives $50,859,486 and leaves $2 in the combined comparison.
* **Temecula** 050775, HCAI 106334564 row ID 413, CMS 799640. Both C 73 and 74 column 6, NMRC 12,216,358 and 12,216,366, allow a $100 million reduction. Inpatient dialysis of $110,540,481 sits between $7,946,135 and $8,374,430, supporting a test of $10,540,481. The state total strongly supports the scale of the discrepancy. It cannot establish the exact cell. The three California labels are verified in ALPHA rows 777,850, 3,192,651 and 2,438,989–990 of the corresponding source years.
* **Hendrick** ranked third on the overlap of hospital and ancillary gaps. [Texas and the tax returns](retained.md) support a missing-revenue explanation. **Carondelet St. Mary’s**, fourth at $232,891,747, stays open. The [Arizona portal](https://apps.azdhs.gov/HFCR/) has the same conflict in the November 2023 filing, provider 030010, PDF pages 66, 152 and 153. Its uniform report for MED-0254 covers calendar 2023, whereas Medicare report 838794 covers October 2022 through June 2023. Repetition across editions establishes persistence only.

### Extra zeroes in the opposite direction

When revenue exceeded charges I separately tested deleting one zero from one G-2 component. The [code](../pipeline/digit_audit.py) requires nonduplicated components, positive totals, side reconciliation and complete income arithmetic. Three of 52,681 eligible filings matched the total exactly. Only Cleveland Emergency Hospital 694546 matched both sides. Its 2017 G-2 routine charge of $10,402,734 becomes $1,042,734, equal to C line 30. Its income remains positive under that $9.36 million reduction. No independent amount was found.

Hardeman’s $251,820 difference equals a separately identified professional-fee line. Brandon’s $9 difference is associated with a rounding entry. Among 38,712 eligible gaps of $1 million or more, 487 can be reduced by at least 99% to within 0.25% of charges. Requiring the original entry alone to exceed all charges leaves just Holy Family and Froedtert Neighborhood. Both have [outside support](retained.md). The broad 487 are arithmetic coincidences or leads, never an error count.

## What reached a publication?

### Two Minnesota hospitals and a published loss

[DataPorium](https://dataporium.tech/healthcare/health-systems/aspirus) describes a $1.7 billion loss across 17 hospitals. [Hospital Statistics](https://hospitalstatistics.com/system/aspirus/) gives the exact total. Both use Medicare records. The [roster replay](../pipeline/aspirus.py) matches the same 17 identifiers and July 1, 2024 through June 30, 2025 periods. Net patient revenue is $679,657,674 and operating expenses are $2,596,196,776. One individual margin for 231319 displays −59.8% versus −59.7% calculated. Separate bed definitions are irrelevant to the income sum. Six prior-year records lack net revenue and the two Minnesota reports cover only six months. I did not infer a year-over-year trend.

| Same 17 providers unless indicated | Net income | Patient-care margin |
|---|---:|---:|
| Medicare as filed | −$1,748,028,948 | −282.0% |
| Use Minnesota net patient revenue only | −$19,874,265 | −7.8% |
| Also reverse both negative other-income entries | +$59,489,523 | −7.8% |
| Substitute both complete state institution results | +$59,312,578 | −7.8% |

The [Minnesota institution accounts](https://www.health.state.mn.us/data/economics/hccis/docs/hccis2025.xlsx) and [margin tables](https://www.health.state.mn.us/data/economics/hccis/docs/margins.xlsx) identify St. Luke’s Duluth 143, provider 240047, and Lake View 72, provider 241308. They match both year ends. The state extract does not specify the start dates. Exact deduction matches and near-identical expenses strengthen the comparison. State institution and Medicare hospital scope can still differ.

* At Duluth, report 837284 starts with $3,775,158 and deducts $1,137,646,121. Minnesota starts at $1,684,999,711 with identical deductions. Other income is −$38,031,028 versus positive other operating revenue of $38,030,648. The [published 153.8% margin](https://hospitalstatistics.com/hospital/mn/duluth/aspirus-st-luke-s-hospital-240047/) divides a loss by negative revenue. The same formula yields −11.5% on state amounts. Minnesota’s official institution operating margin of −4.25% includes additional operating revenue. The [tax filing](https://projects.propublica.org/nonprofits/organizations/410714079) also shows a deficit, about $25 million.
* At Lake View, report 825577 has no G-3 gross amount. Its patient revenue equals the negative of the $22,004,526 deduction. Minnesota starts at $46,930,130, uses the same deduction and reports a $4,181,325 surplus. Medicare’s −$1,650,866 other income is within $127 in magnitude of state other operating plus nonoperating income.
* These are different line combinations. The sign test measures how much the result depends on those entries. It cannot establish what caused them. The state comparison and sign test both use Minnesota inputs. Excluding Duluth alone leaves +$25,580,817 for the other 16. Excluding both leaves +$71,626,092 for 15. The size of the overstatement is much better established than the sign of a corrected total. A [consolidated financial result](https://www.beckershospitalreview.com/finance/aspirus-health-margin-improves-to-5-4-in-fy-2026/) has a broader scope.

### The federal calculation in the correction notice

The [FY2025 CMS correction notice](https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/acute-inpatient-files-download/files-fy-2025-final-rule-correction-notice) links the [Medicare DSH supplemental file](https://www.cms.gov/files/zip/fy-2025-ipps-final-medicare-dsh-supplemental-data-file.zip). Its data rows 342 and 477 carry the two 2021 uncompensated care amounts below. Both appear in the original and corrected tables. CMS used an April 2024 snapshot. The local Scripps record was processed December 2023 and Temecula March 2025. Matching the dollars does not prove the later report was the file CMS used.

| Hospital | 2021 cost as filed | 2021 cost under test | FY2025 projection | Joint replay |
|---|---:|---:|---:|---:|
| Scripps | $4,996,579 | $6,047,517 | $1,080,093.17 | $1,139,414.73 |
| Temecula | $4,041,087 | $4,332,612 | $705,873.53 | $722,323.07 |

Following [CMS instructions pp. 128, 132, 134](https://www.cms.gov/files/document/r18p240ipdf.pdf#page=128), divide C line 202 cost by charges and round to six decimals. Apply the ratio to eligible charity care and bad debt, preserve the other components and cross-check S-10 line 30. The ratios move from 0.120732 to 0.154442 and 0.120290 to 0.129440. Both gross-revenue substitution and digit removal give identical rounded allocations.

The [payment code](../pipeline/dsh_charge.py) verifies 3,155 unique providers, all 2,400 projected recipients, published annual denominators, all Factor 3 shares and every projected allocation to the cent. It averages positive annual shares across 2019–21, rescales to one, and holds the [federal pool](https://public-inspection.federalregister.gov/2024-17021.pdf#page=845) fixed at $5,705,743,275. The joint test adds $59,321.56 and $16,449.54 to these projections. Other shares fall by $75,770.98. The difference is the change in rounding residual from −13 cents to −1 cent. The separate supplemental payment column is outside this test. Nothing here establishes actual disbursements, settlements or a debt.

### Limits on the article search

The [NASHP download](https://tool.nashp.org/downloads/NASHP%202011-2024%20HCT%20Data%202025%20Dec.xlsx) repeats the California charges at X5672, X3695 and X7692. [Becker’s Hospital Review](https://www.beckershospitalreview.com/finance/how-profitable-are-californias-5-star-hospitals/) names Mills-Peninsula and compares a 263% price measure with a 170% Medicare-relative breakeven. The article combines 2018–20 claims with an earlier NASHP estimate. A matching hospital and year do not show how the suspect charge entered that estimate. No reversal established.

Searches through December 20, 2026 covered exact dollars, rounded margins, hospital aliases, charge markups, Medicare payment tables and hospital comparisons. The matched profiles are public data products. The payment schedule is an official projection. I found no signed reporting or peer-reviewed finding demonstrably overturned. Private, earlier and unindexed analyses remain unknown. No outreach or deployment was performed.

## Reproduce

Follow the [runbook](runbook.md#patient-origins-and-downstream-use). The [lock](../config/ancillary.lock.json) records 15 new captures and 14 derived extracts. The full checkout retains every screening decision in `data/ancillary/7cd01484055bd1d0/ancillary.parquet`. The browser carries selected evidence and counts. The Arizona PDF reader repairs an invalid cross-reference pointer in memory. The checks require the exact identifiers, dates, pages and amounts after parsing. All reported figures are preserved.
