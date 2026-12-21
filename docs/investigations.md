# Did one hospital change a published result?

Present on Admission: Standard Error · Austin P. Fenerty · December 20, 2026

The [three investigations](../site/holy-family.html) share local edition `6eec83834633bd92`. [Source register](../config/investigations.lock.json) · [build tracker](../site/tracker.html#investigations) · [calculation code](../pipeline/investigations.py) · [independent checks](../tests/test_investigations.py).

## Holy Family Memorial

**[Does the AI brief’s recovery survive?](../site/holy-family.html#recovery)** Only one of six omissions changes the direction. [Hospital Prism](https://hospitalprism.com/systems/froedtert-thedacare-health-inc/intel) describes performance after the merger as “exceptionally strong.” I reproduced the reported increase in the six hospitals’ combined patient-service income. Without Holy Family the remaining five instead went from a $320 million gain to a $1.06 billion loss. [Inspect every omission](#a-financial-narrative-and-two-controls). The test keeps the original dollars and changes which hospitals contribute. It neither corrects a filing nor measures the impact of the merger.

### Did the same hospital affect a policy dashboard?

**Yes, in a published system total.** I used the National Academy for State Health Policy’s [Hospital Cost Tool](https://tool.nashp.org/), produced with Rice University. In [Compare Health Systems](https://public.tableau.com/shared/9PFY2S757?:display_count=n&:origin=viz_share_link&:embed=y&:device=desktop), choose Profitability, Total Net Income (Loss) in dollars, 2024, Wisconsin, all systems, bed sizes and ownerships. Inspect the rightmost bar. The [single-system view](https://public.tableau.com/shared/3GZYNCFZX?:display_count=n&:origin=viz_share_link&:embed=y&:device=desktop) displays the same five-hospital total. If filters reset, select Froedtert and the Medical College of Wisconsin.

The [December 30, 2025 workbook](https://tool.nashp.org/downloads/NASHP%202024%20HCT%20Data%202025%20Dec.xlsx) labels both revenue and net margin invalid at R4289 and V4289. Net income remains numeric. The cover distinguishes invalid values (NA) from missing values (a dot). These are all the rows for system ID HSI00000386. They share July 1, 2023 through June 30, 2024.

| Downloadable_2024 | CCN | Hospital | Column U |
| --- | --- | --- | ---: |
| 4270 | 520063 | St. Joseph’s | −$5,083,741 |
| 4288 | 520103 | Community Memorial | −$25,290,909 |
| 4289 | 520107 | Holy Family Memorial | $2,224,170,590 |
| 4297 | 520177 | Froedtert Memorial Lutheran | −$1,014,341,731 |
| 4310 | 520213 | Froedtert Health Neighborhood | $9,191,237 |
| | | **Published and reconstructed** | **$1,188,645,446** |

The four other entries sum to −$1,035,525,144. The difference to the displayed number equals U4289 exactly. I matched all 23 Wisconsin chart labels, counts, order and dollar totals to the workbook. The preserved chart transcription comes from each bar’s tooltip. Separate screenshots, accessible text and publisher images preserve the two views and comparison controls. The register distinguishes observed records from original publisher downloads. Reopening a live dashboard can return newer data.

**Denominators.** I grouped the 125 Wisconsin records by system ID. Independent hospitals are one comparison group. Of 24 groups, Mercyhealth has no numeric income for either hospital and no bar. The displayed counts include 123 records. Only 117 supply numeric income. Aspirus shows 12 hospitals and six numeric incomes. Across the country, 4,361 of 4,468 provider numbers have numeric U. Holy Family is the largest and the only one with nonnumeric R among those 4,361. All 4,344 complete rows reconcile R = U + S − T within one cent.

**Limits.** NASHP’s Wisconsin bars sum to $2,529,613,498. The displayed groups and the national estimate have different evidence. The [overview](https://tool.nashp.org/) gives about $120 billion. Numeric U sums to $119,470,529,885, or $117,246,359,295 without Holy Family. These sums do not identify the national filters. I found no basis here for attributing a change to a peer-reviewed estimate, decision or payment.

### One zero

In [FY2023 Medicare worksheets](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2023.ZIP), report 839482, use numeric file HOSP10_2023_nmrc.csv. Record numbers below count the first data row as 1.

| Worksheet | Numeric rows | Reported dollars |
| --- | ---: | ---: |
| C, line 200 col 8, total charges | 16,105,505 | 320,748,764 |
| G-2, line 19 cols 2 and 3, outpatient and repeated total | 16,106,412–413 | 2,497,200,622 |
| G-2, line 28 col 3, gross | 16,106,418 | 2,568,228,762 |
| G-3, lines 1–5, gross through patient-service result | 16,106,421–425 | 2,568,228,762 − 237,734,389 − 110,462,417 = 2,220,031,956 |
| G-3, lines 25 and 29, other income and net income | 16,106,427 and 429 | 4,138,634 and 2,224,170,590 |

Removing one adjacent zero reduces the outpatient entry to $249,720,622. Carry the $2,247,480,000 difference once through revenue and income with all other amounts fixed. Gross becomes $320,748,762, just $2 below C. Net patient revenue becomes $83,014,373 and net income becomes −$23,309,410. [WHA facility 178](https://www.whainfocenter.com/getmedia/68d268b9-e32d-4c01-82f9-6f8c9bf314f3/178_gms_2024.pdf#page=4), pp. 1 and 4, reports $83,052,000 and −$23,276,000. The survey and worksheets can share source records. The component splits still differ. Confirm the intended entry with the underlying schedule.

Holding the other 22 bars fixed, the hypothetical five-hospital total of −$1,058,834,554 would rank last. Omitting Holy Family also places the group last. The $1.014 billion loss on row 4297 deserves separate review. These scenarios do not establish the consolidated system’s actual financial performance.

I chose the search after seeing this filing. Of 86,216 worksheets, 63,543 have positive gross, charges and G-2 line 19 column 2. Of these, 3,412 have gross at least $100 million above charges. In 1,931 I could remove a zero. For each, minimize the absolute gap to C over distinct deletions. The next gap is $86,168. This is a diagnostic comparison with no prevalence or probability interpretation.

### Other downstream uses

* [YieldGuard](https://yieldguard.health/hospital-price-transparency/holy-family-memorial-manitowoc-wi/) and [Hospital Finance Atlas](https://hospitalfinanceatlas.com/hospitals/wi/froedtert-holy-family-memorial-hospital-520107/) report a 96.5% fall. Divide the next period’s $80,913,973 by $2,330,494,373 and subtract one. Starting from $83,014,373 gives a 2.5% fall. The first source labels by ending year, the second by starting year. Summary IDs 839482 and 822322 match the amounts in detailed reports 839482 and 844585. [Healthcare Almanac p. 74](https://halmanac.blob.core.windows.net/reports/SUM_Hospital_Profile_2024_Largest.pdf#page=74) displays the reported profit and revenue rank.
* NASHP commercial profit BP4289 is $2,260,591,902.44, fifth among 4,417 numeric amounts. AU4289 is 98.53%. On this row, BL + BN + BO + BP + Y − AB − AE reconstructs the same implied revenue as U + S − T to the cent. BM is missing and omitted. This is a check on this record only. See the [variable definitions](https://tool.nashp.org/downloads/NASHP%20HCT%20Data%20Variable%20Definitions%202025%20October.docx).
* [Chartis Wisconsin p. 3](https://info.chartis.com/hubfs/CCRH/Policy%20Institute%202026/Wisconsin%20Provider%20Level%20Super%20Table%202026.pdf?hsLang=en#page=3) prints a 95.3% margin at row 4. The [national table](https://info.chartis.com/hubfs/CCRH/Policy%20Institute%202026/Chartis_Rural%202026%20National%20Data%20Table_FL01.15.26.pdf?hsLang=en) excludes outliers. Only 8/51 or 11/70 round to its 15.7% negative share with at most 77 hospitals. Even the largest 51 sequestration amounts fall short. Assuming a common cohort, same vintage and nearest-dollar rounding, only one subset of 70 matches four dollar totals within $35.50 each. It omits six blank margins and Holy Family. The sequestration and bad-debt revenue and GDP differences are −$1, −$4, +$3 and $0. The reconstructed median is 7.7% versus 7.5% published. This suggests exclusion under those assumptions. The actual filters remain unknown.

### National estimate and citations

**Can we confirm the $120 billion?** The public [NASHP overview](https://tool.nashp.org/) supplies an approximate figure. I found no posted calculation tying it to a specific set of records. The [interactive replay](../site/holy-family.html#national) tests the national benchmark separately from the verified Wisconsin total.

I compared the FY2024 rows of three December 30, 2025 workbooks. All 4,468 provider numbers matched once in each file. The 26 fields read by the builder agree across all three, including dates, income, revenue, expenses, adjusted discharges and the invalid and missing markers. The three downloads share an underlying release.

| File | Sheet | Holy Family income | Coverage |
| --- | --- | --- | --- |
| [2024](https://tool.nashp.org/downloads/NASHP%202024%20HCT%20Data%202025%20Dec.xlsx) | Downloadable_2024 | U4289 | All 4,468 rows |
| [2020–24](https://tool.nashp.org/downloads/NASHP%202020-2024%20HCT%20Data%202025%20Dec.xlsx) | Downloadable_2020-24 | U21654 | Column C = 2024 |
| [2011–24](https://tool.nashp.org/downloads/NASHP%202011-2024%20HCT%20Data%202025%20Dec.xlsx) | Downloadable | U62105 | Column C = 2024 |

With 4,361 numeric incomes the sum is $119,470,529,885. The other 4,360 total $117,246,359,295. To the nearest billion these give $119 billion and $117 billion. To the nearest $10 billion both give $120 billion. No claim about NASHP’s actual rounding follows. Column BA has 4,233 numeric adjusted-discharge entries totaling 73,220,874, below the overview’s roughly 74 million.

The [national discharge view](https://public.tableau.com/views/NASHP_Explore_By_State/d_EBS_RC1) gives a median of 9,609 and count of 4,391. The [national net margin view](https://public.tableau.com/views/NASHP_Explore_By_State/d_EBS_Prof3) displays 6% as a median. The worksheet median discharge count is 9,587. Excluding 77 multiple-report flags in DQ gives the same 4,391 count but a 9,650 median and $117,491,462,006 of income including Holy Family. This was a sensitivity. Neither chart supplies an unrounded national net income total.

#### An Indiana report that reached the news

The [Employers’ Forum of Indiana report](https://employersforumindiana.org/media/resources/EFI_Response_IHA_KH_Report_Full.pdf#page=2) dated January 29, 2026 cites the cost tool accessed January 27. The [archived distribution copy](https://mcusercontent.com/8bec1212fda403b7123e3a782/files/f8c6cddc-e115-a557-35a3-7ae4e4680009/EFI_Review_IHA_KH_Report_Complete.pdf#page=2) came from the [Indiana Capital Chronicle article](https://indianacapitalchronicle.com/2026/02/03/analysis-of-hospital-associations-woes-finds-no-uniform-narrative-of-financial-distress/) by Leslie Bonilla Muñiz, February 3. [Indiana Public Media](https://www.ipm.org/news/2026-02-04/analysis-of-hospital-associations-woes-finds-no-uniform-narrative-of-financial-distress) republished the same story on February 4. These constitute a single reporting chain.

I matched 114 distinct Indiana providers on all four dollar columns R through U in the appendix, pp. 3–5 and 7–8. Each match was unique. The five groups of 21, 30, 31, 16 and 16 reconcile to the published group amounts and total $31,425,238,110 revenue and $4,041,554,244 income. Indiana’s only other workbook row is IU Health Arnett, provider 150173, row 1318. Its R and U values are missing. Its $396,879,220 expense changes the operating margin from −3.5% for the appendix alone to the reported −4.8% when each column is summed separately. This is evidence for testing the same calculation nationally.

| Workbook calculation | Net income | Patient revenue | Net margin | Operating margin |
| --- | ---: | ---: | ---: | ---: |
| Indiana, independent column sums | $4,041,554,244 | $31,425,238,110 | 12.9% | −4.8% |
| US, independent column sums | $119,470,529,885 | $1,322,625,606,061 | 9.0% | −3.9% |
| US, omit Holy Family | $117,246,359,295 | $1,322,625,606,061 | 8.9% | −3.9% |
| US, both R and U numeric | $117,246,359,295 | $1,322,625,606,061 | 8.9% | −2.8% |

I divided the sum of U by the sum of R for the net margin, and used (sum of R minus sum of S) divided by sum of R for the Forum’s operating measure. All four reported rates on p. 2 match the first two rows. Only Holy Family contributes income without revenue. The national ratio falls from 9.0328% to 8.8647% if its income is removed. The exclusion test uses the published markers and makes no substitution for either field.

The article’s 43% comparison follows from 12.9 divided by 9.0 minus one, rounded to a whole percent. Under the same convention 12.9 versus 8.9 gives 45%. Using unrounded rates gives 42.4% and 45.1%. This replay suggests the national benchmark may reflect Holy Family. A rounded national rate does not uniquely identify the authors’ calculation. Neither the article nor the report names Holy Family or quotes the $120 billion estimate.

#### A financial narrative and two controls

[Hospital Prism’s AI-generated strategic summary](https://hospitalprism.com/systems/froedtert-thedacare-health-inc/intel) cites Medicare directly. Its six linked hospitals are 520177, 520103, 520063, 520107, 520021 and 520213. I checked all 12 records for the years ending June 2023 and June 2024, matching dates, patient revenue, expenses, patient-service result and net income to the pinned Medicare worksheets. The reported growth from $297 million to $1.16 billion reproduces at $297,120,995 and $1,160,067,671. Their revenue figures reproduce at $3,545,211,943 and $4,525,481,736. Applying the single-zero scenario once gives −$1,087,412,329 for the second patient-service result. This is a test of a six-provider narrative, separate from NASHP’s five-provider net income. It cannot establish merger effects or financial performance of all affiliated entities.

For each omission I summed G-3 line 5 across the other five hospitals each year. Every original value must appear in exactly five of these six sums. The change column subtracts 2023 from 2024.

| Hospitals included | FY2023 | FY2024 | Change |
| --- | ---: | ---: | ---: |
| All six | $297,120,995 | $1,160,067,671 | +$862,946,676 |
| Without Holy Family · 520107 | $320,363,060 | −$1,059,964,285 | **−$1,380,327,345** |
| Without Froedtert Hospital · 520177 | $244,221,885 | $2,207,167,504 | +$1,962,945,619 |
| Without Menomonee Falls · 520103 | $339,456,486 | $1,175,654,146 | +$836,197,660 |
| Without West Bend · 520063 | $8,269,241 | $1,175,386,009 | +$1,167,116,768 |
| Without Pleasant Prairie · 520021 | $282,418,982 | $1,151,217,723 | +$868,798,741 |
| Without New Berlin · 520213 | $290,875,321 | $1,150,877,258 | +$860,001,937 |

Holy Family’s own result rose by $2,243,274,021. The rest fell by $1,380,327,345, including a $1,099,998,943 decline at Froedtert Hospital. Together those two group changes give $862,946,676. [Open all 12 reports](../site/holy-family.html#recoveryRecords). The brief separately mentions 18 hospitals. Its six linked reports for FY2024 start in July 2023 and span the January 2024 merger.

Two other uses of the policy data help narrow the claim.

* [Vivian Ho’s August 20 Houston Chronicle column](https://www.houstonchronicle.com/opinion/outlook/article/hospitals-consolidation-prices-apps-22395737.php) explicitly uses NASHP. Its $246.8 billion operating profit is reproducible as $246,758,470,925 across 4,360 numeric entries in BQ. Holy Family’s BQ4289 is invalid. This is a useful control on the field selected.
* [Khodakarami and Segel in Health Services Research](https://pmc.ncbi.nlm.nih.gov/articles/PMC13747709/) use the tool’s 2021–24 data in a 3,447-hospital analysis. Their published methods do not identify this hospital or establish use of the affected income. The search of indexed reporting, policy briefs and research found no verified independent quotation of the affected five-provider total or the national estimate. Paywalls and missing cohort files limit this conclusion.

**Remaining evidence gaps.** The NASHP overview needs an unrounded FY2024 numerator, included-row count, filters and treatment of CCN 520107. The Forum’s national range and rounding formula on p. 2 remain separate questions. The [follow-up code](../pipeline/holy_family.py) and [tests](../tests/test_holy_family.py) run with the other investigations.

## Health Affairs

[Switch editions](../site/profitability.html) to replay the patient-care profit column of [Bai and Anderson, May 2016](https://www.healthaffairs.org/doi/abs/10.1377/hlthaff.2015.1193), methods p. 890 and Exhibit 3 p. 893. The paper’s 2,993 hospitals have fiscal years starting October 1, 2012 through September 30, 2013. My crosswalk uses hospital identity, location, beds and fiscal dates. Stanford’s published location is Palo Alto and the Medicare record uses Stanford. Inspect every ID and row locator on the page.

| FY2013 download | Reports | Matches to $0.1 million |
| --- | ---: | ---: |
| [July 2015](https://data.nber.org/hcris/2552-10/2015/7/HOSP10FY2013.zip) | 6,164 | 10 |
| [November directory, modified October 2015](https://data.nber.org/hcris/2552-10/2015/11/HOSP10FY2013.zip) | 6,185 | 9 |
| [February 2023 mirror](https://data.nber.org/hcris/2552-10/web_update/HOSP10FY2013.zip) | 6,248 | 7 |
| [October 2026 CMS](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2013.ZIP) | 6,248 | 7 |

For each edition I require one record per selected provider, the same period and matching beds. G-3 lines 3 − 4 + 23 give profit. Blank appropriations add nothing. Sutter’s $431,722 is a useful control. Gundersen report 553909 gives $302,474,941. Report 816487 gives $470,573,289. Norton changes between 550497 and 560191 through deductions alone. Swedish changes through expenses. An archive reproducing the ten values cannot identify the authors’ input version or establish the full ranking, per-discharge measures or regression sample.

## California

[Explore the changed groups](../site/california.html). Hold the selected Atlas membership fixed. Join file year, CCN and both dates, require a one-to-one match and verify both revenue identities. This sensitivity allows report IDs to differ. The production join retains its original rules.

Of 61,603 eligible rows, 3,584 have differing IDs and 62 change on net revenue, expense or their difference. The release retains every changed row across 48 of 1,344 groups. Strictly opposite signs count as reversals. California FY2018 short-term is the only pooled reversal. The [CMS summary](https://data.cms.gov/sites/default/files/2026-09/e26efb20-0229-4b2a-861f-0552d9260bab/CostReport_2018_Final.csv) row 1,283 including header is report 683947. [FY2018 worksheets](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2018.ZIP) report 840084 is RPT row 6,083, G-3 numeric rows 19,667,257–259 and 19,667,268. Both cover July 2018 through June 2019.

The two statewide ratios are $772,675,640 / $99,887,672,305 and −$646,195,743 / $98,450,693,044. Subtract LAC+USC from each and the remaining 247 agree exactly. [County accounts, PDF p. 70](https://www.auditor.lacounty.gov/wp-content/uploads/2020/01/CAFR-FY-2018-2019.pdf#page=70) use thousands. Compare the LAC+USC column and separate patient service results, operating income, loss before contributions and transfers, and change in net position. Nothing here establishes a year-over-year loss.

## Reproduction

Run `python -B -m pipeline.investigations --verify` in the full project environment with DuckDB and pypdf. See [Phase 2 checks](runbook.md#patient-origins-and-downstream-use). The builder checks frozen inputs, the Atlas `8444ff6172dc2394` and national worksheet projection `4646dd7c92d5eb2a`. The Sacarny research extract retains Holy Family’s outpatient amount in report 788475, CSV row 169,288, and the earlier LAC+USC figures in report 683947, row 15,051. Its inclusion in a specific study remains unverified.

The 43 local source files total 412,835,009 bytes including two historical ZIPs and separate captures of interactive charts. The three pages and tracker load a shared 67,550-byte evidence file. No original downloads are needed in the browser. Preserve earlier captures, verify replacement hashes separately and run the module without `--verify` only when selecting a new local output. Keep the release ID, plan, tracker and field guide aligned. Publication remains a separate step.
