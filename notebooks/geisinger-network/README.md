# Can the right hospital numbers tell the wrong story?

**Present on Admission: Standard Error** · Austin P. Fenerty · December 20, 2026

Exploratory analysis of public records. The source inventory includes leads beyond the cases tested here. No relationship here establishes exposure to any particular vendor product or responsibility for a data issue.

**Follow the change in the story.** The [Holy Family investigation](../../site/holy-family.html#recovery) shows a six-hospital recovery that reverses when one hospital leaves both years. I traced [AtlantiCare’s short reporting year](atlanticare/README.md) into a published trend table. The publisher flags the 184-day period. I found no verified claim that annual revenue increased 109%. Keep it as a comparison case.

**Supporting check.** Geisinger’s hospital counts and dollars reproduce in all four years. One percentage fails. Its recovery holds with the same seven hospitals throughout. The calculations below preserve that result alongside the discrepancy.

[Two AtlantiCare campuses](atlanticare/beds.md) · [Geisinger contract labor follow-up](labor.md)

[Source inventory](sources.json) · [Calculations and row locators](replay.json) · [Offline replay](replay.py)

## 1. Control case · Which Geisinger did the summary count?

[Hospital Prism’s AI-generated brief](https://hospitalprism.com/systems/geisinger-health-part-of-risant-health/intel) prints annual income and margins under its recovery discussion, then net patient revenue and counts in its growth discussion. The page carries an FY2017 heading alongside later Medicare data. Treat the dates on the individual measures as controlling. No publication date was available in the captured brief.

I started from the [14 hospital links on the system page](https://hospitalprism.com/systems/geisinger-health-part-of-risant-health). Nine supplied financial records for at least one of the four years. The remaining five did not supply separate matching rows in the captured profiles. I matched all 32 provider-period rows to the project’s Medicare worksheets on CCN, start and end date. All 128 comparisons of revenue, expense, patient-service result and overall income agreed. These rows reconstruct the displayed totals. Each ownership claim needs separate evidence for the relevant dates.

| Year ended June 30 | Reports | Net patient revenue | Patient-service result | Published | Recomputed | Same seven every year |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2021 | 7 | $2,695,310,416 | $221,701,684 | 8.2% | 8.2% | 8.2% |
| 2022 | 8 | $2,924,864,192 | $71,768,836 | **3.0%** | **2.5%** | 2.9% |
| 2023 | 8 | $3,238,855,799 | $146,977,304 | 4.5% | 4.5% | 5.0% |
| 2024 | 9 | $3,901,434,133 | $488,942,760 | 12.5% | 12.5% | 13.1% |

I used summed G-3 line 5 divided by summed line 3. The FY2022 result is 2.45375%. Even allowing the full rounding intervals for $72 million and $2.92 billion gives roughly 2.444% to 2.487%. A displayed 3.0% needs at least 2.95% under ordinary rounding.

**Could it be a different group?** Five of 255 nonempty subsets round to 3.0%. None also matches both published dollar figures. Giving each of the eight hospitals equal weight yields a mean of −12.66% and a median of 1.35%. One plausible six-provider group excludes Muncy’s partial first period and the rehabilitation provider. It gives 3.044% but $88.12 million, incompatible with the reported $72 million. These alternatives cannot identify how the brief generated its number. The same seven providers throughout also show recovery from 2022 to 2024. The annual report text alone cannot establish the reason.

**Watch the dates.** Muncy 390337 enters February 24, 2022. Behavioral Health Center Northeast 394059 enters October 18, 2023. Both contribute partial periods on entry. The [Highmark venture ended in 2024](https://www.geisinger.org/about-geisinger/news-and-media/news-releases/2024/05/03/16/54/geisinger-and-highmark-health-conclude-five-year-joint-venture). [Risant closed its Geisinger transaction March 31](https://www.geisinger.org/about-geisinger/news-and-media/news-releases/2024/04/02/15/07/risant-health-completes-acquisition-of-geisinger). A year ending in June 2024 cannot represent a full year under that arrangement.

**A fair comparison.** The same publisher [flags St. Luke’s FY2023 anomaly](https://hospitalprism.com/systems/st-lukes-university-health-network/intel). Credit that warning. St. Luke’s Bethlehem (390049) and [Geisinger St. Luke’s in Orwigsburg](https://www.slhn.org/blog/2019/geisinger-st-lukes-hospital-opens) (390332) are different providers. [St. Luke’s 2019 financial statements, p. 27](https://www.slhn.org/-/media/sluhn/campuses/warren/pdf/financial-reporting/2019/FYE2019-StLukesHealthNetworkControlledEntitiesAuditedConsolidatedFinancialStatementsSupplementalInfo.ashx#page=27) disclosed a 50% equity interest in GSL Hospital at that time.

**Next test.** Preserve the 2022 discrepancy and the three matches. For the next independent check, choose UPMC because its Muncy hospital serves some of the same ZIPs as Geisinger Muncy. Record this choice before looking for a comparable UPMC brief. If no such brief or denominator exists, record that outcome. For each available FY2021–24 claim, check the provider count, net patient revenue and service result at displayed precision. Test the ratio of sums against the printed rate and repeat with a fixed roster. Use an explicit publisher definition if one is present. Score each claim as reproduced, inconsistent or unresolved. Keep a separate judgment about whether the overall trend survives.

## 2. Why did Hershey still appear eight years after the split?

The [2003 academic case study](https://pubmed.ncbi.nlm.nih.gov/14604867/) describes the 1997 clinical combination and subsequent unwind. [Geisinger Clinic’s filing for the year ending June 2008, PDF p. 59](https://990s.foundationcenter.org/990_pdf_archive/236/236291113/236291113_200806_990.pdf#page=59) still lists Hershey Medical Center, EIN 23-2891807.

The answer is on [one page of the old corporation’s 2007 filing](https://990s.foundationcenter.org/990_pdf_archive/232/232891807/232891807_200706_990.pdf#page=17). Statement 1 describes an affiliation. Statement 2 dates the clinical separation to July 1, 2000 and explains that this corporation continued solely for accounting. The [operating medical center’s separate return](https://projects.propublica.org/nonprofits/organizations/251854772/202501359349305820/full) identifies EIN 25-1854772. A name-based join can carry a hospital forward long after the relationship changed.

**Reader test.** Show the affiliate entry first. Ask what the organization operated in 2008. Reveal the second statement and identifiers before accepting any answer. This is a proposed comprehension test. I have no published AI error to attribute here.

## 3. Two departures at the same midnight

[Geisinger’s 2021 financial statements, PDF pp. 10–11](https://rochesterbeacon.com/wp-content/uploads/2023/02/GeisingerHealth_SACR-1.pdf#page=10) document two changes at the October 31 / November 1, 2020 boundary. The consequences are easy to misread in both directions.

**AtlantiCare.** [New Jersey’s October 2015 minutes, p. 5](https://nj.gov/njhcffa/meeting/minutes/pdf/2015_10_22.pdf#page=5) place affiliation on October 1, 2015. [AtlantiCare’s statements, PDF p. 10](https://www.atlanticare.org/sites/default/files/pdf/about-us/financial-reporting/2021/atlanticare-health-system-inc-and-affiliates-audited-financial-statements-2021.pdf#page=10) say Geisinger was sole corporate member through October 31, 2020. Independence took effect November 1. Some cooperation continued.

* Geisinger’s unaudited ten-month comparison reports $765.448 million of revenue less $763.891 million of expenses, or positive $1.557 million in operating income. Subtract $20.550 million from investing and financing, then $912.709 million of discontinued-operations loss. The total is negative $931.702 million. Calling that an operating loss would misstate the note.
* In a different scope, AtlantiCare Regional Medical Center, CCN 310064, shows $377,897,562 in net patient revenue in report 785252 and $789,082,951 in 820980. That looks like 108.81% growth. The first report covers 184 days and the next 365. Average revenue per calendar day was 5.26% higher. Seasonality and the 2020 pandemic remain. Neither figure measures the effect of independence.

**Holy Spirit.** [Penn State Health took over Holy Spirit](https://pennstatehealthnews.org/2020/10/holy-spirit-health-system-to-transfer-from-geisinger-to-penn-state-health-on-sunday-nov-1/) in Camp Hill at 12:01 a.m. November 1, 2020. Report 785142 for 390004 crosses the boundary with 123 days before and 242 days from the transfer. Show its $25.34 million patient-service result separately from $6.03 million before (750015) and −$5.86 million after (832874). Assigning the transition year to either side changes the comparison. Do not split dollars mechanically by days.

**The earlier sale that didn’t happen.** The [2019 Geisinger audit, PDF p. 15](https://uploads5.craft.co/uploads/craft/source/document/5993/73c125beef9967a6.pdf#page=15) documents an earlier plan to divest and the subsequent reversal of held-for-sale accounting. In [FY2017 Medicare data](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2017.ZIP), report 694947 ending June 2018, [Velarion’s displayed 91.8% margin](https://www.velarionrecords.com/hospital/390004) reproduces despite a $27.44 million overall loss.

G-2 line 39 removes $280,196,933 from operating expenses. Both it and G-3 line 24.08 carry a pending-sale label. The latter is −$303,855,000. Reclassifying only the first amount to expense, with an equal offset elsewhere, gives $304,643,933 of expenses, a −$6,232,198 service result and a −2.09% margin. Overall income is unchanged. See NMRC rows 8,454,604–610 and 8,454,630, ALPHA rows 1,768,695 and 1,768,705. [PHC4 pp. 26–27](https://www.phc4.org/wp-content/uploads/fin2018report_volumeone.pdf#page=26) still shows $426 million and −41.29%. The remaining gap needs an impairment and scope reconciliation. The scenario tests classification only.

## 4. Which neighbors draw patients from the same places?

This extends the [patient origins work](../../docs/origins.md). In the [2024 CMS Hospital Service Area file](https://data.cms.gov/sites/default/files/2025-07/8fca1932-adaa-411d-a912-78fb0854a286/Hospital_Service_Area_2024.csv), divide the disclosed discharge count for each ZIP by that provider’s total disclosed discharges. Sum the smaller share for each ZIP across the pair. Identical distributions score 100%, disjoint distributions 0%. This measures overlap in origins. It cannot tell us whether the same people used both hospitals, whether they had a choice, or what market share a system held.

| Pair | Both disclose / both list a ZIP | Overlap, disclosed only | Conservative limits with 1–10 hidden discharges |
| --- | ---: | ---: | ---: |
| Geisinger Community Medical Center / Regional Hospital of Scranton | 50 / 133 | 87.95% | 65.29–94.26% |
| Geisinger Wyoming Valley / Wilkes-Barre General | 34 / 110 | 80.97% | 63.97–88.65% |
| Geisinger Muncy / UPMC Muncy | 6 / 33 | 67.29% | 35.53–100% |
| Danville / Evangelical | 31 / 101 | 29.97% | 23.89–44.04% |
| Danville / UPMC Williamsport | 35 / 175 | 13.67% | 11.28–26.75% |
| Danville / Mount Nittany | 26 / 138 | 7.05% | 6.02–16.05% |
| Danville / Hershey | 26 / 276 | 4.88% | 4.71–23.41% |
| Danville / AtlantiCare Regional | 0 / 41 | 0.00% | 0.23–3.07% |

**What survives suppression?** Evangelical and Danville have more similar distributions than Hershey and Danville even under these conservative limits. All 31 ZIPs with visible counts at Evangelical have visible counts in Danville. In contrast, Danville and AtlantiCare share 41 listed ZIPs despite zero with disclosed counts on both sides. Do not equate suppression with an absent connection.

For each nonblank listed ZIP I bounded its share using the smallest possible count over the largest possible total, and conversely. I summed pairwise minima of each set of bounds and capped the upper bound at 100%. The limits need not be attainable or include the disclosure-only estimate, which drops all suppressed rows. No allocation to blank ZIPs, no inferred patient counts, no significance test. The 11 pairs in the replay were selected for relevance. The comparison is local to those pairs.

The [Justice Department](https://www.justice.gov/archives/opa/pr/justice-department-resolves-antitrust-case-against-leading-central-pennsylvania-health-care) described Evangelical and Geisinger as competitors and specified a 7.5% passive interest cap in a 2021 settlement. [WellSpan’s effective date was July 8, 2024](https://www.wellspan.org/articles/2024/07/web---evangelical-community-hospital-joins-wellspan). CCN 390013 report 824832 ends June 30 before that date. Report 841560 straddles it. The origin file covers calendar 2024 and cannot separate the periods. Similarly, [the Tenor transaction in 2026](https://www.nasdaq.com/press-release/community-health-systems-completes-divestiture-three-pennsylvania-hospitals-tenor) should not rewrite the 2024 Scranton and Wilkes-Barre ownership map.

## Reproduction and limits

From the project root run `python -B notebooks/geisinger-network/replay.py` in the project Python environment. It verifies the local captures and compares a fresh calculation to [replay.json](replay.json). The 42 public captures total 20,166,935 bytes under `data/raw/geisinger-network`. The inventory records their locations, dates, URLs and digests. The project’s national projection and locked CMS copies are separate dependencies. Some publisher links, including securities filings and newsroom notices, were reviewed online only. The replay verifies the specified dollar, date, identifier and source-text checks. Historical narrative and relationship categories still require human review.

The FY2022 discrepancy and exploratory leads remain outside the featured results.
