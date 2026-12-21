# Whose beds go with AtlantiCare’s $789 million?

**Present on Admission: Standard Error** · Austin P. Fenerty · December 20, 2026

**The Medicare figure covers the medical center, including City and Mainland.** It cannot be attributed to the Atlantic City Campus alone. I could verify a published table placing both $789,082,951 and 180 staffed beds in the same row. I could not verify a publication dividing those two numbers.

[Offline checks](beds.py) · [Additional source captures](bed-sources.json) · [Earlier ranking and campus sources](sources.json) · [Reporting periods](README.md)

## How can we tell which campuses are in the filing?

1. [Definitive Healthcare’s July 4, 2023 New Jersey ranking](https://www.definitivehc.com/resources/healthcare-insights/top-hospitals-new-jersey-net-patient-revenue) puts Atlantic City Campus ninth. Figure 1 lists ID 2641, 180 staffed beds and $789,082,951 in net patient revenue. It ranks dollars. The article identifies Medicare cost reports as the source but does not identify the fiscal period or report number for this row.
2. [New Jersey’s Medicaid attachment, PDF p. 2](https://www.medicaid.gov/Medicaid-CHIP-Program-Information/By-Topics/Waivers/1115/downloads/nj/Comprehensive-Waiver/nj-1115-request-eligible-hospitals-dsrip.pdf#page=2) gives both divisions Medicare number **310064**. A [federal survey on October 12, 2021](https://healthapps.nj.gov/facilities/documents/xvtf11.pdf) illustrates the link in the year under review. The form names City Campus, 1925 Pacific Avenue, under 310064. The survey took place at Mainland. The Medicare filing lists the Pomona address for Mainland on S-2.
3. [AtlantiCare’s financial statements, PDF p. 10](https://www.atlanticare.org/sites/default/files/pdf/about-us/financial-reporting/2021/atlanticare-health-system-inc-and-affiliates-audited-financial-statements-2021.pdf#page=10) describe one medical center with two hospital divisions. Its [2021 group return](https://projects.propublica.org/nonprofits/organizations/900779828/202222989349300232/full) lists both in Schedule H part V, reporting group 1, with distinct state license numbers 10101 and 10102. See [the return XML](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202222989349300232_public.xml), lines 1858–1897.
4. [CMS describes single reporting for multicampus hospitals](https://www.govinfo.gov/content/pkg/FR-2006-08-18/pdf/06-6692.pdf#page=199) on Federal Register p. 48068. The [cost report instructions, §§4040.3–4](https://www.cms.gov/files/document/r17p240i.pdf#page=317) require facility-wide patient revenue. In both the [2023 archive](https://data.nber.org/hcris/2552-10/web_update/HOSP10FY2021.zip) and the [CMS release](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2021.ZIP), 310064 reports exactly $789,082,951 for January 1 through December 31, 2021. This is the hospital reporting unit. The parent system has separate consolidated accounts.

## Trace a Mainland service into the dollars

[AtlantiCare’s history](https://www.atlanticare.org/about-us) dates the neonatal intensive care unit’s move from City to Mainland to 2005. Its [NICU description](https://www.atlanticare.org/services/womens-health/maternity/nicu) confirms the location. In the 2021 report, worksheet A names cost center 31.01. S-3 part I line 8.01 links it to 22 beds and 4,512 patient days. Worksheet C’s $23,442,007 in neonatal intensive care charges appears again on G-2. It is a component of gross revenue, so it cannot tell us Mainland’s share of net revenue.

| Check | Result | February 2023 archive rows | October 2026 CMS rows |
| --- | ---: | ---: | ---: |
| RPT · same fiscal dates | CCN 310064 | 2,665 · report 721138 | 5,342 · report 820980 |
| ALPHA · worksheet A, 31.01 | Neonatal ICU | 1,604,705 | 3,166,608 |
| NMRC · C, 31.01 column 8 | $23,442,007 | 8,588,388 | 16,340,245 |
| NMRC · G-2, 11.01 column 3 | $23,442,007 | 8,590,337 | 16,342,205 |
| NMRC · G-2, 16 column 3 | $130,486,081 | 8,590,341 | 16,342,209 |
| NMRC · G-2, 28 column 3 | $3,646,442,603 | 8,590,356 | 16,342,224 |
| NMRC · G-3, 1–3 column 1 | $789,082,951 | 8,590,361–363 | 16,342,229–231 |
| NMRC · S-3 I, 14 column 2 | 540 beds | 8,590,486 | 16,342,354 |

I summed the three special care amounts once, added routine care and carried that subtotal through G-2 lines 17, 18, 19, 23 and 24.10 to the gross total. Subtract $2,857,359,652 in allowances and deductions on G-3 to reproduce the net figure. No public campus allocation was available.

**Financial cross-check.** In the first column of the [consolidating schedules, PDF pp. 48–49](https://www.atlanticare.org/sites/default/files/pdf/about-us/financial-reporting/2021/atlanticare-health-system-inc-and-affiliates-audited-financial-statements-2021.pdf#page=48), the Medical Center’s cash and total net assets match the Medicare records to the reported thousand dollars ($36,071,149 and $1,098,529,304). Its net patient service revenue is $758,468,000. On Medicare G-2 line 31, $30,613,177 labeled bad debt enters expenses. The exact amount also appears on Schedule H part III, line 2. Moving it from expense to a deduction from patient revenue would leave the patient-service result unchanged and put revenue at $758,469,774, still $1,774 above the displayed audit figure. This is a classification test. The source reconciliation schedule would be needed to explain every dollar.

## Who actually calculated a ratio?

* [Hospital Prism’s City download](https://hospitalprism.com/api/hospitals/atlanticare-regional-medical-center-atlantic-city-campus-nj/json) carries 180 staffed beds under operations. In its 2021 financial history it pairs the $789,082,951 with **540**. [Mainland’s download](https://hospitalprism.com/api/hospitals/atlanticare-regional-medical-center-mainland-campus-nj/json) uses 310064* with an empty annual history. [Prism’s dictionary](https://hospitalprism.com/data#hcris) explains that the star identifies a subcampus whose financials are in the parent report. This is a publisher convention. The current value of 180 cannot establish the staffed count at both campuses in 2021.
* [Beauvais et al., Administrative Sciences, 2024](https://www.mdpi.com/2076-3387/14/9/192) used Definitive Healthcare data for 2,756 hospitals. Sections 2.2 and 2.5 and Tables 1–2 show 2021 net patient revenue per bed in an analysis of 2022 agency labor. The public results do not identify AtlantiCare, the roster of included hospitals, a row-level numerator or the denominator used here. This is a genuine use of the metric. Any effect on that study is unknown.

**Our sensitivity test.** Hold all 20 revenues and the other 19 listed bed counts fixed. At 180 beds AtlantiCare would rank first ($4,383,794 per bed). Changing only its denominator to the Medicare total of 540 moves it to fifteenth ($1,461,265). Repeating with Medicare bed counts for all 20 also gives fifteenth. The 540 comprises 470 general beds and 38 intensive, 22 neonatal intensive and 10 coronary care beds. Bed definitions and vintages differ. This test does not produce a corrected staffed-bed ranking. Definitive’s actual revenue rank remains ninth.

**Search boundary.** I checked publisher pages and downloadable fields, indexed research, hospital profiles, local and trade reporting and public replication repositories. Searches included both campus names, CCN 310064, the exact dollars, $4,383,794.17 and rounded variants with revenue per bed, per staffed bed and NPR per bed. A missed or private analysis remains possible. The smallest decisive item would be a published ratio with the matching provider, year and inputs or a study extract identifying that row. Outreach stays on hold.

Run `python -B notebooks/geisinger-network/atlanticare/beds.py` from the full workspace. It uses the earlier notebook’s files, two locked FY2021 archives, the selected New Jersey comparison and ten additional local captures. The checks verify rows, classifications and arithmetic. They cannot establish an author’s choice of input or prove a negative search result. No release selection changed.
