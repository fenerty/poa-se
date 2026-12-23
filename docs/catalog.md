# Can you reproduce the Maine ranking with SQL?

Austin P. Fenerty · Present on Admission: Standard Error

[Open Catalog & SQL](../site/catalog.html) from either briefing. The first query orders the two leaders by net patient revenue in Maine’s accounts. Change the last line to `ORDER BY published_usd DESC`, then run it again. The hospitals trade places. The two sources disagree about the size of each hospital’s revenue. The comparison alone cannot establish what caused the gap.

## Follow a number

On the [executive dashboard](../site/financial.html#dashboard), select **Combined margin**. The public editor reruns the calculation for the selected region, CMS file year, and hospital type. The original DuckDB model is printed verbatim below the result. **View original SQL** opens its highlighted expression inside the searchable [source browser](../site/catalog.html?panel=files). Edits apply to the replay only. The dashboard rounds currency for display, while the query returns whole dollars. The combined margin is a percentage.

The [national dashboard](../site/dashboard.html) adds three choices for inclusion. Its four headline values open a SQLite replay for the exact selection and the original Python code. The review flags test sensitivity to excluding entire reports. They do not establish an error. In the [Medicare walkthrough](../site/claims.html), follow annual totals or the federal FY2014 study estimate. The calendar-year study variant remains in the briefing.

1. Select `gold.financial_ranking` and open **Lineage**. Follow `silver.maine_reports` toward the worksheet evidence. The ranking matches ten published amounts to CMS summaries. Only the two leaders have independent state amounts in this extract.
2. Open **Where does $1.18 billion repeat?** Compare the two G-2 records for report 800403 with the [Maine check](../dbt/tests/maine_worksheet.sql). Counting one copy with deductions fixed brings Bangor within $1 of the state amount. Portland’s separate $179.5 million gap remains unexplained.
3. Choose **Which stays line up with cost reports?** Change 2024 to 2019. Only 1,193 of 3,198 providers match that year. The left join keeps the excluded providers visible. The all-payer margin uses only matched reports.
4. Choose **Rebuild the study from hospital rows**. Change 100 to 99. Eleven hospitals change groups. Compare the per-stay and per-hospital estimates with the [published research replay](../site/claims.html#research). A hypothetical difference does not show what patients or Medicare would save.

## What can I query?

The [builder](../pipeline/catalog.py) attaches the local DuckDB and Parquet warehouse and publishes only the rows and fields listed in its projections. See the [financial](financial.md), [claims](claims.md), and [inpatient history](inpatient-history.md) registers for dates, exclusions, and evidence by edition. The browser snapshot follows those releases in order, from `594e952b3ec457b4` through `ea7a36c7fa228737` to `fe51b73094277b21`.

| SQLite name | Rows | What a row represents |
| --- | ---: | --- |
| `bronze.worksheet_cells` | 459 | A selected G-2 or G-3 numeric cell with source member and row. Only 15 Maine summaries have exact worksheet links. Several lines are subtotals. |
| `silver.financial_reports` | 86,212 | One financial summary per CMS file year and report ID. Only 61,603 qualify for dashboard totals. The remaining 24,609 retain exclusion reasons. |
| `silver.maine_reports` | 17 | An eligible short-term hospital summary in the Maine 2022 file. Reporting dates vary. |
| `silver.inpatient_provider` | 38,594 | A CMS provider number and calendar year from 2013 through 2024. Names change. The 102,841,783 discharges include repeat stays. |
| `silver.aligned_reports` | 14,825 | A single eligible report aligned to the provider, state, and full calendar year. Financials cover all payers. |
| `silver.inpatient_study` | 2,702 | A hospital with disclosed MS-DRG 470 stays in federal FY2014. Exactly 428 have eligible financial reports with those dates. |
| `gold.financial_ranking` | 10 | A published rank matched to a financial summary. Unreviewed state amounts remain null. |
| `gold.financial_dashboard` | 1,372 | A CMS file year, hospital type, and state or national group. US totals overlap the states. |
| `gold.financial_maine` | 3 | The filed result or one of two alternative scenarios. |
| `gold.inpatient_year` | 12 | One calendar year of provider totals and coverage controls. |
| `gold.inpatient_sensitivity` | 8 | One FY2014 combination of volume cutoff, weighting, and cohort. |

Each table is a separate view of the evidence. Adding counts across views would duplicate records. Keep CCNs and worksheet codes as text. Link the two calendar tables on `year`, `ccn`, and `report_id`. Never join a federal fiscal year to a calendar year on year number alone. The 20 missing payments require excluding their stays from the payment denominator. Keep these stays for volume. Four provider-years have disclosed detail above the provider total and remain flagged for review.

```sql
-- Test both denominators against gold.inpatient_year.
SELECT year, SUM(discharges) AS stays,
       SUM(CASE WHEN medicare IS NOT NULL THEN discharges END) AS priced_stays,
       ROUND(1.0 * SUM(medicare) /
             NULLIF(SUM(CASE WHEN medicare IS NOT NULL THEN discharges END), 0), 2)
         AS paid_per_priced_stay
FROM silver.inpatient_provider
GROUP BY year
ORDER BY year
```

## How would this work on Databricks?

The [medallion architecture](financial.md#the-medallion-architecture) separates source evidence, typed relationships, and analysis products. The browser presents a compact selection of these layers. Bronze here is a worksheet projection with original coordinates. Original files remain in the local archive.

| Here | Enterprise counterpart |
| --- | --- |
| The `poa_se` tree groups tables by schema. Query SQLite with two-part names such as `gold.financial_ranking`. | [Catalog Explorer](https://docs.databricks.com/aws/en/catalog-explorer/) can expose tables registered in Unity Catalog with a three-part name such as `poa_se.gold.financial_ranking`. |
| **Columns**, **Sample data**, and **Lineage** show types, row definitions, and reviewed table relationships. Links include checks and cohort restrictions. The two calendar projections share the same underlying finance table. | An enterprise team could publish Delta tables and use platform lineage, ownership, and access controls. Here the relationships are curated from the build code. |
| [The editor](../site/catalog.js) sends text to an isolated [SQLite worker](../site/catalog-engine.js). Queries run locally, even offline. | The [Databricks SQL editor](https://docs.databricks.com/aws/en/sql/user/sql-editor/) can run queries on a SQL warehouse. A production deployment would need compute, identity, and governance. |
| [Project files](../site/catalog.html?panel=files) includes 25 verified files, with line numbers, search, downloads, and source hashes. | A [workspace browser](https://docs.databricks.com/aws/en/workspace/workspace-browser) lets teams navigate shared code. The public reader here is read-only. |

## Query every table locally

From the repository root, use the Python environment with DuckDB and the three verified local releases. Run `python -B -m pipeline.local_workspace --open`. Without `--open`, the command prints a private browser address. Keep the terminal open while querying. Press Ctrl+C to stop the session and remove its temporary copy. The GitHub checkout and offline review ZIP omit the original analytical releases, so they cannot start this mode by themselves.

The [local application](https://github.com/fenerty/poa-se/blob/main/pipeline/local_workspace.py) validates the three manifests, materializes a temporary DuckDB database, and compares every row count. It binds to a random loopback port and serves the same editor with a single `warehouse` schema. Each query runs on a separate read-only connection with external access disabled. The local path is temporary and private. Never share it or expose this server externally.

| Selected release | Physical tables | Rows across tables | Parquet bytes |
| --- | ---: | ---: | ---: |
| Financial · 594e952b3ec457b4 | 13 | 3,203,250 | 36,897,811 |
| Medicare · ea7a36c7fa228737 | 20 | 3,214,070 | 30,909,585 |
| Inpatient history · fe51b73094277b21 | 11 | 3,492,446 | 84,389,315 |
| Total | 44 | 9,909,766 | 152,196,711 |

These are storage counts. The rows include overlapping claims summaries, source cells, lookup records, and analysis outputs. For example, this DuckDB query counts only disclosed provider and diagnosis rows in the calendar series.

```sql
SELECT year, COUNT(*) AS published_groups, SUM(discharges) AS visible_stays
FROM warehouse.inpatient_service
GROUP BY year
ORDER BY year
```

For wider hosted access, start with a separately reviewed, column-limited export of diagnosis detail. Partition by calendar year, verify suppression and source locators, and test a browser engine that can [query Parquet](https://duckdb.org/docs/stable/clients/wasm/data_ingestion) on demand. Measure memory and network transfer on phones before expanding. A public static file is downloadable. Omit free text, raw archives, and undisclosed values. A controlled server would be needed for restricted access or centrally managed quotas. The public site still uses its 11 selected projections.

## Rebuild and verify

With the retained releases, run `python -B -m pipeline.catalog --verify` to compare every exported byte with the warehouse. A deliberate refresh runs `python -B -m pipeline.catalog`. Review the new rows, metadata, and digest before changing the reviewed hash in the builder. Update all affected expectations. The [reconciliation tests](../tests/test_catalog.py) check calendar totals, one-to-one dates, Maine scenarios, and all eight fiscal hypotheses independently in SQLite. The release selector checks the three parent IDs and pinned hashes without requiring local archives.

Run `python -B -m pipeline.workspace --verify` to compare every displayed source file to its original bytes. After a source change, rebuild with `python -B -m pipeline.workspace`. The portable builder repeats the comparison against its allowlist. Run `node tests/catalog.cjs` and `node tests/workspace.cjs` in the source checkout with Playwright available. Set `MOC_SITE` to a staged site directory to test the offline copy. Check the packaged [entry point](../site/catalog.html) and match the [hosted checksums](https://apf.fyi/poa-se/checksums.json) separately after publication.

The opening editor uses ten existing ranking rows and a 981 KB inline SQLite engine. The national catalog and file browser load on their own page. Including the shared runtime, that page requires about 22.2 MB before compression, or 6.6 MB with local gzip. No remote runtime, credentials, or application server are required. The bundled [sql.js](https://github.com/sql-js/sql.js) 1.17.0 inline WebAssembly build and [MIT license](../site/vendor/sql-js-license.md) are unmodified files from the [npm package](https://registry.npmjs.org/sql.js/-/sql.js-1.17.0.tgz). The portable builder pins their SHA-256 hashes.

The workspace allows one read-only SELECT or WITH statement, 50 columns, 16,000 characters of SQL, and five seconds of execution per run. Stop discards the worker. The grid, chart, and CSV use the first 200 rows. Sort explicitly for a repeatable order. CSV leaves null fields empty and protects text that looks like a spreadsheet formula. Import identifiers as text. Drafts stay in memory while switching examples. No visitor SQL is placed in a URL, sent to a service, or executed against the original warehouse.
