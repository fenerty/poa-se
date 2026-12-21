# Did anyone report that AtlantiCare’s revenue doubled?

**Present on Admission: Standard Error** · Austin P. Fenerty · December 20, 2026

**Both amounts were published. I found no verified claim of 109% annual growth.** [Hospital Finance Atlas](https://hospitalfinanceatlas.com/hospitals/nj/atlanticare-regional-medical-center-city-campus-310064/) plots $377.9 million for 2020 and $789.1 million for 2021. The chart’s two year labels make the jump easy to misread. The five-year table gives exact dates and explicitly identifies a 184-day year. The underlying cell titles contain the exact dollars. Its [methodology](https://hospitalfinanceatlas.com/methodology/) explains that amounts are left as reported. I would keep this as a control case. A graph alone supplies no evidence about what its author believed.

[Capture inventory](sources.json) · [Offline verification](check.py) · [Related investigations](../README.md)

## What does 109% actually compare?

I matched AtlantiCare Regional Medical Center, Medicare provider 310064, in three [locked CMS files](../../../config/cms.lock.json). The CSV row numbers count the header. The file year follows the start of the reporting period.

| CMS file and row | Report | Coverage | Days | Net patient revenue |
| --- | --- | --- | ---: | ---: |
| [2019, row 6,061](https://data.cms.gov/sites/default/files/2026-09/93e2ef4e-7e38-41b8-b858-6434061194fb/CostReport_2019_Final.csv) | 837776 | July 2019 – June 2020 | 366 | $705,196,791 |
| [2020, row 4,973](https://data.cms.gov/sites/default/files/2026-09/3751e76b-c99e-48d0-b1e5-0706d9eeaf4d/CostReport_2020_Final.csv) | 785252 | July – December 2020 | 184 | $377,897,562 |
| [2021, row 5,601](https://data.cms.gov/sites/default/files/2026-10/8b21076c-309e-4eff-a3fe-bd11dff527ca/CostReport_2021_Final.csv) | 820980 | January – December 2021 | 365 | $789,082,951 |

[AtlantiCare’s audited statements, PDF p. 10](https://www.atlanticare.org/sites/default/files/pdf/about-us/financial-reporting/2021/atlanticare-health-system-inc-and-affiliates-audited-financial-statements-2021.pdf#page=10) date the fiscal year-end change from June to December to July 23, 2020. The separation from Geisinger took effect November 1. The short report straddles that date.

| Question | Calculation | Change |
| --- | --- | ---: |
| How different are the two consecutive totals? | $789,082,951 ÷ $377,897,562 − 1 | +108.81% |
| How did average daily revenue differ? | ($789,082,951 ÷ 365) ÷ ($377,897,562 ÷ 184) − 1 | +5.26% |
| How did estimated calendar-year revenue change? | $789,082,951 ÷ $728,569,190.31 − 1 | +8.31% |
| What if we skip the short report? | $789,082,951 ÷ $705,196,791 − 1 | +11.90% |

These are my comparisons. The daily calculation retains seasonality and pandemic effects. The last pair is two full years with six months between them. None measures an effect of independence.

**The strongest calendar check.** [Adam Sacarny’s method](https://github.com/asacarny/hospital-cost-reports) assigns a share of each fiscal report to the calendar year. For 2020 I get $705,196,791 × 182/366 + $377,897,562 = $728,569,190.31. That matches the [pinned research extract](../../../config/research-trace.json) to the cent. The first 182 days are estimated at the earlier report’s average daily rate. Actual first-half revenue remains unknown. The 8.31% rate is my calculation using that dataset.

* The [download](https://sacarny.com/public-files/hospital-cost-report/latest/hospital-cost-report.zip) can change. The pinned members have a June 27, 2025 modification date. In `hcris_rpt.csv`, rows 99,504–99,506 give reports 796101, 785252 and 760233. All three match the CMS periods and dollars. Two report numbers differ.
* In `hcris_hospyear.csv`, rows 94,803–94,804 give the calendar estimates. The check requires complete, nonoverlapping coverage for both years.

## Where the comparison went

* **Different starting period.** [PayerPrice](https://payerprice.com/hospitals/atlanticare-regional-medical-center-310064) explicitly excludes reports under ten months. [Hospital Almanac, PDF p. 3](https://halmanac.blob.core.windows.net/reports/SUM_Hospital_Compare_Revenue_NewJersey.pdf#page=3) shows 366 days and 365 days with the earlier June end date. Its KPI943 label is total operating revenue. The dollars match the two full reports. [Hospital Prism’s City Campus profile](https://hospitalprism.com/hospitals/atlanticare-regional-medical-center-atlantic-city-campus-nj) contains the same dates and amounts in the embedded fiscal records. [Velarion](https://www.velarionrecords.com/hospital/310064) uses full-year reports 837776 and 820980. None of those records uses the $377.9 million baseline.
* **Policy downloads.** NASHP and Rice’s [2020–24](https://tool.nashp.org/downloads/NASHP%202020-2024%20HCT%20Data%202025%20Dec.xlsx) and [2011–24](https://tool.nashp.org/downloads/NASHP%202011-2024%20HCT%20Data%202025%20Dec.xlsx) workbooks both use the June 2020 and December 2021 reports. See Downloadable_2020-24 rows 13,212–13,213 and Downloadable rows 37,618–37,619. Columns D/E give dates, R gives revenue, and DQ flags multiple reports for 2020. I did not find a published growth claim in these rows.
* **Another 109%.** [The consolidated statement, PDF p. 7](https://www.atlanticare.org/sites/default/files/pdf/about-us/financial-reporting/2021/atlanticare-health-system-inc-and-affiliates-audited-financial-statements-2021.pdf#page=7) shows $460.257 million and $961.911 million of net patient service revenue, a raw increase of 108.99%. Its headings explicitly distinguish six and twelve months. Those are system amounts. A search hit for 109% alone cannot identify the hospital comparison.
* **Another measure.** [New Jersey’s August 2023 meeting minutes, PDF p. 2](https://www.nj.gov/njhcffa/meeting/minutes/pdf/2023/August%2024%202023%20Minutes.pdf#page=2) describe an increase exceeding 200% in excess revenue over expenses. The 2020 basis for that comparison remains unverified. It is a different measure.

## A separate question about two campuses

[Definitive Healthcare’s July 4, 2023 ranking](https://www.definitivehc.com/resources/healthcare-insights/top-hospitals-new-jersey-net-patient-revenue) lists the Atlantic City Campus ninth with $789,082,951 and 180 staffed beds. It makes no 2020 comparison. [The Medicaid program’s NJ attachment, PDF p. 2](https://www.medicaid.gov/Medicaid-CHIP-Program-Information/By-Topics/Waivers/1115/downloads/nj/Comprehensive-Waiver/nj-1115-request-eligible-hospitals-dsrip.pdf#page=2) lists the Mainland and City divisions under 310064. AtlantiCare’s 2021 audit also identifies both divisions. The Medicare match is a provider report. The [follow-up audit](beds.md) confirms that the Medicare reporting unit covers both campuses. A City-only allocation remains unavailable.

All 20 dollar values in Figure 1 have unique matches among the [project’s paired New Jersey records](../../../site/national/4646dd7c92d5eb2a/31.js) using the archived amounts. The 20 unique providers preserve $16,093,046,725 and span four fiscal periods. AtlantiCare matches [archived report 721138](https://data.nber.org/hcris/2552-10/web_update/HOSP10FY2021.zip), with 540 beds. The source feed is unverified. Sixteen of the 20 bed counts agree.

**A test of reuse only.** Divide each listed revenue by the corresponding listed staffed beds and AtlantiCare is first of the 20 at $4.38 million per bed. Use each matched Medicare bed count instead and it is fifteenth at $1.46 million. Staffing, period and campus coverage can differ. Neither ratio is a verified campus measure. The publisher ranked total revenue, which stays ninth. I found no published use of this derived ranking.

## Search limits and verification

I checked public web results for the exact dollars with and without commas, rounded amounts, the $411.2 million difference, 108.81%, 108.8%, 109%, “doubled” and “more than doubled” alongside AtlantiCare, ARMC, City Campus, 310064 and the 2020–21 dates. I checked indexed local and trade coverage, hospital profiles, state finance material, research and policy sources including PubMed, Health Affairs and KFF. Some local archives and paid datasets were unavailable. I could not verify an AtlantiCare AI strategic brief. This is a bounded search, and the absence of a match cannot prove nobody printed the claim.

From the project root run `python -B notebooks/geisinger-network/atlanticare/check.py` using the project environment. It checks 14 dated captures (3,050,571 bytes), the three Medicare periods, both policy workbooks, fiscal and calendar research rows and the 20 matches. The existing [audited statement capture](../sources.json) is separate. Original publisher files stay in the full workspace. Narrative interpretation and search coverage require human review. No site release or outreach resulted from this check.
