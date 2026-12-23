# Can we trust a statewide surplus when 16 of 17 reports show losses?

Present on Admission: Standard Error · Austin P. Fenerty · 22 December 2026

[Open the financial warehouse](../site/financial.html) · [Trace a report](../site/financial.html#lineage) · [Replay the study](../site/financial.html#research) · [Continue to claims](../site/claims.html)

**I would hold the ranking and flag the surplus for review.** Maine’s 17 eligible short-term reports show a combined +1.00% patient-service margin. Eastern Maine Medical Center alone reports $986,045,197 of service income. Its worksheet includes two identical inpatient amounts. Counting one with all deductions and expenses held fixed changes the pooled margin to −19.83%. A separate state account supports the test within $1 of net patient revenue. Keep the original filing, the state account and the sensitivity calculation separately identifiable.

## What runs today

Local release `594e952b3ec457b4` has 13 Parquet tables, three analytical views and 35 distinct input paths for the financial build. The three parents have separate IDs. The briefing reads [one checked projection](../site/financial-release.js), 410,138 bytes. The additional Parquet products occupy 36,897,811 bytes. A browser needs neither an analytical database nor the original downloads.

[Medicare claims](claims.md) release `ea7a36c7fa228737` uses this financial release as its parent. Its 20 additional Parquet tables occupy 30,909,585 bytes. The [claims projection](../site/claims-release.js) loads on its own page. Both selections are local. Check the hosted release independently.

| Selected parent | Evidence reused | Boundary |
| --- | --- | --- |
| Atlas `8444ff6172dc2394` | 86,212 summaries in 14 CMS files, 2011–24 | The summary defines the dashboard population and exclusion reason. A CMS file year can span different fiscal dates. |
| National `4646dd7c92d5eb2a` | 86,216 statement headers with selected source coordinates | The [national extraction](../pipeline/statements.py) and [revision receipt](../config/revisions.lock.json) identify the projection. A selected subset of G-2 and G-3 is available. |
| Medicare `abe1c2248db71041` | 15 editions, 92,299 filings | Exactly 14 current editions enter the national financial join. The earlier 2023 edition remains separately queryable. |

The ranking article, two Maine accounts, study and three earlier FY2013 ZIPs complete the input inventory. All 14 summary files and all 14 current ZIPs are also checked. The 2022 summary enters through two code paths and counts once. The historical study extract covers ten selected hospitals per edition. Adding the counts of overlapping projections would overstate the population.

## The medallion architecture

```text
Bronze   CMS summaries     CMS ZIPs     Maine accounts     Study + prior ZIPs
              │                │               │                   │
Silver   financial_reports     ├─ financial_statements             │
              └─ financial_pairs  financial_cells         financial_history
                │               │              │          financial_exhibit
                │               └──────────────┼───────────────────┘
Gold     dashboard + comparisons      ranking + scenarios      replication
                └─────────────────────────┬────────────────────────┘
                               checked briefing + SQL
```

| Responsibility | Working local implementation | Proposed Databricks equivalent |
| --- | --- | --- |
| Bronze · capture | Original files, capture times, publisher dates, SHA-256 receipts and archive member names. Validate the selected parents before any financial joins. | Keep original bytes in object storage. Register source metadata and append new editions to Bronze Delta tables. |
| Silver · standardize | DuckDB SQL retains IDs as text, dates as dates, dollar amounts as integers and a row per coordinate. The pairing decision is separate from eligibility. | Typed Delta tables, versioned keys, quarantine for ambiguous candidates and explicit pre/post-join checks. |
| Gold · publish measures | Materialized aggregates, controlled scenarios and a paper-specific calculation. Ordered Parquet exports are compared in both directions using multiset differences. | Databricks SQL views and BI queries over approved versions. Keep a release manifest across tables. |
| Orchestration | Python verifies inputs, builds privately, checks the result, then atomically replaces one selector. | A Lakeflow Jobs workflow with dependent validation, transform and publish tasks. Preserve the last successful version if a task fails. |
| Lineage | File hash, edition, reporting period, report, member, worksheet coordinates, source row and dependent output. | Use Unity Catalog for table and column lineage. Keep explicit source locators for rows and PDF observations. |

This is a design comparison. No cloud deployment or performance equivalence has been tested. Databricks describes its [medallion layers](https://docs.databricks.com/aws/en/lakehouse/medallion), [Lakeflow Jobs](https://docs.databricks.com/aws/en/jobs/) and [Unity Catalog lineage](https://docs.databricks.com/aws/en/data-governance/unity-catalog/data-lineage).

## Data contract

All names below have the prefix `financial_`. Use [the builder](../pipeline/financial.py) to open the selected tables together. Each key is local to its release.

| Table | One row represents | Use |
| --- | --- | --- |
| `reports` | CMS file year and Atlas report ID | 86,212 summaries with original field values, source hash and exclusion reason. |
| `statements` | Current edition and report | 86,216 statement headers, period, provider, filing status and typed amounts. |
| `pairs` | A unique period comparison or an unpaired source record | 86,218 rows. Preserves both IDs and both dollar sets, even when they differ. |
| `cells` | Current edition, report, worksheet, line and column | 2,941,625 selected cells. Numeric and text members have independent one-based row numbers. |
| `history` | Same coordinate key in an earlier study edition | 156 G-3 cells from three prior archives. |
| `exhibit` | Reviewed Exhibit 3 position | Ten provider mappings with the published figure, DOI and page. |
| `research_editions` | Selected FY2013 archive | Four receipts with source identifiers, original member names, modification and capture dates. |
| `research_reports` | Study edition and report | 40 filing headers, matched periods, beds and source locators. |
| `dashboard` | File year, hospital type, and state or US | 1,372 groups. Includes losses, income, revenue, expenses, and exact-link coverage. Never aggregate national and state rows together. |
| `comparisons` | File year, type and state with the Atlas population held fixed | 1,344 groups, 48 with changed patient-service fields and one margin sign reversal. |
| `ranking` | Published Maine rank | Ten observations with CMS matches. Only the top two have state account values. |
| `maine` | One explicit treatment of Eastern Maine | Three scenarios below. |
| `replication` | Archive edition and exhibit position | 40 results, each with source rows, printed precision and a match flag. |

The [analytical views](../warehouse/financial_views.sql) add three ways to use these tables. `financial_lineage` keeps every summary and exposes an exact worksheet reference only when the IDs agree. `financial_observations` combines the current and limited historical cells, retaining edition in the key. `financial_uses` indexes contributing report references by family, edition, product and output key. One filing can support several outputs. Joining dollars through that index and summing would multiply the money.

### Matching and reconciliation

The [coverage query](../warehouse/financial_coverage.sql) pairs unique periods by file year, six-character provider number, fiscal start and fiscal end. [Silver SQL](../warehouse/financial_silver.sql) then classifies each pair and [validation](../pipeline/financial_silver.py) reconciles counts, nonmissing observations and sums of four financial measures separately by year and side. It also checks filing-header identity and G-3 source amounts. Tied candidates remain separate. The current release contains no tied keys.

| Decision | Rows | Allowed use |
| --- | ---: | --- |
| Exact | 82,027 | Same report ID. All four amounts agree. Follow the source cells. |
| Compare only | 4,183 | Same unique dates, different IDs. Keep both versions. At least one amount changes in 65 comparisons. |
| Unmatched | 8 | Two summaries and six statements. No inferred counterpart. |

Of 61,603 eligible summaries, 58,019 match exactly. All 3,584 with different IDs stay in their cohorts. A net income change can occur without a change to patient-service income. The [readiness assessment](warehouse-readiness.md) records the individual exceptions and annual counts.

## Reproduce the briefing

The full local environment uses Python, DuckDB 1.5.6 and pypdf 6.21.4. From the repository root, use the project virtual environment. The public source checkout and portable review archive omit the original files and warehouse directories.

```sh
python -B -m pipeline.financial --verify
python -B -m unittest tests.test_financial tests.test_financial_silver tests.test_financial_gold tests.test_financial_research tests.test_warehouse_readiness -v
```

Open a clean connection. An explicit ID replays the saved release with its recorded Medicare parent and matching view definitions. Without an ID, the reader checks all three current parent selections.

```python
import duckdb
from pipeline import financial, financial_view

with duckdb.connect() as db:
    release, info = financial.attach(db)
    print(release, info["parents"])
    # Each displayed SQL example also runs during the release build.
    for query in (financial_view.MARGIN, financial_view.CELLS, financial_view.EXHIBIT):
        db.sql(query).show()
    # Keep comparison-only records visible without supplying another filing's cells.
    db.sql("""
        SELECT ccn, report_id, candidate_id, decision, csv_row, exact_edition, rpt_row
        FROM financial_lineage
        WHERE file_year = 2022 AND state = 'ME' AND kind = 'STH'
          AND disposition = 'Included'
        ORDER BY service_income DESC
    """).show()
```

For report 800403, summary row 2,944 includes the header. The matching HCRIS report header is record 2,685. G-3 line 3, column 1 is numeric record 7,399,705. G-2 column 1 records 7,399,690 and 7,399,694 each contain $1,179,340,387. Line codes `01800` and `02702` mean 18 and 27.02. Column 3 repeats the totals. The [source replay test](../tests/test_financial_silver.py) checks original ZIP records.

### Three questions that share records

**Executive dashboard.** [Gold SQL](../warehouse/financial_gold.sql) pools net patient revenue less operating expenses over total net patient revenue. Summing before division weights each revenue dollar equally. The [Gold checks](../pipeline/financial_gold.py) verify the common population, California’s change from +0.77% to −0.66% across snapshots, and the Maine alternatives.

| Maine 2022 short-term | Reports | Service income | Pooled margin |
| --- | ---: | ---: | ---: |
| As filed | 17 | +$67,672,867 | +1.00% |
| Count the inpatient amount once, keep deductions and expenses fixed | 17 | −$1,111,667,520 | −19.83% |
| Omit Eastern Maine and its expenses | 16 | −$918,372,330 | −19.40% |

**Publication check.** The [ranking evidence](research-trace.md) identifies ten published values totaling $6,025,809,731. Replacing both leaders’ figures with the state observations changes the lead by $999,803,288. The dates used by the publisher remain unknown. Portland’s $179,537,098 discrepancy is open. A disagreement about the ranking cannot establish a loss of funds.

**Published research.** The [study replay](../pipeline/financial_research.py) checks a reviewed crosswalk, hospital periods and bed counts across the four archives. [Research SQL](../warehouse/financial_research.sql) computes patient-care profit as G-3 line 3 less line 4 plus government appropriations on line 23. Only this calculation treats an absent appropriation as zero. The stored cell remains absent. A reported zero retains its row.

| FY2013 file modification month | Exhibit 3 figures reproduced to $100,000 |
| --- | ---: |
| July 2015 | 10 of 10 |
| October 2015, held in the November mirror | 9 of 10 |
| February 2023 | 7 of 10 |
| October 2026 | 7 of 10 |

The [replication evidence](investigations.md#health-affairs) supports one column. It cannot identify the authors’ precise input edition, full sample or regression result. The study uses the same current G-3 table as the Maine investigation, with its own provider-period selection and additional historical observations.

## Build, compare and recover

1. Check the prior [release selections and offline checks](runbook.md#patient-origins-and-downstream-use). For a deliberate refresh, review new locks and investigate changed controls before updating expectations.
2. Run `python -B -m pipeline.financial --build`. The builder checks raw bytes, parent manifests and code, then reuses an identical complete release or creates a private candidate under `data/financial`. Every table is ordered, exported and read back. Both directions of `EXCEPT ALL` must be empty.
3. Recheck inputs before selecting. The manifest covers the dependency hashes, software versions, checks, table receipts and briefing digest. The release directory is immutable. The one atomic write to `site/financial-release.js` selects the warehouse and its browser view together.
4. Run `--verify` to rebuild without changing the selection. The [receipt checker](../pipeline/financial_receipt.py) also validates the projection and included transformations when creating the portable archive. The [selector tests](../tests/test_financial.py) cover interruptions and mismatches.
5. On failure, keep the last complete selector. Restore damaged products from verified copies. For an older version use `financial.attach(db, key="594e952b3ec457b4")` with the matching code checkout. Never mix a newly selected parent into an earlier analysis. A changed input triggers a full financial rebuild. Output-level incremental execution is future work.

## How claims use the financial records

The [period bridge](../warehouse/claims_bridge.sql) retains every overlap between a provider’s observation window and its cost reports. It carries dates and keys without dollars. The analysis selects at most one financial record per provider before adding payment totals. For CY2024, 1,207 providers align exactly, 1,667 have offset periods and 170 have no eligible match under the selection rules. Even with exact dates, Title XVIII discharge counts equal the claims totals at just 29 providers. The populations require separate definitions.

Open a fresh DuckDB connection with `claims.attach(db)` from [the claims builder](../pipeline/claims.py). This attaches its own financial parent and the associated Medicare archive. For the two Maine providers, the 2024 financial periods start in October 2023 and end in September 2024. The [payment analysis](claims-methods.md) uses calendar 2024 discharges and Medicare’s share of payments. Neither population replaces the FY2022 revenue comparison.

## What should expand next?

Compare earlier provider and service files with 2024 after reviewing diagnosis-group revisions, suppression and provider changes. Check whether the mismatch at `110209` persists. For research, reproduce the published discharge denominator and sample before extending the Exhibit 3 result to a full ranking. The warehouse contains aggregates. Keep the synthetic Claim Replay companion separate.
