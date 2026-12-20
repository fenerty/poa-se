# Kauai Veterans Memorial Hospital and the $43,825,279 pair

**The operator’s statement shows an operating loss for the same hospital and year.** It supports questioning the Medicare revenue spike. It leaves the cause of the repeated number unresolved.

[CMS report 627251](../site/index.html?year=2015&state=HI&type=CAH&q=121300#hospitals) covers July 1, 2015 through June 30, 2016. The CMS file uses 2015. Hawaii Health Systems Corporation (HHSC) calls the same period FY2016. CCN 121300 is Kauai Veterans Memorial Hospital, a critical access hospital. HHSC’s Kauai Region also includes Samuel Mahelona Memorial Hospital. Only the Kauai Veterans Memorial column belongs in this comparison.

## Trace the spike

The report’s inpatient and outpatient amounts before G-2 line 27 add to $47,627,946. The outpatient entry on that line, labeled “Other patient revenues,” adds $43,825,279. The identical amount appears as total operating expense. Gross patient revenue reaches $91,453,225. Subtracting $16,259,056 of reported deductions leaves $75,194,169. The [CMS worksheet trace](../data/raw/cases/trace.json) records report 627251 as settled without audit. That status concerns the Medicare report, a separate process from the HHSC audit.

To measure the importance of that entry, remove it once from revenue and leave deductions, expenses and every other entry unchanged.

| Measure | CMS as filed | Without the line 27 revenue |
| --- | ---: | ---: |
| Net patient revenue | $75,194,169 | $31,368,890 |
| Expense | $43,825,279 | $43,825,279 |
| Patient service income | $31,368,890 | −$12,456,389 |
| Patient service margin | 41.72% | −39.71% |
| Net income | $44,942,467 | $1,117,188 |

The sensitivity result for revenue must equal reported patient service income because the removed amount equals expense. This arithmetic provides no independent confirmation. Keep the original report and describe the second column of amounts as a scenario.

## Compare the hospital’s books

The [FY2016 legislative filing, PDF page 56](https://data.capitol.hawaii.gov/sessions/session2017/Bills/DC262_.PDF#page=56) contains a facility schedule. Rotate the page clockwise. The [searchable audit copy, PDF page 49](https://files.hawaii.gov/auditor/Reports/2016/HHSCFinancialAuditReport2016.pdf#page=49) reproduces that schedule on printed page 47. Both copies show the same figures.

| HHSC facility measure | Dollars |
| --- | ---: |
| Net patient service revenue after doubtful accounts | $31,805,583 |
| Other operating revenue | $271,956 |
| Total operating revenue | $32,077,539 |
| Operating expenses | $39,054,090 |
| Operating loss | −$6,976,551 |
| Net nonoperating revenue | $7,978,533 |
| Excess of revenue over expenses before capital contributions | $1,001,982 |

The $8,395,000 general state appropriation contributes to nonoperating revenue. The $7,978,533 balance already includes that support and the other nonoperating credits and charges. Adding the appropriation again would double count it.

The as-filed CMS net patient revenue exceeds the HHSC figure by $43,388,586. Removing the line puts it $436,693 below HHSC, a difference of 1.37%. The scenario’s net income is $115,206 above HHSC’s excess before capital contributions. That small gap partly reflects offsetting differences. CMS expense exceeds HHSC operating expense by $4,771,189. CMS net income includes $13,573,577 beyond patient service income, while HHSC’s other operating and net nonoperating lines add to $8,250,489.

These comparisons cannot establish an exact replacement value. HHSC’s operating result includes other operating revenue. Its patient revenue reflects doubtful accounts. The financial statements and cost report may classify revenue, expense and allocations differently. The [audit opinion, PDF pages 4–5](https://files.hawaii.gov/auditor/Reports/2016/HHSCFinancialAuditReport2016.pdf#page=4) addresses the supplemental schedule in relation to HHSC’s financial statements as a whole. It does not certify a hospital’s Medicare cost report.

## Check the years on either side

CMS shows net patient revenue of $33,663,844 just before the spike (report 598522) and $33,009,155 immediately after it (report 652505). For the year ended June 30, 2017, the [next HHSC facility schedule, PDF page 48](https://files.hawaii.gov/auditor/Reports/2017/HHSCFinancialAuditReport2017.pdf#page=48) shows $33,019,908, just $10,753 above the latter report. That close alignment provides context for the scale of revenue.

Two smaller amounts agree to the dollar. The HHSC hospital column for interest and dividend income matches CMS G-3 line 7 at $17,948 in report 627251 and $16,143 in report 652505. Those matches strengthen the identification of the facility and periods. They cannot validate a separate patient revenue entry.

Two pieces of regional context have narrower uses. The [FY2016 regional narrative, PDF page 91](https://data.capitol.hawaii.gov/sessions/session2017/Bills/DC262_.PDF#page=91) describes $4 million in operating savings and better collections across the region. Faster collection of receivables does not itself establish new revenue. [Finding 2017-04, PDF page 54](https://files.hawaii.gov/auditor/Reports/2017/HHSCFinancialAuditReport2017.pdf#page=54) identifies year-end accounting adjustments of about $1.75 million across the Kauai Region in the following fiscal year. Neither source ties the $43,825,279 entry to a specific action.

[Source records and checksums](../config/kauai.json) include the [legislative filing](https://data.capitol.hawaii.gov/sessions/session2017/Bills/DC262_.PDF#page=56). The audit is dated December 28, 2016. HHSC transmitted the filing on January 19, 2017. Establishing the origin of the entry would require a reconciliation from the hospital’s ledger to the worksheet or a documented revision.
