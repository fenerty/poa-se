# Following reported amounts into research

[Explore the eight reports](../site/trace.html) · [Inspect the source register and queries](../config/research-trace.json) · [Read the verification code](../pipeline/research_trace.py)

The inquiry starts with previously investigated reports, so these matches cannot estimate the frequency of a problem in the full database. The public sources may share CMS as an upstream supplier. Matching dollars show reuse of the same amounts. They cannot independently validate those amounts, identify who entered them or establish an effect on a study.

## Which figures reappear?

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

## How strong is the ranking evidence?

The [Definitive Healthcare list](https://www.definitivehc.com/resources/healthcare-insights/top-hospitals-maine-net-patient-revenue) ranks Eastern Maine first at exactly $2,049,507,129. Maine Medical Center is second at $1,711,879,407. In the [interactive comparison](../site/trace.html#ranking), replacing the first figure with [Maine’s hospital result](https://mhdo.maine.gov/_pdf/Report_B_All_Financial_Hosp_v5.0.Rmd.pdf#page=87) of $870,166,743 moves Eastern Maine to second among the ten listed. The list identifies HospitalView data as of April 2024 and omits hospital fiscal dates. This sensitivity test cannot establish the data path or a common-year ranking.

**Two calendar years change in the same scenario.** Substitute only the state value in report 800403. Keep the adjacent reports and the day weights fixed. The $1,179,340,386 difference reduces synthetic revenue by $297,258,399 in 2021 and $882,081,987 in 2022. The resulting totals are $887,717,494 and $884,146,309. Calculate before rounding. This illustrates how a single entry can influence two observations. It does not estimate a study effect.

Six weaker directory matches use provider, displayed year and amount. One list labels the column simply “Revenue”. Walworth uses the year ending June 2022. Loma Linda has a 2014 activity-table match and a blank in the separate financial history. No inference about the reason for that blank is justified.

## Reproduce

Run in the full workspace with Python 3.12. Only the restore command needs network access.

```sh
python pipeline/research_trace.py --verify
python -m unittest discover -s tests -p test_research_trace.py -v
python pipeline/research_trace.py --fetch
python pipeline/research_trace.py --build
```

Verification checks the national release and profile hashes, the existing Maine source, the eleven external captures, the report and calendar matches, the ranking and the browser output. Article interpretation and citation scope are manual. Restore uses the exact compressed byte ranges for the two ZIP members and checks both compressed and inflated hashes. Missing snapshots at moving URLs may require the archived originals. Changed responses fail verification. Build writes only the trace script after the calculations pass. Never include raw HTML or complete source archives in the portable browser copy.
