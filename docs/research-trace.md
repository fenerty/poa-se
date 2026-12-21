# What put Eastern Maine at the top of the list?

[Test the ranking](../site/trace.html#ranking) · [Explore eight reports](../site/trace.html#research) · [Source register and queries](../config/research-trace.json) · [Verification code](../pipeline/research_trace.py)

**The lead changes hands by nearly $1 billion.** Eastern Maine Medical Center leads by $338 million in [Definitive Healthcare’s June 2024 ranking](https://www.definitivehc.com/resources/healthcare-insights/top-hospitals-maine-net-patient-revenue). I looked up both hospitals in [Maine’s FY2022 accounts](https://mhdo.maine.gov/_pdf/Report_A_FY25_Select_Financial_Hosp_261023.pdf#page=39). Maine Medical Center leads there by $662 million.

## Which hospital led?

| Source | Eastern Maine Medical Center, Bangor | Maine Medical Center, Portland | Bangor minus Portland |
| --- | ---: | ---: | ---: |
| Definitive Healthcare, Figure 1, net patient revenue | $2,049,507,129 | $1,711,879,407 | +$337,627,722 |
| Maine Health Data Organization, FY2022 net patient service revenue | $870,166,743 | $1,532,342,309 | −$662,175,566 |
| Difference between the two sources | $1,179,340,386 | $179,537,098 | **$999,803,288** |

Both amounts differ. The difference in the lead equals $1,179,340,386 less $179,537,098. These are two observed comparisons. The result measures disagreement about relative size. It cannot measure money lost, revenue growth or a correction by either publisher.

**Read the state records in publication order.** The state’s December 19, 2023 Report B predates the ranking. Read the last fiscal column of the net patient service revenue row for [Bangor, PDF p. 87](https://mhdo.maine.gov/_pdf/Report_B_All_Financial_Hosp_v5.0.Rmd.pdf#page=87) and [Portland, PDF p. 47](https://mhdo.maine.gov/_pdf/Report_B_All_Financial_Hosp_v5.0.Rmd.pdf#page=47). The same agency retained both values in its October 19, 2026 [Report A, PDF p. 39](https://mhdo.maine.gov/_pdf/Report_A_FY25_Select_Financial_Hosp_261023.pdf#page=39). Use the second fiscal column in Peer Group A under NLH Eastern Maine Medical Center and MaineHealth Maine Medical Center. This checks continuity across two editions from one publisher.

**Check the boundaries.** The Medicare matches for both leaders cover October 1, 2021 through September 30, 2022. The ranking omits the periods. Maine’s tables give fiscal years without exact dates or Medicare report identifiers. They use unconsolidated hospital figures derived from audited statements. [Report B, PDF pp. 5–6](https://mhdo.maine.gov/_pdf/Report_B_All_Financial_Hosp_v5.0.Rmd.pdf#page=5) explains how physician practices can fall inside or outside a hospital’s accounts. Maine Medical Center was a local health system within MaineHealth by FY2022. I cannot attribute Portland’s $179,537,098 difference to any particular activity or assume that the two sources include the same operations. The repeated inpatient amount below explains the size of the Bangor difference to within $1.

## How strong is the ranking evidence?

**Published occurrence.** [Definitive Healthcare](https://www.definitivehc.com/resources/healthcare-insights/top-hospitals-maine-net-patient-revenue) published Figure 1 on June 10, 2024 using HospitalView data as of April 2024. I checked the copy captured December 20, 2026 at 14:04:35 UTC. The page omits fiscal periods and Medicare report IDs. My [CMS FY2022 summary](https://data.cms.gov/sites/default/files/2026-10/1be4ec08-6d9d-4e05-b871-c4d74fe81089/CostReport_2022_Final.csv) was modified October 5, 2026 and captured December 20, 2026 at 00:35:36 UTC. This later snapshot can establish agreement. It cannot identify the publisher’s underlying feed or any subsequent correction.

**Matching rule.** Parse the ten rows in published order. Validate the publication date, edition, field labels, publisher IDs, distinct ranks and strictly descending revenue. Search all 6,069 rows of the [locked annual summary](../config/cms.lock.json) for each exact `Net Patient Revenue` in whole dollars. Require one match nationwide **before** checking the reviewed hospital identity, city, state, discharge count or beds. Each match must agree on `Total Discharges (V + XVIII + XIX + Unknown)` and `Number of Beds`. The publisher labels the latter field staffed beds. Agreement alone cannot establish equivalent definitions.

The [reviewed mapping](../config/research-trace.json) ties each publisher ID to a Medicare provider number for this edition only. Keep both identifiers as text. CMS CSV rows below count the header as row 1. Subtract one for the data record number shown in the Atlas. The two rightmost columns link to **distinct CMS editions**. Match worksheets by six-character provider number and both fiscal dates. Require one matching period with the same net revenue and bed count. Report ID differences remain visible.

| Rank | Publisher ID | Medicare provider | CMS CSV row | Summary report | Worksheet report |
| ---: | ---: | --- | ---: | --- | --- |
| 1 | 1862 | 200033 | 2,944 | [800403](../site/index.html?year=2022&state=ME&q=200033#hospitals) | [800403](../site/profile.html?ccn=200033&report=800403#profileDetail) |
| 2 | 1848 | 200009 | 1,972 | [791705](../site/index.html?year=2022&state=ME&q=200009#hospitals) | [843226](../site/profile.html?ccn=200009&report=843226#profileDetail) |
| 3 | 1854 | 200039 | 4,903 | [826639](../site/index.html?year=2022&state=ME&q=200039#hospitals) | [826639](../site/profile.html?ccn=200039&report=826639#profileDetail) |
| 4 | 1839 | 200024 | 1,973 | [791708](../site/index.html?year=2022&state=ME&q=200024#hospitals) | [791708](../site/profile.html?ccn=200024&report=791708#profileDetail) |
| 5 | 1873 | 200019 | 5,840 | [833074](../site/index.html?year=2022&state=ME&q=200019#hospitals) | [833074](../site/profile.html?ccn=200019&report=833074#profileDetail) |
| 6 | 1849 | 200021 | 6,014 | [837000](../site/index.html?year=2022&state=ME&q=200021#hospitals) | [837000](../site/profile.html?ccn=200021&report=837000#profileDetail) |
| 7 | 1874 | 200020 | 2,841 | [799880](../site/index.html?year=2022&state=ME&q=200020#hospitals) | [799880](../site/profile.html?ccn=200020&report=799880#profileDetail) |
| 8 | 1840 | 200034 | 1,898 | [791266](../site/index.html?year=2022&state=ME&q=200034#hospitals) | [791266](../site/profile.html?ccn=200034&report=791266#profileDetail) |
| 9 | 1864 | 200001 | 1,897 | [791264](../site/index.html?year=2022&state=ME&q=200001#hospitals) | [842201](../site/profile.html?ccn=200001&report=842201#profileDetail) |
| 10 | 1856 | 200063 | 4,399 | [820107](../site/index.html?year=2022&state=ME&q=200063#hospitals) | [820107](../site/profile.html?ccn=200063&report=820107#profileDetail) |

All ten original ranks have one summary and one worksheet match. The ten net amounts sum to $6,025,809,731 before and after matching. I use this sum only to check for duplication within the selected ten. Ranks 1, 2, 5, 6 and 10 cover October 2021 through September 2022. Ranks 3 and 4 cover July 2022 through June 2023. Ranks 7–9 cover calendar 2022. Maine Medical Center and St. Joseph have different worksheet and summary report IDs. A match on selected fields does not establish that every field stayed the same.

**Independent evidence.** [Worksheet G-2](eastern-maine.md) includes $1,179,340,387 twice. Subtracting one copy matches [Maine’s gross revenue](https://mhdo.maine.gov/_pdf/Report_B_All_Financial_Hosp_v5.0.Rmd.pdf#page=87) exactly. Net patient revenue under that subtraction is $870,166,742, just $1 below the state’s hospital figure.

**Separate sensitivity.** What happens if only the Bangor entry changes? Substitute the state’s $870,166,743 for Eastern Maine and leave the other nine published figures fixed. Maine Medical Center at $1,711,879,407 moves from second to first among the ten. Eastern Maine moves from $337,627,722 ahead to $841,712,664 behind. The sum falls by $1,179,340,386. This hypothetical gap differs from Maine’s observed $662,175,566 gap because the exercise retains the published Portland amount. The original ranking and all underlying records remain intact.

**Two calendar years change in the same scenario.** Substitute the state figure in report 800403. Keep adjacent reports and day weights fixed. The difference reduces synthetic revenue by $297,258,399 in 2021 and $882,081,987 in 2022. The resulting totals are $887,717,494 and $884,146,309. Calculate before rounding. This illustrates how a single entry can influence two observations. It does not estimate a study effect.

## Which figures reappear?

The separate research inquiry starts with eight previously investigated reports, so these matches cannot estimate the frequency of a problem in the full database. The public sources may share CMS as an upstream supplier. Matching dollars show reuse of the same amounts. They cannot independently validate those amounts, identify who entered them or establish an effect on a study.

On December 20, 2026 we captured the two CSV members of [Adam Sacarny’s cost report archive](https://sacarny.com/public-files/hospital-cost-report/latest/hospital-cost-report.zip). The server reported June 27, 2025 as the last modification. The [processing notes](https://github.com/asacarny/hospital-cost-reports) describe a report file and a synthetic calendar-year file and caution users about outliers.

Match the Medicare provider number as six characters plus both fiscal dates. Require one row and exact dollar agreement between `netpatrev`, `tottotrev`, `opexp` and the corresponding CMS net patient revenue, gross patient revenue and operating expense. Compare the report ID separately to detect revisions. CSV row numbers count the header as row 1.

| Provider | CMS report | Sacarny report CSV row | Synthetic calendar rows | Liability panel row |
| --- | ---: | ---: | ---: | ---: |
| Eastern Maine 200033 | 800403 | 69,475 | 66,183–84 | 62,703 |
| Loma Linda 050327 | 742827 | 14,550 | 13,813 | 12,660 |
| Kauai 121300 | 627251 | 39,455 | 37,457–58 | 19,598 |
| Mercy Walworth 521357 | 830141 | 171,268 | 163,305–06 | 60,139 |
| Mercy Janesville 520066 | 759366 | 168,709 | 160,846–47 | 60,044 |
| Reeves 191326 | 605672 | 66,587 | 63,405 | 20,535 |
| Reeves 191326 | 639627 | 66,588 | 63,406 | 26,618 |
| Reeves 191326 | 663909 | 66,589 | 63,407 | 32,680 |

**All eight financial triples agree.** Walworth alone has an earlier report ID, 735346. Matching both Wisconsin records does not provide a campus allocation. The [shared financial statements investigation](campus.md) discusses that uncertainty. At [Reeves](proof-public.md) the repeated entries trace to transfers. Reappearance alone does not imply a filing error.

For each overlapping calendar year the pipeline sums each fiscal report’s net patient revenue times its days in that year divided by its total days. Count both endpoints. Reject gaps, overlaps or a mismatch in the number of reports. All twelve totals agree within half a cent before display rounding. The amounts are synthetic annual allocations.

* [Eastern Maine](../site/trace.html?report=800403) covers October 2021 to September 2022. Its $2,049,507,129 contributes 92/365 to 2021 and 273/365 to 2022. With adjacent reports the annual totals are $1,184,975,893 and $1,766,228,297 rounded.
* [Kauai](../site/trace.html?report=627251) spans February 29, 2016. Its 184 and 182 days use a 366-day denominator. [Loma Linda](../site/trace.html?report=742827) spans a single calendar year, preserving the full $6,414,278,253.
* Janesville’s 2022 calendar total is negative because the next report supplies negative net patient revenue. The program preserves the sign.

## Did a study use the suspect values?

**Study citation.** The [November 2026 revision of Dallas Fed Working Paper 2503](https://www.dallasfed.org/~/media/documents/research/papers/2025/wp2503r2.pdf#page=18) credits Sacarny in footnote 4. The authors use 2012–2019 hospital data and describe net service revenue growth and total profit margins on PDF pages 31–32. The 2014–2017 targets overlap that window. The paper also cites a 2021 NBER access date. We did not identify a versioned input or final sample tying the exact reports to the regressions. Its profit measure differs from this project’s patient-service margin.

**Who might be eligible?** The paper describes nonprofit investment tests on PDF page 30. Its discussion of the bond sample on PDF page 16 notes that smoke data are unavailable outside the contiguous US. Kauai and Reeves are government hospitals in the liability panel, and Kauai also falls outside that geography. Loma Linda is the only target that plausibly fits the dates, geography and nonprofit description together. Its [February 2023 NBER record 621835](../site/profile.html?ccn=050327&report=742827) already contains the same three values, although its bed count differs. That mirror postdates August 2021. We did not infer membership from these screens, apply the bond restrictions as hospital exclusions or reproduce a published model.

**Replication panel.** The [medical liability dataset](https://zenodo.org/records/22718024), version 1, includes all eight provider-period pairs. Its `hospital_year_panel.csv` has 78,240 data rows. It contains no patient revenue field. That is evidence of coverage only. It does not show an author discarded any particular revenue value.

**Method reference.** [KFF’s analysis](https://www.kff.org/health-costs/hospital-margins-rebounded-in-2023-but-rural-hospitals-and-those-with-high-medicaid-shares-were-struggling-more-than-others/) assigns RAND reports by midpoint and screens unusual values. Its methods alone cannot identify which Maine or Wisconsin records remained.

Six weaker directory matches use provider, displayed year and amount. One list labels the column simply “Revenue”. Walworth uses the year ending June 2022. Loma Linda has a 2014 activity-table match and a blank in the separate financial history. No inference about the reason for that blank is justified.

## Reproduce

Run in the full workspace with Python 3.12 and pypdf 6.21.4. Only the restore command needs network access.

```sh
python pipeline/research_trace.py --verify
python -m unittest discover -s tests -p test_research_trace.py -v
python pipeline/research_trace.py --fetch
python pipeline/research_trace.py --build
```

Verification checks the national release and profile hashes, the selected 2022 summary bytes, both [pinned Maine reports](../config/eastern-maine.json), the eleven external captures, the report and calendar matches, the ranking and the browser output. It reads both state tables from the original PDFs and checks the hospital labels, exact fiscal columns, measure and agreement across editions. The [independent tests](../tests/test_research_trace.py) compare transcribed figures and report locators to the Atlas, reconcile the difference in leads and exercise ambiguous matches, changed counts and incorrect periods. Article interpretation and citation scope are manual. Restore the selected Atlas, national profiles and Maine evidence first. The trace restore command covers only the eleven captures, including exact compressed byte ranges for two ZIP members, and checks both compressed and inflated hashes. Missing snapshots at moving URLs may require the archived originals. Changed responses fail verification. Build writes only the trace script after the calculations pass. Never include raw HTML or complete source archives in the portable browser copy.
