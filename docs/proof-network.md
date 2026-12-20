# When hospital reports share a financial statement

These six cases cover four provider organizations. The [evidence register](../config/proof-network.json) preserves each report ID, assessment, limitations and source locators. Dates below refer to the actual fiscal period. The national file year can precede the year shown on an audit.

## Madonna Rehabilitation Hospital · Nebraska

**Three reports carry the same $7,712,606 loss for the year ended June 30, 2025.** Count it once when describing the organization. Summing the three rows would turn one reported result into a $23,137,818 loss.

| Medicare report | CCN | Provider description | 2025 Schedule H facility |
| --- | --- | --- | --- |
| 827554 | 282000 | Lincoln long-term care | 3 · 5401 South Street |
| 827946 | 282003 | Omaha long-term care | 2 · 17500 Burke Street |
| 827716 | 283025 | Lincoln rehabilitation | 1 · 5401 South Street |

The [same-period Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202641559349301109_public.xml) groups all three listings under A. Location and service type support these correspondences. Part III describes two rehabilitation facilities and two long-term care hospitals across two campuses. [Note 1 on PDF page 10 of the audit](https://app.fac.gov/dissemination/report/pdf/2025-06-GSAFAC-0000397134) also describes those services. A count of service locations need not equal the number of Medicare reports.

| Dollars | Audit, PDF p. 7 | Each CMS G-3 | CMS less audit |
| --- | ---: | ---: | ---: |
| Patient revenue | 181,372,964 | 186,956,140 | +5,583,176 |
| Expenses | 206,395,939 | 206,384,471 | −11,468 |
| Other revenue and investment income combined | 17,310,369 | 11,715,725 | −5,594,644 |
| Revenue less expenses | −7,712,606 | −7,712,606 | 0 |

The audit’s $11,510,557 in other operating revenue enters before its operating loss of $13,512,418. Investment income of $5,799,812 brings the result to the final loss. CMS places its other income after the patient-service calculation. The bridge above groups categories for comparison. It cannot identify which individual accounts moved between them. The prior-year audit column shows $2,974,955 compared with $2,974,958 on reports 821976, 844662 and 791150. That $3 difference remains unresolved.

**Qualification.** The auditor’s September 17, 2025 opinion on PDF pages 3–5 is qualified because Madonna omitted The Madonna Foundation, a controlled affiliate, from consolidation and did not record its interest. Note 14 summarizes the Foundation separately. The comparison uses Madonna’s own stated result. The tax return’s Schedule D Part XII confirms audited expenses. Its Form 990 surplus has a different basis.

The audit corroborates the shared bottom line. It gives no independent allocation to the three CCNs. In G-2 column 2, $1,272,749 appears at lines 18 and 27.14 on 827554, 27.05 and 27.13 on 827946, and 27.05 and 27.12 on 827716. A second repeated amount of $981,599 relates to Omaha. The audit does not resolve these entries. Preserve the original reports and avoid assigning each the organization’s total in an aggregate.

## Cornerstone Hospital Houston · Webster, Texas

[CMS lists CCN 452032 at 709 Medical Center Boulevard](https://www.cms.gov/Medicare/Quality-Initiatives-Patient-Assessment-Instruments/LTCH-Quality-Reporting/Downloads/LTCH-QRP-FY-2018-APU-Compliant-List.pdf) as the Clear Lake site. For September 1, 2017 through August 31, 2018, report 721860 puts $43,444,041 in outpatient revenue on G-2 line 18 and in total operating expenses on G-3 line 4. The [locked annual summary](../config/cms.lock.json), 2017 edition, data record 4,691, provides a second view of the same Medicare filing.

| Dollars | Patient revenue | Charges | Difference |
| --- | ---: | ---: | ---: |
| Inpatient | 213,766,444 | 253,245,769 | −39,479,325 |
| Outpatient | 43,444,041 | 3,964,715 | +39,479,326 |
| Total | 257,210,485 | 257,210,484 | +1 |

The split deserves review even though the combined amounts nearly agree. The Texas [2017](https://www.dshs.texas.gov/sites/default/files/thcic/OutpatientFacilities/OutpatientReportingStatus4Q2017.pdf) and [2018](https://www.dshs.texas.gov/sites/default/files/thcic/OutpatientFacilities/Outpatient-Reporting-Status%2C-4Q2018.pdf) status tables mark facility 698004 with three asterisks in every quarter. The legends indicate no outpatient services within the [surgical and radiological reporting program](https://www.dshs.texas.gov/chs/thcic/downloadandpurchasedata/outpatientPUDF). Bellaire has a separate state identifier, 698005. These calendar quarters overlap the report period but do not reconstruct it. The scope of the Medicare revenue categories can differ from the state reporting program. No independent source reviewed verifies the $43,444,041 allocation.

## Mercy Hospital Grayling · Michigan

In report 627616, July 2012 through June 2013, G-2 line 27 carries $2,816,295 inpatient and $1,165,378 outpatient. G-3 lines 24.04 and 24.05 identify the same amounts as physician revenue. Their sum is $3,981,673. Following the entries through gross charges, allowances and net revenue would require a more detailed reconciliation.

[Trinity Health – Michigan’s return](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/201431339349302078_public.xml) lists Grayling eighth among nine hospitals. Its address is 1100 East Michigan Avenue, while the CMS cost report shows 1110 Michigan Avenue. The [Michigan Medicaid schedule on PDF page 15](https://www.michigan.gov/mdhhs/-/media/Project/Websites/mdhhs/Folder1/Folder96/Michigan_DSH_2013_Agreed_Upon_Procedures_Report_-_Final.pdf?hash=0646C07BECB272BEEA9451484FC30E7F&rev=d4018a48637b4f0b9b11195b0732a210) connects the hospital name to CCN 230058 and covers a rate year ending September 30, 2013. Neither source isolates the flagged physician revenue for the Medicare period.

## Springfield Regional Medical Center · Ohio

Report 615357 covers calendar 2015. G-2 line 27 and G-3 line 27.01 show $3,429,617 in equipment revenue and expense respectively. They offset in overall income. The revenue side enters the patient-service measure before the other expense is deducted.

The [2015 Community Mercy Health Partners return](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/201633169349301508_public.xml) lists Springfield Regional and Mercy Memorial in Urbana. Schedule H Part V Section D separately identifies Community Mercy Home Medical Equipment in Springfield. A [February 2015 federal labor case](https://www.nlrb.gov/case/09-RM-146391) identifies the medical center at both 2615 East High Street and 100 Medical Center Drive, resolving the differing addresses on the Medicare report and tax return. A [later CMS listing](https://www.cms.gov/medicare/medicare-general-information/medicareapprovedfacilitie/carotid-artery-stenting-facilities/community-mercy-health-partners) connects the trade name to CCN 360086. The supplier’s presence supports the activity. No reviewed schedule assigns the $3,429,617 to that supplier.

## Source handling

The register uses UTC capture timestamps and SHA-256 for retained files. The two federal webpage captures use a plain-text extension and retain the original HTML bytes. Repeated references to the same file represent one artifact. Unknown publication dates remain blank. Filing timestamps, audit opinion dates and rate periods in the locators serve distinct purposes. The linked Texas data index supplies context and has no retained copy.
