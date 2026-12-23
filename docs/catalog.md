# Can you reproduce the Maine ranking with SQL?

Austin P. Fenerty · Present on Admission: Standard Error

[Open Catalog & SQL](../site/catalog.html) from either briefing. The first query orders the two leaders by net patient revenue in Maine’s accounts. Change the last line to `ORDER BY published_usd DESC`, then run it again. The hospitals trade places. The two sources disagree about the size of each hospital’s revenue. The comparison alone cannot establish what caused the gap.

## Follow a number

1. Select `gold.financial_ranking` and open **Lineage**. Follow `silver.maine_reports` toward the worksheet evidence. The ranking matches ten published amounts to CMS summaries. Only the two leaders have independent state amounts in this extract.
2. Open **Where does $1.18 billion repeat?** Compare the two G-2 records for report 800403 with the [Maine check](../dbt/tests/maine_worksheet.sql). Counting one copy with deductions fixed brings Bangor within $1 of the state amount. Portland’s separate $179.5 million gap remains unexplained.
3. Choose **Which stays line up with cost reports?** Change 2024 to 2019. Only 1,193 of 3,198 providers match that year. The left join keeps the excluded providers visible. The all-payer margin uses only matched reports.
4. Choose **Rebuild the study from hospital rows**. Change 100 to 99. Eleven hospitals change groups. Compare the per-stay and per-hospital estimates with the [published research replay](../site/claims.html#research). A hypothetical difference does not show what patients or Medicare would save.

## What can I query?

The [builder](../pipeline/catalog.py) attaches the local DuckDB and Parquet warehouse and publishes only the rows and fields listed in its projections. See the [financial](financial.md), [claims](claims.md), and [inpatient history](inpatient-history.md) registers for dates, exclusions, and evidence by edition. The browser snapshot follows those releases in order, from `594e952b3ec457b4` through `ea7a36c7fa228737` to `fe51b73094277b21`.

| SQLite name | Rows | What a row represents |
| --- | ---: | --- |
| `bronze.worksheet_cells` | 459 | A selected G-2 or G-3 numeric cell with source member and row. Only 15 Maine summaries have exact worksheet links. Several lines are subtotals. |
| `silver.maine_reports` | 17 | An eligible short-term hospital summary in the Maine 2022 file. Reporting dates vary. |
| `silver.inpatient_provider` | 38,594 | A CMS provider number and calendar year from 2013 through 2024. Names change. The 102,841,783 discharges include repeat stays. |
| `silver.aligned_reports` | 14,825 | A single eligible report aligned to the provider, state, and full calendar year. Financials cover all payers. |
| `silver.inpatient_study` | 2,702 | A hospital with disclosed MS-DRG 470 stays in federal FY2014. Exactly 428 have eligible financial reports with those dates. |
| `gold.financial_ranking` | 10 | A published rank matched to a financial summary. Unreviewed state amounts remain null. |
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

## Rebuild and verify

With the retained releases, run `python -B -m pipeline.catalog --verify` to compare every exported byte with the warehouse. A deliberate refresh runs `python -B -m pipeline.catalog`. Review the new rows, metadata, and digest before changing the reviewed hash in the builder. Update all affected expectations. The [reconciliation tests](../tests/test_catalog.py) check calendar totals, one-to-one dates, Maine scenarios, and all eight fiscal hypotheses independently in SQLite. The release selector checks the three parent IDs and pinned hashes without requiring local archives.

Run `node tests/catalog.cjs` in the source checkout with Playwright available. Set `MOC_SITE` to a staged site directory to test the offline copy. Check the packaged [entry point](../site/catalog.html) and match the [hosted checksums](https://apf.fyi/poa-se/checksums.json) separately after publication.

Only the catalog page loads the extract and SQLite. Together with the workspace code, these add about 7.7 MB before compression, or 2.6 MB with local gzip. No remote runtime, credentials, or application server are required. The bundled [sql.js](https://github.com/sql-js/sql.js) 1.17.0 inline WebAssembly build and [MIT license](../site/vendor/sql-js-license.md) are unmodified files from the [npm package](https://registry.npmjs.org/sql.js/-/sql.js-1.17.0.tgz). The portable builder pins their SHA-256 hashes.

The workspace allows one read-only SELECT or WITH statement, 50 columns, 16,000 characters of SQL, and five seconds of execution per run. Stop discards the worker. The grid, chart, and CSV use the first 200 rows. Sort explicitly for a repeatable order. CSV leaves null fields empty and protects text that looks like a spreadsheet formula. Import identifiers as text. Drafts stay in memory while switching examples. No visitor SQL is placed in a URL, sent to a service, or executed against the original warehouse.
