# Which financial signals persist across CMS releases?

[Compare the two editions](../site/editions.html?report=783847) · [Inspect the campus figures](../site/campus.html?report=783847) · [Source register](../site/tracker.html#persistence)

Of **106 matched reports** that shared four financial totals with another Medicare provider number in the February 2023 archive, **100 still shared the same amounts with the same peers** in the October 2026 CMS release. Thirty-one of the 100 had new report numbers. The other six records belong to Farmington and Bonne Terre, Missouri, across three fiscal years.

## What happened at Parkland?

In each calendar year from 2019 through 2021, the archive shows identical gross patient revenue, net patient revenue, operating expense and overall income under provider numbers 260163 and 261315. The later CMS edition still shows the same gross and net patient revenue at both campuses. The expense and income changed at Bonne Terre alone. Farmington’s eight tracked G-3 amounts stayed fixed.

| Bonne Terre period | Earlier → later ID | Earlier expense | Later expense | Earlier income | Later income |
| --- | --- | ---: | ---: | ---: | ---: |
| [2019](../site/editions.html?report=761681) | 671874 → 761681 | $96,043,985 | $97,587,643 | −$3,402,791 | −$4,946,449 |
| [2020](../site/editions.html?report=775083) | 715457 → 775083 | $97,676,559 | $98,923,282 | $4,479,776 | $3,233,053 |
| [2021](../site/editions.html?report=783847) | 720670 → 783847 | $109,533,379 | $110,585,390 | $8,534,015 | $7,482,004 |

In 2021, the $1,052,011 additional expense is exactly the decline in overall income. Both reports cover January 1 to December 31, 2021. These are two observations of a single fiscal period. The difference says nothing about growth between 2021 and 2022. A change at one campus can remove a match at a peer whose own figures stayed unchanged. These worksheets alone cannot explain how the system allocated its costs.

## Who can be compared?

Use the [NBER February 2023 mirror](https://www.nber.org/research/data/hcris-hosp) of CMS Form 2552-10 and the [current CMS hospital worksheets](https://www.cms.gov/data-research/statistics-trends-and-reports/cost-reports/hospital-2552-2010-form) pinned to the October 2026 release. The archive’s precise cutoff is unknown. The publication date, processing date and fiscal dates describe different events. The [revision analysis](revisions.md) links six-character provider number and both exact fiscal dates. A report number or status may change. Ambiguous matches stop this analysis for review. These editions have none.

| Fiscal files | Earlier | Later | Paired | Later only | Earlier only | IDs changed | G-3 changed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **2011–21** | **67,219** | **67,925** | **67,210** | **715** | **9** | **28,260** | **418** |
| 2011–20 | 61,853 | 61,867 | 61,848 | 19 | 5 | 23,201 | 226 |
| 2021 | 5,366 | 6,058 | 5,362 | 696 | 4 | 5,059 | 192 |
| 2022, sparse | 57 | 6,069 | 57 | 6,012 | 0 | 45 | 1 |

The comparison includes all available hospital types and report durations. G-3 changed means that any of lines 1–5, 25, 28 or 29 in column 1 differs, including missingness. A changed filing can preserve its flags. An identical filing can lose a peer. Missing reports can reflect coverage or period changes. The archive has no FY2023–24 files. The [Eastern Maine case](../site/editions.html?report=800403) has no earlier pair, so its persistence is unknown.

## Check each rule on its own denominator

Replay the [national rules](national.md) against each edition’s full population before comparing matched periods. An earlier signal persists if the **same rule** fires in the later version. A switch to an unrelated signal never qualifies. Of 799 paired reports flagged earlier, 790 retain a signal in common and 787 retain their entire flag set unchanged. The later files flag 793 paired reports. There are 802 distinct paired reports with at least one signal in either edition. Reports can meet several checks.

| FY2011–21 check | Tested in both | Earlier flags | Later flags | Both flagged | Ended | New | Other side untestable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Subtotal repeated | 31,132 | 1 | 1 | 1 | 0 | 0 | 0 |
| Revenue equals operating expense | 63,682 | 2 | 2 | 2 | 0 | 0 | 0 |
| Revenue equals other expense | 20,993 | 6 | 6 | 6 | 0 | 0 | 0 |
| Equal revenue entries | 30,712 | 4 | 4 | 4 | 0 | 0 | 0 |
| Material identity discrepancy | 66,362 | 0 | 0 | 0 | 0 | 0 | 0 |
| Same figures across providers | 64,143 | 106 | 100 | 100 | 6 | 0 | 0 |
| Gross and net repeat the preceding year | 53,372 | 118 | 116 | 115 | 3 | 1 | 0 |
| Concentrated line 27 revenue | 31,120 | 574 | 576 | 574 | 0 | 0 | 2 |
| Blank allowances with high margin | 56,937 | 39 | 36 | 36 | 3 | 0 | 0 |

Earlier and later counts include all paired reports flagged on that side. Ended and new require a completed test on both sides. The two later concentration signals for provider 673058 in [2020](../site/editions.html?report=763567) and [2021](../site/editions.html?report=787681) lack testable earlier inputs. At least one complete identity is enough to run the material discrepancy check. Component coverage can still differ. In the payload, `old_unavailable` counts earlier positives with no later test, and `current_unavailable` counts later positives with no earlier test.

- **Focused matches.** All 13 paired reports meeting a focused rule still trigger that rule at the same first reported dollar amount. Three report IDs changed. For [Loma Linda](../site/editions.html?report=742827), earlier report 621835 and later report 742827 share the $3,678,276,556 inpatient repeat. Persistence alone cannot show whether a figure is appropriate.
- **Shared totals.** The rule requires different provider numbers, both fiscal dates and four identical values. Gross, net and expense must each exceed $1 million. Overall income must be present. Grouping the 106 earlier matched reports by dates and these totals gives 49 sets, including 44 pairs, two triples and three groups of four. The 100 retained reports form 46 sets. Repeating a result across provider numbers does not establish how much belongs to each campus.
- **Consecutive years.** The revenue rule compares two adjacent, unique full periods **within** each edition, then compares the flag for the ending period **between** editions. The separate 30-point annual movement test requires the historical annual summary and continuity cohort. The NBER mirror does not supply that cohort. The release excludes this tenth rule from both sides.
- **Allowances.** Three earlier flags end, all in FY2021. [South Nassau](../site/editions.html?report=813015) goes from a blank cell to $3,028,142,348 of allowances for the same period. This example informed the exploratory rule. Its appearance here is not an independent validation.
- **Earlier years only.** Through FY2020, 736 of 740 earlier flagged reports retain at least one signal and 97 of 101 cross-provider matches persist. In FY2021 alone the corresponding counts are 54 of 59 and three of five. The sparse 2022 pairs contain no positive signals among the nine rules. Most of that year remains unassessed.

## Reproduce the release

The [builder](../pipeline/persistence.py) uses the selected national evidence CSV, [frozen revision pairs](../config/revisions.lock.json), and a compressed projection of all 67,276 earlier reports. The fast check verifies the decoded CSV fingerprint, source code, selected edition and input digests before reproducing the versioned outputs. The deep check streams the numeric members from twelve locked ZIPs, verifies every archived G-3 value and source row against the earlier projection, and recomputes the nine checks. The earlier numeric projection has no text labels. It retains cell locators and the first positive evidence for each rule.

```sh
python -B pipeline/persistence.py --check
python -B pipeline/persistence.py --check --deep
python -B -m unittest discover -s tests -p test_persistence.py
```

Run from the full project with its pinned DuckDB. To rebuild, run `python -B pipeline/persistence.py` without the check flag. It recreates a missing projection from the retained ZIPs. Optionally pass `--archive-root` pointing to a read-only copy of the project containing those archives at the same relative paths. The checks make no publisher requests. A new edition requires a separate reviewed projection, source fingerprint and updated expectations.

The release lives under `data/persistence/<id>/`. Its manifest identifies the source digests, code, counts and product hashes. The browser reads `site/persistence-data.js`. The [signal CSV](../data/persistence/2f179be5043e503c/persistence.csv) contains the 802 flagged pairs plus five unpaired latest reports through FY2021 and 70 from FY2022. It excludes periods with no positive signal. Use the full denominators above for rates. Keep provider and report IDs as text and treat blank amounts as missing. Columns prefixed `old_` refer to the earlier edition. Peer lists exclude the row’s own provider. Each evidence field contains JSON with worksheet positions. The browser shows 29 examples covering all 15 changes in paired signal sets, 13 paired focused matches and the unpaired Maine case.

The [independent checks](../tests/test_persistence.py) rebuild paired periods from the two source projections, enumerate shared financial sets from the underlying totals, recount each rule on both editions and check the published examples, denominators and hashes.
