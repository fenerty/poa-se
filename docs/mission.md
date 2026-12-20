# The Price of Tax Exemption · Methods and recovery

This [local study](../site/mission.html) examines how nonprofit hospital organizations report community benefit. The comparison counts a qualifying filing once, regardless of how many campuses it lists. It cannot establish the value of a tax exemption, the benefit received by an individual patient or the amount spent at a specific campus.

## What entered this edition

- [NCCS efile_v3_1](https://nccs.urban.org/nccs/catalogs/catalog-efile-v3_1.html) supplies tax-year 2024 Schedule H extracts dated October 9, 2026. Part I contains 2,278 filings from 2,243 EINs. Part V contains 3,788 facility listings, keyed by filing object ID and table ID. One listing lacks a Part I record. The [source lock](../config/nonprofit.lock.json) also pins Lancaster’s public XML return and the November 12, 2026 CMS directory.
- The [Part VI extract](../config/narratives.lock.json) contains 32,532 supplemental records. Matching the reference heading to line 6 or an affiliated-system heading retained 1,924 responses across 1,741 filing IDs. Of these, 1,740 have Part I data. Previews show the first 20 words. Check the full answer before drawing conclusions, since an answer can deny an affiliation.
- Filing timestamps lag period ends by a median of 317 days across the 2,278 returns. The FY 2024 [CMS cost report file](../config/cms.lock.json) covers reporting periods **starting** October 1, 2023 through September 30, 2024. Of the Part V listings, 644 start later. These can contribute to filing-level analysis even though their periods cannot match this CMS edition.

## From facility to reporting entity

The [matcher](../pipeline/linkage.py) checks 6,109 cost reports and 5,435 CMS directory rows. It normalizes names, abbreviations and numbered streets, dropping trailing mailbox details. Candidates require the same state, a matching name or street, and either the same city or a matching five-digit ZIP. A conflicting populated city blocks automatic acceptance even with the same ZIP.

The original rule requires one unique report with matching normalized name, street and both fiscal dates. All 895 matches and their financial evidence are unchanged from release `86254ebb96738d22`. The [additional rules](../pipeline/enrich.py) preserve six-digit CCNs as text and both fiscal dates. They bring coverage to **1,392 of 3,788 listings (36.7%)**, up from 23.6%. The result reaches 1,356 distinct CCNs and 1,043 Part I filings. There are 1,780 listings for review and 616 without a qualifying candidate.

| Incremental evidence | Added listings |
| --- | ---: |
| Dated identity, matching report street, city and state, ZIP corroborated on report or dated source | 419 |
| Dated identity, same report name, street core, city, state and ZIP, limited postal variations | 68 |
| Dated primary enrollment at the site and qualifying NPPES alias with matching report location | 10 |

[Historical CMS directories](historical.md) and [PECOS enrollment](npi.md) must fall within a filing period. Match the full normalized name and physical street, city and state. In addition to the direct matcher’s abbreviations, normalize leading “The”, CNTR, REHAB, RT/RTE and split compass abbreviations. The second rule permits missing directions or suffixes, retaining the street number and core and rejecting contradictory directions or suffixes. Repeated observations of the same CCN collapse. Competing IDs, repeated same-period reports and competing new listings on a filing block promotion. The old direct method takes precedence. Two direct links with another dated candidate retain a visible warning.

Of 497 additions, 438 have a direct PECOS name and address match. The rest use the historical directories or the ten aliases. The NPPES snapshot supplies a matching name and location for 372 of the additions, including those ten. These overlaps cannot be added together. For the alias route require one dated CCN at the site, the same primary NPI, no sharing across CCNs, an active Type 2 legal name or DBA, and enumeration and name creation or legal record update by period end. Former names, additional NPIs, letters in specialty codes and address-only matches cannot qualify an alias. The later registry is evidence about a name. It cannot prove historical ownership.

The [alias audit](alias-audit.md) covers all eleven initial NPPES proposals. A [dated review](../config/link-reviews.json) holds Black Hills because ownership changed in November 2024. A conflicting CCN in the November 2026 hospital directory holds Graham Hospital. This later directory can block an addition but cannot qualify one. Of the 497 remaining, 274 agree there on unique identity, 173 on unique location and 50 are inconclusive. [Aspirus Medford](../site/mission.html?filing=OID-202631349349303833#facilities) is a worked alias. [Ocean University Medical Center](../site/mission.html?filing=OID-202523199349302402#facilities) matches 310052 while a rehabilitation listing at the same street remains outside that match.

### How much confidence does the extra evidence buy?

The [December 2024 QIES check](qies.md) runs **after** the decisions and cannot promote or remove a link. Require the same in-period CCN, state and city, plus a matching normalized name or street. Missing and out-of-period records stay in the denominator.

| Scope | Both | Street only | Name only | Unconfirmed | Agreement |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 649 | 165 | 61 | 20 | 875 / 895 (97.8%) |
| Added | 307 | 162 | 12 | 16 | 481 / 497 (96.8%) |

The new links depend more heavily on street agreement. CMS files can share upstream data. Agreement cannot establish an error rate or prove unchanged precision. The [16 exceptions](../site/mission.html?status=exceptions#facilities) include alternate campus addresses and one absent provider. The comparison can require the separate check, use the original method alone or show all accepted links. Review the actual records before interpreting individual facilities.

Of the 644 late starts, 355 have a dated candidate identity and **278** also have one same-CCN raw [FY 2025 HCRIS report](provisional.md) with identical dates, street, city and state. Inspect [MaineHealth](../site/mission.html?filing=OID-202632259349301503#facilities). All remain outside the financial match rate, system joins and hospital comparison. The provisional report status and original RPT and S-2 ALPHA row numbers stay with each preview.

The [system lookup](../config/systems.lock.json) uses a pinned [HospitalRanker extract](https://github.com/ChristopherCaldas/HospitalRanker/blob/ca6c84ce44147a6d5d99128a7bfcbaf6d503a9c5/README.md) of the [2023 AHRQ linkage file](https://www.ahrq.gov/chsp/data-resources/compendium-2023.html). AHRQ returned HTTP 403, preventing direct byte verification. The extract omits hospital names and 124 listings without CCNs. Of 6,676 CCNs, 4,184 have system IDs. The matched subset connects 840 filings to 311 systems. Treat these as dated affiliations. Missing IDs cannot establish independence, and an affiliation cannot establish legal control or consolidated financial scope.

## National comparison

The [SQL rules](../warehouse/mission.sql) group Form 990 returns by EIN and both dates. A sole amendment resolves 20 duplicate groups. The study excludes all six versions in two unresolved groups. Eligible returns cover 365 or 366 days, have at least one Part V listing and carry neither a partial nor a group flag. Gross expense less explicit offsetting revenue must equal positive net community benefit exactly. Both components must be present, nonnegative and together no greater than net. Missing amounts stay unknown.

| Filing cohort | Returns | Net community benefit | Financial assistance | Unreimbursed Medicaid |
| --- | ---: | ---: | ---: | ---: |
| All qualifying | 1,333 | $77,413,234,129 | $11,988,922,874 (15.49%) | $34,266,180,651 (44.26%) |
| Exactly one Part V listing | 1,102 | $44,789,213,696 | $5,691,158,295 (12.71%) | $19,543,338,969 (43.63%) |

Shares divide summed category dollars by summed net benefit. Larger filers carry more weight. The exact reconciliation rule alone flags 580 returns. Selection can affect the result. Only 629 qualifying filings have a matched CCN, so requiring CMS linkage would change the population. A single listing can still represent multiple operations.

For the separate hospital comparison, 515 qualifying single listings have one matched CCN. Require uniqueness across **all** qualifying listings, an eligible report and a reported expense share. For example, CCN 171345 appears in both a single-listing and a multi-listing return. Neither contributes that report to the hospital comparison. The remaining 480 observations contribute equally to the medians. The original-link subset has 324 observations and the subset corroborated by QIES has 471. Overall net income separates 131 losses from 349 nonnegative results. Patient service income instead gives 281 losses and 199 nonnegative results. These samples describe different groups. The comparison does not establish the effect of a surplus.

## Executive compensation across filings

The [national pay study](pay.md) reconciles CEO roles for 909 filings. The comparable sample includes 563 observations with a median of $1,110,967. Removing all observations with recurring names leaves 364 with a median of $791,213.50. The [browser](../site/mission.html#pay) shows the separate one-listing sample, the reported source of pay and the effect of these choices. No CCN is required. An executive can be reported by several filers.

Among the 563, the median share of net community benefit reported as financial assistance was 8.2% at or below the lower compensation quartile (141), 10.5% between cutoffs (281) and 9.9% at or above the upper quartile (141). Quartile ties stay together. Each filing carries equal weight. The pattern is descriptive and cannot show that compensation determines spending. The detailed compensation checks include ten original XML returns outside Lancaster.

## Lancaster evidence trail

[The public return](https://projects.propublica.org/nonprofits/organizations/231365353/202601349349309360/full) for EIN 23-1365353 covers July 1, 2024 through June 30, 2025. Its timestamp is May 14, 2026, a 318-day lag. The XML (full project, `data/raw/nonprofit/lancaster.xml`) reconciles to Part I record 338 and Part V records 509–510. The return reports $224,068,467 gross less $107,759,959 offsets, leaving **$116,308,508 net**, including $10,950,778 in financial assistance and $79,230,486 in unreimbursed Medicaid.

Lancaster General’s 555 North Duke Street listing uses ZIP 17602. [CCN 390100](../site/index.html?year=2024&state=PA&q=390100#hospitals) uses 17604-3555. City, state, name, street and dates agree. Women and Babies Hospital remains unmatched. The return covers both listings. Keep its $186,284,140 surplus separate from report 824149’s $26,754,365 net income. Schedule H Part VI line 6 identifies Lancaster General Health as parent and names the University of Pennsylvania Health System affiliation. Schedule R corroborates the parent EIN.

The CEO LG Health role reconciles across [Part VII and Schedule J](https://www.irs.gov/charities-non-profits/exempt-organizations-annual-reporting-requirements-compensation-calendar-year-reporting-required) for calendar 2024. The filer reports $0, related organizations $1,153,506 and other compensation $134,777, totaling $1,288,283. Count it once. [Part IX line 5](https://www.irs.gov/charities-non-profits/exempt-organizations-annual-reporting-requirements-form-990-part-viii-ix-and-schedule-d-financial-information) reports $8,423,090 across a broader group for the fiscal year.

## Verify and recover

From the project root with the pinned DuckDB environment, verify offline.

```sh
python pipeline/build.py --check
python pipeline/nonprofit.py --verify
python pipeline/narratives.py --verify
python pipeline/systems.py --verify
python pipeline/historical.py --verify
python pipeline/npi.py --verify
python pipeline/qies.py --verify
python pipeline/provisional.py --verify
python pipeline/pay.py --verify
python pipeline/mission.py --check
python tests/audit_links.py
python -m unittest discover -s tests
python tests/audit_mission.py
node tests/check-mission.cjs
```

The [independent audit](../tests/audit_mission.py) checks both source hashes, record counts and all eight comparison values. Use `--compute-only` before building. The [selected data](../site/mission-data.js) carries the release ID. Its matching `data/mission/<id>/manifest.json` records source versions, financial release, model hashes, engine and six outputs. The [independent linkage check](../tests/audit_links.py) requires the retained baseline browser file from release `86254ebb96738d22`. It rechecks source records, all direct links, eligibility, QIES counts, provisional cells, compensation and paired cohorts. Use `python pipeline/npi.py --replay` to rescan the original compressed archive.

For missing files, first restore the [financial release](runbook.md). Then run the following commands and repeat the offline checks.

```sh
python pipeline/nonprofit.py
python pipeline/narratives.py --fetch
python pipeline/systems.py --fetch
python pipeline/historical.py --fetch
python pipeline/npi.py --fetch
python pipeline/qies.py --fetch
python pipeline/provisional.py --fetch
python pipeline/pay.py --fetch
python pipeline/mission.py
```

The builder verifies the DuckDB database, four Parquet exports and browser payload against the manifest before selecting the local release. On a hash failure, preserve the prior bundle and restore known-good bytes or rebuild in a clean copy with matching locks, code and financial release. Avoid editing reported totals or hashes to force a pass.
