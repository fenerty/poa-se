# Did Geisinger spend more on contract labor?

[Present on Admission: Standard Error](../site/labor.html) · Austin P. Fenerty · Local investigation 28c72db1546072e8 · December 20, 2026

Reported direct patient care contract costs fell by $124,173,698 across the same six Medicare providers from FY2022 to FY2024. The benefits line rose by $58,085,779. A financial series can be accurate to the dollar and still answer a different question.

## Read the measure first

Hospital Prism, operated by LookDeep Health, identifies its system summaries as AI-generated and documents the source of its financial fields. Its [Geisinger summary](https://hospitalprism.com/systems/geisinger-health-part-of-risant-health/intel) and [dictionary](https://hospitalprism.com/data#hcris) make the analysis traceable. The dictionary maps `total_contract_labor` to S-3 Part IV line 24. The mismatch is present in structured profile data. Nothing here identifies who implemented that mapping, whether an upstream source supplied it, or what a model saw. The two Medicare fields have distinct definitions. Neither needs to be a bad filing for the interpretation to fail.

Use [CMS form pages 12–13](https://www.cms.gov/files/document/r17p240f.pdf#page=12), [the earlier instructions, §4005.5](https://www.cms.gov/files/document/r17p240i.pdf#page=93) and [the later instructions, §4005.5](https://www.cms.gov/files/document/r23p240i.pdf#page=102). On Form CMS-2552-10 these are separate questions.

| Measure | Worksheet, line, column | What it captures |
|---|---|---|
| Core wage-related costs | S300004, 02400, 00100 | Employee benefit costs on the core list, including retirement and insurance. This is a defined subset of benefits. |
| Direct patient care contract labor | S300005, 00100, 00100 | Reported dollars for the full hospital reporting complex. The next column is benefits. The next line has a different scope. |
| Contract labor for wage reporting | S300002, 01100, 00200 | Separate check using the salary column on the direct patient care contract line. Differences from Part V can reflect scope or reporting. |
| Net patient revenue | G300000, 00300, 00100 | Used to confirm profile joins and calculate shares. |

Neither labor measure covers every outside vendor, identifies every staffing agency or separates travel nurses. Contract dollars alone cannot tell us whether hiring policy, rates, volume or another factor changed. Even two contract measures sometimes disagree. Compare their direction separately.

## Reconstruct the public figures

The system roster lists 14 locations. The archived profile payloads identify nine reporting providers in the window. Eight have a 2022 record and nine have a 2024 record. For each exact fiscal period, match the Medicare provider number, both dates and net patient revenue. Never add a hospital and a second copy of the same filing for another campus.

| Group | June 2022 | June 2024 |
|---|---:|---:|
| All available profile benefits, seven amounts each | $236,900,499 | $298,324,203 |
| All available net patient revenue, eight then nine amounts | $2,924,864,192 | $3,901,434,133 |
| Benefits, same six | $234,946,061 | $293,031,840 |
| Direct care contract dollars, same six | $163,358,564 | $39,184,866 |
| Net patient revenue, same six | $2,872,510,866 | $3,775,852,577 |
| Part II contract dollars, same six | $166,079,086 | $39,184,108 |

The published labor amounts round to $237M and $298M. The second year's $298,324,203 divided by $3,901,434,133 rounds to 7.6%. For the fixed six, direct care contract dollars account for 5.69% then 1.04% of their own revenue. Applying that share to the entire system would mix populations.

Use 390001, 390003, 390006, 390048, 390270 and 393047. Each had July–June reports with both amounts present in both years. Five contract amounts fell. Rehabilitation provider 393047 rose $154,134. Danville, Wyoming Valley and Community Medical Center account for $113,180,916 of the $124,173,698 net decline. Part II amounts differ from Part V in six of twelve reports but the aggregate declines 76.4%. The 2021 and 2023 rows provide context for the 2022 high point.

Muncy (390337) began February 24, 2022 and lacks a 2024 Part V amount. Jersey Shore (391300) lacks both amounts. Northeast behavioral health (394059) first appears here in a short report ending June 2024 with neither amount. Blank values never count as observed zeros. For Danville open [report 825435](../site/profile.html?ccn=390006&report=825435#profileDetail), then use the [article's tables](../site/labor.html#trace) for the raw S-3 row numbers. The shared report viewer shows finances and dates.

## National sensitivity

Use the six pinned [CMS archives](../config/worksheet.lock.json) labeled 2019–24 by report start. Work by end year, including providers outside the acute hospital dashboard. Take the union of CCNs with a report ending in 2022 or 2024. Apply exclusions in order.

| Step | Providers |
|---|---:|
| Union | 6,211 |
| Missing year or multiple reports in either year | −460 |
| Outside 365–366 days or different start or end month and day | −345 |
| At least one missing dollar amount | −3,011 |
| Eligible | 2,395 |
| Benefits up and direct care contracts down | 1,390 |
| Benefits down and direct care contracts up | 170 |
| Both moved in the same direction | 826 |
| At least one unchanged | 9 |

This is a deterministic sensitivity analysis. Each provider counts once regardless of size. A change of any nonzero magnitude counts. The 1,560 reversals describe different measures on the same reports. They do not count erroneous filings, published errors or coverage in any third-party product. A stable provider number cannot guarantee unchanged operations.

## Citation search

On December 20, 2026 I checked indexed articles, research papers, technical notes and public reports. I looked for the domain and brief URLs outside the publisher, Geisinger's rounded pair, exact totals, 7.6% share, the field name, S300004 / 02400, Part IV line 24 plus staffing terms, and the other eight systems’ figures. I also followed references to Medicare contract labor in independent coverage without requiring a citation to the AI summary. A positive result requires a documented field choice, attribution of a relevant number, code or a reproducible result distinguishing the suspect measure from plausible alternatives. Shared subject matter or the same vendor alone is insufficient.

### A published comparison we could test

[Becker’s Hospital Review, January 11, 2023](https://www.beckershospitalreview.com/finance/20-hospitals-with-highest-contract-labor-expenses/) reports a Definitive Healthcare ranking using data accessed in November 2022. This tests an independent use of Medicare data. It predates the brief. The article separately cautions about staffing provided by Permanente Medical Groups. The exercise checks the 20 reported figures, without reranking the entire market.

I recorded each printed amount, precision and rank from the public article and mapped the named hospitals to CCNs. Original HTML could not be archived locally. The source receipt covers that manual transcription and analyst mapping. The [browser comparison](../site/labor.html#reuse) retains named Medicare records and the linked [earlier and later editions](../site/tracker.html#labor). To reproduce, match one report per provider ending in 2021. Check exact fiscal dates across editions before rounding each amount independently to the displayed precision, including whole millions at ranks 11–13. Neither edition is a November 2022 snapshot.

| Comparison | [February 2023 NBER mirror](https://www.nber.org/research/data/hcris-hosp) | October 2026 CMS files |
|---|---:|---:|
| Part II line 11, column 2 | 18 | 5 |
| Part V line 1, column 1 | 10 | 6 |
| Either contract measure | 19 | 8 |
| Both contract measures | 9 | 3 |
| Core benefits | 0 | 0 |

The union of matches checks agreement across two possible definitions. In the archive, Bellevue matches Part V alone. Saint Vincent’s report ending January 31, 2021 matches neither. The next report (721980, February 2021 through January 2022) has $129,965,182 on Part II, which rounds to the published $130M. This adjacent-period check stays outside the 19. The result does not establish the vendor’s exact methodology. Missing agreement with a later edition alone gives no basis to call the article wrong.

### Other leads and exclusions

- [Geisinger’s disclosure, p. 2](https://emma.msrb.org/P21808534.pdf#page=2) and [Becker’s March 2024 report](https://www.beckershospitalreview.com/finance/kaiser-target-geisinger-posts-366-6m-net-income-in-2023/) concern monthly contract hours and rates. [The sponsored webinar recap](https://www.beckershospitalreview.com/hospital-management-administration/reducing-the-need-for-contingent-labor-by-leveraging-technology-geisingers-playbook-for-transforming-the-workforce/) uses a different program window.
- [When Agency Fails](https://pmc.ncbi.nlm.nih.gov/articles/PMC11129761/) cites Definitive Healthcare. The ratio alone cannot identify the source cell. [Cost Report Insights](https://costreportinsights.com/the-cost-of-care-examining-labor-costs/) explicitly uses Parts II and III for a labor share.
- I found no verified independent use of the benefits mapping. Private, unindexed, unattributed or superseded analyses remain possible. External links in this search log are reading references unless individually registered. No outreach.

## Coverage of the source field

The [profile audit](../site/labor.html#audit) covers a purposive sample. It starts with 14 Geisinger, six Wisconsin and two AtlantiCare profiles already selected for other investigations. I added North Oaks, Yampa Valley, Franklin, Anderson and Fountain Valley for specific mapping and period checks. Seven pages returned no financial series. The other 20 produced 89 unique dated records ending 2020–24, with seven blank profile fields. All 82 amounts from 17 providers equal benefits. Sixty also have a direct care contract value and none agree with that value. The other 22 have no Part V amount. These are embedded public page data, so the test does not establish what appears in every interface.

I selected nine system summaries with a numeric FY2024 claim across several regions. The sitemap listed 139 system intelligence URLs, including possible repetitions. I did not crawl those pages or treat them as independent observations. The [reviewed mapping](../config/labor.lock.json) retains ordered roster slugs, assigned CCNs, exclusion reasons, printed amounts and comments. Check each CCN against the ALPHA name on S-2 Part I line 3. Current rosters are reconstruction aids. They do not establish control at the historical date.

- Geisinger and Froedtert ThedaCare match all selected reporting profiles. The other six FY2024 matches are roster-based approximations. A rounded match provides weaker evidence than a dollar-for-dollar observation.
- North Oaks has one provider with both amounts. Health First has four. Beacon’s reconstruction includes five Michigan providers. MaineHealth’s benefits match but revenue differs. St. Luke’s matches the brief’s Medicare revenue before including Anderson, which had no captured financial series.
- UCHealth’s 2020 and 2024 benefits totals differ by $90,166,078. Both include short reports. The [management discussion, PDF pp. 9–10](https://s3.us-east-2.amazonaws.com/lg.colorado.gov/published_audits/2024/5050.00%20University%20of%20Colorado%20Health.pdf#page=9) supplies separate consolidated context, read directly. The 2023 June Yampa report leaves a mismatch. Substituting its short September filing would reproduce the rounded amount. No inference about savings follows.
- UCI Health remains unresolved. Keep the March 26 filings for four acquired providers separate from the June 30 reports. The March scenario follows the captured Fountain Valley period. A different combination cannot be justified by matching a desired number.

## Reproduction

From the full project run `python -B -m pipeline.labor --verify` after the [offline review](runbook.md#patient-origins-and-downstream-use). The [builder](../pipeline/labor.py) verifies 49 locked records, six CMS ZIPs and two [NBER mirrors](../config/revisions.lock.json). It parses data without executing publisher scripts. RPT establishes identity and dates, ALPHA gives names and NMRC gives dollar cells. All row numbers start at one. The older report IDs stay with their original archives. A manual observation can be checked at the publisher link. A hash alone cannot establish its meaning.

Use `--build` only to select a reviewed change, then verify again. The [tests](../tests/test_labor.py) check amounts, selection and sensitivity counts. The [compact evidence](../site/labor-data.js) includes selected rows with edition locators. Original downloads stay in the full project. This local edition does not change the hosted website or activate collection.
