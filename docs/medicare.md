# Why do two Medicare files disagree on wages?

Austin P. Fenerty · Present on Admission: Standard Error · December 20, 2026

[Engineering Observatory](../site/observatory.html) · [Test the join](../site/observatory.html#join) · [Source receipts](../site/tracker.html#medicare) · [Warehouse manifest](../site/medicare-release.js) · [Tests](../tests/test_medicare.py)

The [lineage explorer](../site/observatory.html#lineage) starts at the University of Washington. Select any of the 119 discrepancies. Follow cost report editions and wage releases separately to the provider and fiscal period match. Inspect the original record locators, the Python or SQL behind each step and the validation totals. Export the selected period and source references as JSON. The browser reconciles the selected line effects in cents. [Full build instructions](reconciliation.md) cover the offline replay.

The [revision test](../site/observatory.html#refresh) compares 6,079 paired reports. A change of report ID or processing date detected all 1,525 observed line 5 cost changes in this pair of archives. Each also flagged 1,934 unchanged amounts. The missing-value group stays separate. This experiment cannot guarantee future update behavior.

## What does a filing count miss?

**Both joins count 6,109 distinct Medicare filings. Only one preserves their $113.43 billion in reported wage-related costs.** This is a deliberate engineering test. The repeated dollars demonstrate what an incorrect join would do. They provide no evidence that a publication or Medicare used that join.

## Follow one provider

[Geisinger Medical Center](../site/observatory.html?ccn=390006#trace) has a single report here for July 1, 2023 through June 30, 2024. The October 2026 archive identifies it as 825435. The corrected FY2027 wage file at row 2,162 agrees on both S-3 Part III amounts. Line 5 is $188,990,095 and line 6 is $709,747,358.

In the December 5, 2024 hospital enrollment snapshot, enrollment record 321 links CCN 390006 to primary NPI 1528197720. The additional file adds 23 NPIs at records 156–178. Record 162 links NPI 1144301102. That number is also the primary NPI for 39S006 and 39S006A at enrollment records 5,375 and 7,686. Preserve the suffixes. These identifiers cannot establish whether two legal entities or two physical hospitals are involved.

A left join on CCN to one row per distinct NPI turns this one $188,990,095 filing into 24 rows carrying $4,535,762,280. Keep each filing once. Attach the enrollment count and the identifier evidence separately. Retain filings with no enrollment match.

| FY2023 archive, October 2026 edition | One row per filing | Deliberately repeated per linked NPI |
| --- | ---: | ---: |
| Distinct filings | 6,109 | 6,109 |
| Rows | 6,109 | 8,554 |
| Recorded line 5 dollars | $113,427,666,637 | $244,883,392,361 |

The [provider checks](../pipeline/medicare_identity.py) keep each filing at its original scope. Of 875 reports linked to multiple NPIs, 582 contain a line 5 amount. The browser simulation uses the number of distinct NPIs per CCN. The [independent join test](../tests/test_medicare.py) reads the enrollment and additional-NPI files and performs the unsafe join directly. Both versions must agree. Missing amounts remain absent. The sums cover available worksheet cells and include partial periods.

## Which hospital records can we connect?

- The 6,109 reports cover 6,046 distinct CCNs. The [enrollment snapshot](npi.md) covers 5,912 reports. Location state agrees for 5,911. Of 542 reports with at least one NPI shared across enrollment CCNs, 16 link to another CCN also present in this edition of the FY2023 archive. A shared NPI is a reason to inspect the relationship.
- Compare the [corrected wage file](../config/wage.lock.json) to the archive by CCN and both fiscal dates. Of 3,007 numeric wage rows, 3,005 link uniquely. Both amounts agree for 2,887 and at least one differs for 118. The files can share an upstream source. A mismatch can reflect a contractor adjustment. The two numeric rows without an exact match are 050757 at row 423 and 390081 at row 2,196. Both span calendar 2023. Keep 27 alphanumeric wage identifiers separate. Among the matched reports, 29 carry a multiple-campus flag.
- From the filing side, 26 reports have a CCN in the wage file but different dates. Another 3,078 lack a corresponding numeric wage identifier. These counts refer to reports and cannot be added to the unmatched wage-row count. Keep amounts from a different period out of the comparison.
- The [ownership history](ownership.md) supplies dated buyer and seller events. There are 37 reports with an event in the period and 96 with an event between period end and the enrollment snapshot. The groups can overlap. An event flags a possible change in scope. No ownership or NPI assignment is carried backward by assumption.
- State custody of [Dempsey’s hospital original](dempsey.md) corroborates the earlier version at PDF page 18. The hospital supplied those dollars. Connecticut’s copy does not independently validate their allowability.

## Which updates would a status check miss?

A Medicare archive year identifies when the reporting period began. Compare the [April 15, 2025 archive preserved by the Internet Archive](../config/connecticut.lock.json) with the [October 5, 2026 CMS edition](../config/worksheet.lock.json) for FY2023. These dates are file modification dates. Both archives were retrieved in December 2026. They do not identify an exact revision date.

| Full inventory | Earlier | Later |
| --- | ---: | ---: |
| Reports | 6,083 | 6,109 |
| Only in this edition by exact CCN and dates | 4 | 30 |
| Recorded Part III line 5 amounts | 3,582 | 3,590 |
| Dollars before and after pairing | $128,235,772,860 | $113,427,666,637 |

The [full outer comparison](../warehouse/wage_comparison.sql) retains 6,079 unique pairs and all 34 one-sided periods. A tied key leaves every candidate separate. There were no ties here. Of 941 pairs with a new report ID and unchanged status and receipt date, 939 have line 5 on both sides. The amount changed for 459. **220 changed by at least $1 million in either direction.** The other 480 comparable pairs had identical amounts. Report IDs stayed identical for another 931 pairs. No further million-dollar changes were found there.

Dempsey's reports 793196 and 830234 both carry status 1 and receipt date November 25, 2024. The report rows are 4,531 and 4,007. Numeric rows 14,382,584 and 12,473,181 show $91,915,407 and $129,215,573. The application compares Part III line 5 column 4. The $29,630,474 change in Part IV line 4 is a component and must never be added to the $37,300,166 line 5 difference. See [the downstream calculation](connecticut.md).

## Warehouse contract

Local release `abe1c2248db71041` uses DuckDB and six immutable Parquet tables. The 15 archives total 2,071,379,136 bytes, all reused. The tables take 12,208,382 bytes. The two generated site data files add 2,139,921 bytes. Only the Observatory loads the large comparison file. No scheduled collector or hosted service is required.

| Table | Grain and checks |
| --- | --- |
| editions | 15 source editions with URL, original digest, member names, source modification, capture, extract digest and counts. |
| filings | 92,299 records keyed by edition and report. Original CCN, exact dates, receipt, status and one-based RPT row. National names and states require an exact header match. |
| worksheet_cells | 967,098 selected S-3 cells keyed by edition, report, part, line and column. Preserve the one-based NMRC row, signed dollar value and explicit zero. The pinned extract covers selected parts II–V. Stored line 500 denotes 5.00. |
| wage_reports | One row per filing, including those with no selected cells. Preserve line 5, line 6 and qualified pension values with their individual locators. |
| wage_comparisons | 6,113 provider-period rows in this paired archive. Keep both report keys, presence, identity changes and signed amount differences. |
| identity_checks | One record per later FY2023 filing. Preserve candidate rows, enrollment identifiers, shared links, ownership evidence and match categories. |

The [builder](../pipeline/medicare.py) re-reads all 15 report members, validates the pinned numeric projections, checks coverage and dollars per edition, and compares each Parquet export in both directions. A verified content identifier covers transformations, source locks, table hashes and evidence. Replaying an unchanged build preserves the selector. The [release tests](../tests/test_medicare.py) exercise ambiguity, duplicates, missing values, late observations and rejection of a damaged candidate.

## Reproduce locally

The full workspace needs the locked sources, the verified national report index and the [15 S-3 projections](../config/retirement.lock.json). Use `python -B -m pipeline.retirement_extract` to regenerate missing projections from the pinned ZIPs. The portable review copy includes selected results and code. It omits original archives and analytical tables.

```sh
python -B -m pipeline.medicare --verify
python -B -m pipeline.wage_inputs --verify
python -B -m pipeline.observatory --verify
python -B -m unittest tests.test_medicare tests.test_medicare_identity tests.test_wage_inputs
```

For a reviewed new release use `--build` in the same order in a working copy. Complete the [Phase 2 checks](runbook.md#patient-origins-and-downstream-use) before updating the delivered edition. A failed replay leaves earlier warehouse directories available. To reproduce a retained release, pass its explicit ID to `attach`. The source clock uses file modification times. The retrieval clock asks which releases this project had captured. Neither reconstructs missing editions.

```python
from datetime import datetime
import duckdb
from pipeline import medicare

with duckdb.connect() as db:
    key, manifest = medicare.attach(db, "abe1c2248db71041")
    cutoff = datetime.fromisoformat("2025-07-01T00:00:00+00:00")
    print(medicare.edition_as_of(db, 2023, cutoff, "modified"))     # ctearly
    print(medicare.edition_as_of(db, 2023, cutoff, "captured_at"))  # None
    print(db.execute("""
        SELECT ccn, first_day, last_day, early_report, latest_report, delta
        FROM wage_comparisons WHERE reissued AND abs(delta)>=1000000
        ORDER BY abs(delta) DESC, ccn
    """).fetchmany(5))
```

The [wage replay](../pipeline/wage_inputs.py) evaluates each upstream study once. The wage model reads the pinned inpatient member directly. Connecticut uses the selected warehouse amounts and independently checks raw records. The national [retirement screen](retirement.md) reads warehouse filings and cells under its own stricter eligibility rules. The [Dempsey comparison](dempsey.md) consumes verified upstream results and independently preserved originals. The website consumes these outputs. It supplies no analytical inputs to these four studies.

Next, resolve the two unmatched wage rows and inspect the 16 shared-identifier cases with dated evidence of each location, provider and enrollment relationship. A crosswalk must preserve those distinctions before it can support automatic record linkage.
