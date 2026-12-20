# The $5.33 billion line

[Open the investigation](../site/signals.html) · [Leadership dates](leadership-events.md) · [County data](community.md) · [Source ledger](../site/tracker.html#watch)

## What changed in 2014?

The [original reporting study](transitions.md) follows 20 hospitals with complete margin comparisons. For Loma Linda University Medical Center, CCN 050327, the first shared CEO compensation signal occurs in tax year 2013. Patient-service margin went from −6.13% in 2012 to +80.77% in 2014, a difference of +86.90 percentage points. Equal weighting gives a mean change of +2.48 points and a median of −0.12. Ten hospitals improved and ten declined. The mean of the other 19 is −1.96 points. This is a sensitivity analysis of the raw mean, separate from the peer comparison.

The [January 17 university newsletter, page 2](https://ihpl.llu.edu/sites/ihpl.llu.edu/files/docs/today-2014-01-17-vol1.pdf#page=2) announced that CEO Ruthita Fike would take interim responsibility for the children's hospital. The [August announcement](https://www.prweb.com/releases/kerry_heinrich_appointed_ceo_of_loma_linda_university_medical_center/prweb12131185.htm) dates Kerry Heinrich's interim handoff to July 1 and board approval to August 25. The [HHS decision](https://www.hhs.gov/about/agencies/dab/decisions/alj-decisions/2020/alj-cr5713/index.html) dates separate licensing to November 16. Its discussion of later billing overlap concerns dialysis services. CCN 050778 has a separate 41-day report beginning November 21. These facts change how the comparison should be read. They cannot identify when shared oversight first began or explain the repeated dollars.

## Reconstructing the amount

The [worksheet trace](hcris_trace.md) locates the original cells and compares two editions. G-2 line 27, labeled OBSERVATION, contains $3,678,276,556 inpatient and $1,652,220,338 outpatient. The inpatient amount matches the sum of lines 17–26. The outpatient amount is $50,000,000 less than its preceding subtotal. The same difference separates home health on G-2 line 22 and C line 101. The archived amended report and later settlement agree on all 27 selected G-2 and G-3 cells. The settlement status does not validate the meaning of every entry.

For each illustration subtract fixed allowances of $4,296,715,535 from gross patient revenue, then divide the difference between net patient revenue and $1,233,753,680 operating expense by net patient revenue. All original numbers remain in the released study.

| Treatment | 2014 gross revenue | Loma Linda margin | Change from 2012 | Mean change |
| --- | ---: | ---: | ---: | ---: |
| Reported | $10,710,993,788 | 80.77% | +86.90 pp | +2.48 pp |
| Leave out Loma Linda | — | — | — | −1.96 pp |
| Illustration removing line 27 | $5,380,496,894 | −13.84% | −7.71 pp | −2.25 pp |
| Illustration using C lines 92 and 101 | $5,363,552,469 | −15.65% | −9.51 pp | −2.34 pp |

The last illustration substitutes $33,055,575 in observation charges and $5,489,149 in home health charges. It lands $6,891 below total C charges. Revenue, charges and contractual allowances may follow different accounting rules. Both scenarios are diagnostic only. Only additional evidence from the reporting organization or a revision can establish an intended amount.

The [California annual selected files](https://data.chhs.ca.gov/dataset/hospital-annual-financial-data-selected-data-pivot-tables) show $963,790,819 in 2014 net patient revenue at facility 106361246 and $290,123,457 at 106364502. Both rows cover the calendar year and the selected file excludes independent audit adjustments. [Form 990 for EIN 95-3522679](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/201523179349308207_public.xml) reports $1,249,192,094 of program service revenue and a $70,862,560 surplus. The analysis preserves facility, Medicare provider and tax filer separately. The [lock](../config/loma.lock.json) identifies the four complete California API responses and four XMLs for 2012–2015. The code checks response counts, facility IDs, names, dates and EIN.

## National comparisons

These are exploratory screens chosen after seeing the index case. Thresholds are review criteria. No significance test, diagnosis of wrongdoing or correction follows from a flag.

1. [Extract](../pipeline/worksheet.py) the literal 02700 line in G200000, separately for inpatient, outpatient and total. Keep additional 027xx entries separate. Sum lines 17–26 by side using reported amounts. Line 17 already incorporates earlier lines. Missing cells contribute nothing to a sum and remain absent in the individual line fields. A zero subtotal cannot prove a service was absent.
2. Test an exact match on either side where the entry is at least $1 million and its subtotal positive. Among 86,216 reports in 14 annual [CMS archives](../config/worksheet.lock.json), 23,400 qualify. Only 742827 matches. The screen does not test every possible worksheet or subline.
3. For cross-source comparisons use the identical file year, report number, CCN and both dates. Of 86,212 summary reports, 82,027 match a raw report. The annual editions differ. Retain 4,189 raw reports and 4,185 summaries outside that intersection without filling in revised amounts. The analysis also checks equality to operating or other expense. Four line 27 totals of at least $1 million equal other expenses. One equals operating expenses.
4. For the peak test require line 27 of at least $1 million and at least 40% of positive gross revenue. Of 384 reports, 85 match eligible summaries. Of these, 72 have eligible contiguous full periods on both sides under the same CCN and type. Four exceed both neighbors by at least 15 margin points and all four pass the historical continuity check. See [screen SQL](../pipeline/screen.sql).

| CMS report | Entry | Why review it |
| --- | ---: | --- |
| 742827 · Loma Linda, CA | $5,330,496,894 | Inpatient subtotal repeats. |
| 820416 · AD Hospital East, TX | $691,636,153 | The reconciling item equals other expenses. A 91.52% patient-service margin coexists with a $39,183,363 overall loss. |
| 627251 · Kauai Veterans Memorial, HI | $43,825,279 | Other patient revenue equals all operating expenses. |
| 664093 · Muscogee Creek Nation, OK | $33,180,850 | The provider entered IHS TRANSFER. The label alone cannot establish the accounting treatment. |

A separate screen uses only summary reports with consecutive file years, contiguous dates, same provider and type, eligible financials and a verified adjacent historical link. Of 50,741 pairs, 1,619 moved at least 30 points. In 186 pairs net patient revenue at least doubled or fell by half while operating expenses changed by at most 25% from a positive base. All 186 are in the first group. The lists count pairs, so one temporary spike can appear twice.

## County analysis

[County context](community.md) covers 43,999 county-years. The hospital comparison uses calendar 2024 rates for the reporting location for the 2024 file year. Fiscal dates can extend into 2025. Among 478 eligible one-to-one hospital pairs, 451 hospitals in 374 counties were matched. The response is the return's reported net community benefit as a percentage of expenses. Each hospital enters once. The model does not distribute group benefits to facilities.

Three separate exploratory regressions adjust for log base two beds, rural location, critical access status and Census region. Hospitals connected by a county, historical system or existing study cluster share one uncertainty group, including indirect connections. There are 193 groups. CR1 standard errors use Student t with 192 degrees of freedom. The intervals below are nominal 95% intervals. Holm adjusts the family of three p-values.

| Higher local rate | Change in benefit share, points | 95% interval | Raw p | Holm p |
| --- | ---: | ---: | ---: | ---: |
| Poverty +5 points | +0.08 | −0.73 to +0.89 | .845 | 1.000 |
| Uninsured under 65 +5 points | −0.37 | −1.88 to +1.14 | .629 | 1.000 |
| Unemployment +1 point | −0.01 | −0.45 to +0.44 | .979 | 1.000 |

The intervals include zero and allow changes in both directions. Coverage is selective. The location county may differ substantially from the population served, and these models do not propagate error in county estimates. There is no causal interpretation. Broader systems and other tax years require separate analyses.
