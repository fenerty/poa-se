# Eastern Maine Medical Center · a repeated inpatient amount

**The state’s unconsolidated hospital report supports counting $1,179,340,387 once.** For the period October 1, 2021 to September 30, 2022, [CMS FY2022](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2022.ZIP) report 800403 for provider 200033 includes that amount twice in gross patient revenue. Removing one occurrence for a diagnostic comparison reproduces the state’s gross revenue exactly, net patient service revenue within $1 and overall deficit within $3. The CMS source remains unchanged.

## Check the source cells

In the numeric member, G-2 line 18 column 1 and line 27.02 column 1 each contain $1,179,340,387 at records 7,399,690 and 7,399,694. Each has an equal total in column 3. The second entry has no informative label in the extract. Line 28 adds both to inpatient revenue, producing $2,358,680,774. Outpatient revenue is $1,306,029,816. Together they reconcile to $3,664,710,590. G-3 uses that total at record 7,399,703.

[Maine Health Data Organization Report B](https://mhdo.maine.gov/_pdf/Report_B_All_Financial_Hosp_v5.0.Rmd.pdf#page=87), produced December 19, 2023, reports hospital-level figures derived from audited statements. Its Northern Light Eastern Maine Medical Center table appears on printed pages 86–87, PDF pages 87–88. The table uses fiscal-year labels. The Form 990 below confirms the reporting entity’s exact fiscal dates.

| FY2022, dollars | CMS reported | Remove one G-2 amount | State hospital table |
| --- | ---: | ---: | ---: |
| Gross inpatient revenue | 2,358,680,774 | 1,179,340,387 | 1,179,340,388 |
| Gross outpatient revenue | 1,306,029,816 | 1,306,029,816 | 1,306,029,815 |
| Gross patient revenue | 3,664,710,590 | 2,485,370,203 | 2,485,370,203 |
| Net patient revenue | 2,049,507,129 | 870,166,742 | 870,166,743 |
| Operating expenses | 1,063,461,932 | 1,063,461,932 | 1,063,461,929 |
| Other income on G-3 vs other operating revenue in Maine | 114,429,245 | 114,429,245 | 114,429,245 |
| Overall income or deficit | 1,098,937,334 | −80,403,053 | −80,403,050 |

The diagnostic leaves $1,615,203,461 in allowances and all other inputs unchanged. Service income moves from $986,045,197 to −$193,295,190. Dividing each by the corresponding net patient revenue gives +48.11% and −22.21%. Maine’s operating measure includes other operating revenue and therefore has a different numerator. Its own operating loss is $78,865,941. Including $1,537,109 of net nonoperating losses gives the deficit in the table.

## Independent checks and limits

- [Maine Report A](https://mhdo.maine.gov/_pdf/Report_A_FY25_Select_Financial_Hosp_261023.pdf#page=39), produced October 19, 2026, again reports $870,166,743 of net patient service revenue in FY2022, between $893,632,034 in FY2021 and $925,626,794 in FY2023. This checks whether the same agency retained the figure in a later publication.
- The [public Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202312199349301476_public.xml) for EIN 01-0211501 covers the exact period. Its $1,055,640,492 of total revenue minus $1,129,319,883 of expenses gives a $73,679,391 deficit. The legal filing entity and tax presentation differ from the state’s hospital table. Its $952,087,839 of program service revenue cannot substitute for net patient revenue.
- The [source register](../config/eastern-maine.json) pins all three originals. Neither state report identifies the CMS submission by record number. The evidence strongly supports duplicate inclusion, but the original reporting process, responsibility and any subsequent correction remain unknown.
