# Can you reproduce a dashboard figure with SQL?

Austin P. Fenerty · Present on Admission: Standard Error

**Could a duplicated worksheet cell slip past a revenue check?** The [Maine job](../site/catalog.html?panel=job) opens on a recorded datavibes run. Inspect any task. **Run details** identifies the recorded 120-row project or a replay in this tab. Both editions include recorded runs and the source. The ZIP keeps the job read-only.

On Pages, choose **Run now**, then **Repeat one cell**. The model takes a maximum on each line. Report 800403 now contains four G-3 cells instead of three. Revenue stays at $6,783,996,949, while the assertion fails. Select **Exceptions**, open **View replay SQL**, and run it to see the offending report. Return to **Jobs** for **Repair run**. The browser reuses only the three verified input checks from this exercise. **Run now** checks all six tasks from scratch. The exercise leaves the original release intact. The [two distinct G-2 lines](eastern-maine.md) in the filing are a separate finding.

The [homepage](../site/financial.html) opens the analysis on the left and a larger datavibes workspace on the right at 1,100 CSS pixels or wider. Select **Combined margin** to see the calculation for the current filters. [Open the provider-order test](../site/paired.html?demo=order&v=rosters2) to see a Python simulation beside its results. The browser reads those results from a verified build. The [endpoint replay](../site/paired.html?demo=joins&v=rosters2) opens the R source beside a separate set of verified results. Use **Jump to definition** to inspect the simulated assignments or the comparison with the published endpoints. Changing the order check leaves the SQL label estimates unchanged. Use **Hide intro** to give both panes more space. Expand either pane, then choose **Side by side** to restore both without reloading.

Both introductory guides open over the whole window. **Compare the open-source stack** and the question mark in datavibes open the same comparison. Choose a cloud platform to change the proposed design. Close the guide to keep your place, or choose **Explore table lineage** or **View Maine’s dbt test** to inspect the existing workspace.

## What does the Maine dbt test establish?

Open **Compare the open-source stack**, select [View Maine’s dbt test](../site/catalog.html?panel=dbt), and choose **View model**. The model keeps 17 reports. Only 15 have matching identifiers for the worksheet checks. Two reports with different IDs retain their summary revenue and contribute no worksheet amounts. The [local dbt build](../dbt/README.md) checks the population, $6,783,996,949 in revenue, the matched worksheets, and the repeated subtotal. A passing test cannot settle whether the amount belongs on both lines.

On Pages, **Replay test SQL** opens a separate editable query. DuckDB-Wasm runs the SQL compiled by dbt Core against the three public financial tables. The first replay after the dashboard reads about 21 MB of additional Parquet. Each returned row is a failure. Change the expected total to `6783996950` and choose **Run**. One check now fails. **Reset** restores the reviewed SQL. Replaying from the source again preserves edits as a separate draft. The ZIP and private viewer show the original model and test without offering a browser replay.

## Follow the dashboard and the code together

Use the chapter picker to jump to the Maine ranking, a Medicare comparison, or a research replication. Below 1,100 CSS pixels, the presentation opens on **Analytics**. Tap a figure to see its SQL in **Engineering**, or choose **Engineering** to inspect the opening job or the current chapter’s query or source. Return via **Analytics**. Switching tabs preserves your selections, scroll position, and SQL draft. **Next** and **Back** move through chapters in the active tab.

The [direct presentation](../site/paired.html) has a **Home** link to the same introduction. Older compact bookmarks also open this view. [Opening datavibes directly](../site/catalog.html) shows both amounts in state order. Change the last line to `ORDER BY published_usd DESC` and run it again. The comparison alone cannot establish what caused the gap.

Select an underlined figure to change the query. Follow **Compare sources** to see the ranking reorder, then open the dbt test from the worksheet chapter. The Medicare explorer uses the selected provider number and calendar year. The lineage example uses the provider and year printed beside its source row. An empty hospital search shows the join definition. Some chapters, such as the reimbursement model, open the relevant source lines instead of running a separate calculation.

The panes exchange checked selection fields and the financial figure to compare. SQL, search text, and result rows stay in their own document. Within the paired view, revisiting a calculation restores that query’s draft. Edits require **Run**. Previously shared ranking presets still open in the standalone editor.

Use the search bar or **Ctrl+K** (**⌘K** on a Mac) to find a table, column, or project file. **New query** opens a blank draft on desktop. Choose a saved draft from the query menu while the tab stays open. The moon and sun control follows your device until you choose a theme. The browser saves that choice when local storage is available.

## Follow a number

Try the [Maine simulator](../site/paired.html?demo=maine). I’d start with **As filed**, then ask what changes if Bangor counts the repeated $1,179,340,387 only once. The original report is 800403. Both G-2 entries feed inpatient revenue, on lines 18 and 27.02 in column 1. The two sources come within a dollar under that assumption. Only the hospital can explain why both entries are there.

| Treatment | Bangor net patient revenue | Position on the published list | Maine short-term reports | Combined margin |
| --- | ---: | --- | ---: | ---: |
| As filed | $2,049,507,129 | First of 10 | 17 | +1.00% |
| Count once | $870,166,742 | Second of 10 | 17 | −19.83% |
| Omit report | Excluded | Nine remain | 16 | −19.40% |

The two panels use different populations. The rank starts with Definitive Healthcare’s ten published amounts. Only the matched Bangor report can change. The state accounts provide an independent check and never replace Portland’s published value. The statewide margin divides total patient service income by total net patient revenue for eligible Maine short-term reports in the 2022 CMS file. Fiscal dates vary. **Count once** holds expenses and deductions fixed. **Omit report** drops Bangor’s revenue and expenses.

The charts update immediately from the released scenarios and ranking. On Pages, DuckDB independently runs the Gold model, then applies the scenario to the published list. The SQL reduces each answer to one row before combining them. Select a ranked dollar amount to run the window calculation and inspect that hospital’s original and simulated positions. Filtering before ranking would give every hospital first place. In the ZIP, SQLite checks the margin and individual ranked hospitals separately.

**Trace the filing** returns to the original revenue. Use **Play trace** or select Bronze, Silver, and Gold in any order. Bronze shows the summary CSV row. Silver checks the hospital, dates, and report ID before showing G-3. Bangor has two additional G-2 locators. Gold shows the hospital’s share of the filed cohort’s revenue. Two of the 17 summaries have a different worksheet report ID. Their revenue still counts, and the uncertain links stay closed.

## Where did the query spend time?

After **Run** on Pages, choose **Query plan**. DuckDB-Wasm profiles a fresh execution with `EXPLAIN (ANALYZE, FORMAT JSON)` inside the worker. It reuses the last successful statement, the same input selection, and the preview limit of 201 rows. Row 201 tells the grid when to cap the preview at 200. A query with a limit may stop reading early.

Start at **Longest step**, then follow the branches down to the inputs. Each step reports rows out and operator time. Some scans also report rows read. **Query details** describes the loaded Parquet files, which can contain more rows than DuckDB scanned. The elapsed time here measures the rerun with files in memory. A short step can register 0 ms. Individual timings needn’t sum to elapsed time. Editing pauses profiling until a successful run. Both the ZIP and the private local workspace omit this hosted feature.

## What does a match establish?

In the [paired presentation](../site/paired.html), select a financial dashboard value. The SQL editor highlights the expression and runs the model with your region, CMS file year, and hospital type. **Matches** compares the unedited query’s numeric result with the release. Dollar amounts and counts must agree exactly. Margin percentages must agree to two decimal places. For hospitals reporting losses, the check covers the loss count. Editing the query pauses the comparison.

A match confirms consistency with the dashboard. An error in the source filing can reach both results. Open **Project files** to inspect the original expression. Switch back to **SQL editor** to keep working with your draft and result.

The browser uses the original `SELECT` statements as read-only common table expressions and loads the model’s `gold_margin` macro. The final `SELECT` applies the dashboard filters and display units. In the Maine comparison, it also reproduces the chart’s JavaScript subtraction for the other hospitals.

On the [national dashboard](../site/dashboard.html), the four headline figures use the original input SQL and a DuckDB translation of the Python aggregation. The selected review rule determines which reports are excluded. Change that rule on the dashboard to refresh the list. Review flags measure sensitivity to exclusions. They do not establish an error. In the [Medicare walkthrough](../site/claims.html), follow annual totals or either the fiscal or calendar 2014 study estimate.

1. Select `warehouse.financial_ranking` and open **Lineage**. Follow `warehouse.financial_reports` toward the worksheet evidence. The ranking matches ten published amounts to CMS summaries. Only the two leaders have independent state amounts in this comparison.
2. Open **Where does $1.18 billion repeat?** Compare the two G-2 records for report 800403 with the [Maine check](../dbt/tests/maine_worksheet.sql). Counting one copy with deductions fixed brings Bangor within $1 of the state amount. Portland’s separate $179.5 million gap remains unexplained.
3. Choose **Which stays line up with cost reports?** Change 2024 to 2019. Only 1,193 of 3,198 providers match that year. The left join keeps the excluded providers visible. The all-payer margin uses only matched reports.
4. Choose **What changes the $70.5M estimate?** Change the cutoff from 100 to 99. Eleven hospitals change groups. Select the estimate in the [research walkthrough](../site/claims.html#research) to run the underlying model for the chosen weighting and period. A hypothetical difference does not show what patients or Medicare would save.

## Query all 53 tables online

Open the [hosted warehouse](https://apf.fyi/poa-se/site/catalog.html?mode=warehouse). Select **What drives Medicare volume in Maine?** and change the state or year. Try **Can we link stays to the same fiscal year?** to join hospital payments and cost reports with the original provider and date restrictions. The [field review](public-fields.md) lists each exclusion, the five releases, and the coverage limits. The 53 tables represent 12,441,675 rows at different levels of aggregation. Never add those counts to estimate unique people or stays.

The catalog and five-row previews open from a 122 KB manifest. The homepage shows the recorded job without loading the engine or Parquet at any width. On Pages, requesting the margin loads `warehouse.financial_reports` and `warehouse.financial_pairs` (about 8.4 MB). The job verifies all 17 links belong to the 2022 edition before adding one worksheet partition (about 9.9 MB total). The compressed engine, bindings, and two signed extensions add 12.9 MB before additional HTTP compression. The editor can load more partitions for independent SQL.

Select the file count and elapsed time to open **Query details**. Expand a table to see which Parquet files the worker mounted for the query, including files already in memory. The row count comes from file metadata. DuckDB may skip row groups or entire files, so this count cannot tell you how many records it scanned. The following 2024 query uses one 3.58 MB file and returns 4,952,481 disclosed stays.

```sql
SELECT sum(discharges) AS disclosed_stays
FROM warehouse.inpatient_service
WHERE year = 2024
```

The [worker](../site/duckdb.js) parses one SELECT or WITH query and checks table references against the export. A simple equality on one table's partition key can restrict the download. Use `year` on inpatient services, inpatient geography, outpatient geography, and outpatient providers. Use `fiscal_year` on legacy services or `edition` on worksheet cells. Joins, sampling, subqueries, and broader filters can read entire tables. Each downloaded file must match its SHA-256 digest. The editor reports newly registered data bytes, which can include browser cache hits. The server sees asset requests. SQL stays on the device.

DuckDB uses one thread and a 256 MB buffer budget. Total browser memory use can be higher. The editor stops a query after 60 seconds, including file transfers. It displays the first 200 rows across at most 150 columns. Sort explicitly for reproducible results. Narrow a large query on a phone.

### Did the inpatient cases move elsewhere?

Open **Medicare evidence** for four Silver tables. The [Gold views](../warehouse/medicare_checks.sql) are evaluated when you run a comparison. Try the [18-measure withdrawal](../site/paired.html?demo=withdrawals&v=rosters2), [Quality](../site/paired.html?demo=quality), [Enrollment](../site/paired.html?demo=enrollment), or [Spending](../site/paired.html?demo=spending). For a check independent of the chart, change the measure in this query. Hip and knee readmission shows a similar break. The outpatient colonoscopy measure OP_32 still has published intervals in September.

```sql
SELECT revision, count(score) AS rates, count(low_estimate) AS intervals,
       round(corr(ln(cases), ln(high_estimate / low_estimate)), 3) AS association
FROM warehouse.quality_intervals
WHERE measure = 'COMP_HIP_KNEE' AND score > 0 AND cases > 0
  AND revision IN ('2026-05-13', '2026-08-13', '2026-09-30')
GROUP BY revision ORDER BY revision;
```

The correlation compares log case count with the log ratio of endpoints. For hip and knee complications it changes from −0.898 to +0.042, then becomes unavailable. Neither the correlation nor an internally consistent label proves the intervals were calculated correctly. [Review the archive audit](benchmark.md).

Open **Care settings** in the catalog and select `joint_activity`. Its [Gold SQL](../warehouse/joint_activity.sql) preserves the source row for each setting. Try this check for 2024, then change the year to 2017.

```sql
-- Keep discharges and outpatient services separate.
-- The national rows already include the reported states.
SELECT setting, code, units, unit_payment, source_row
FROM warehouse.joint_activity
WHERE year = 2024 AND geo_level = 'National'
ORDER BY setting, code
```

The two outpatient rows show 112,568 hip and 204,851 knee replacements. The [hospital files](outpatient-sources.md) identify the specific procedures at national and state levels. Individual hospitals report broader payment groups. The [professional billing check](psps.md) in `warehouse.claims_psps` adds a view of ambulatory surgery centers. A surgeon and a hospital can bill for the same operation, so compare their trends separately.

### Reproduce the public build

1. From the source repository with retained releases, run `python -B -m pipeline.public_warehouse`. This writes a separate field-reviewed copy to `data/public-warehouse/`. Use `--verify` for a temporary rebuild. Reconcile new columns, counts, joins, suppression, and sample rows before updating any pins.
2. With Node 24 and pnpm 11, run `pnpm install --frozen-lockfile --ignore-scripts` and `node build.cjs` in the [runtime build folder](https://github.com/fenerty/poa-se/tree/main/tools/duckdb-wasm). This bundles DuckDB-Wasm 1.32.0, Arrow 17, and notices. Back at the repository root, run `python -B -m pipeline.duckdb_wasm --fetch-extensions` to obtain DuckDB 1.4.3's signed Parquet and JSON modules. Omit the flag for subsequent offline verification. Any version or byte change requires a fresh review.
3. Stage with `python -B -m pipeline.pages OUTPUT_DIR`. Set `POA_RELEASE` to that directory and run `node tests/warehouse-browser.cjs` and `node tests/workspace.cjs`. The staged test reads every Parquet file, checks all table counts, and verifies failure on incomplete bytes. After deploying only the verified tree, compare the [live manifest](https://apf.fyi/poa-se/checksums.json) and unset `POA_RELEASE`. Rerun the warehouse test with `POA_LIVE=1` and the workspace test with `POA_CATALOG_URL=https://apf.fyi/poa-se/site/`. The portable ZIP keeps the 11 SQLite views and omits the Parquet files and DuckDB binaries.

## What can I query in the offline ZIP?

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

## How does the study replay check a slider value?

The [Across years view](../site/paired.html?demo=years&v=years1) holds the study cutoff at 100 and starts with the full reporting population. Its [Python calculation](../pipeline/study_years.py) reads each of 19 verified service partitions separately. For each edition, datavibes can reproduce six gaps by combining two weighting methods with three geographic comparisons. The hosted SQL first filters the selected fiscal or calendar year in a single source query. DuckDB-Wasm downloads one service partition for that comparison. Edits with a second table read or an ambiguous year filter fall back to loading all relevant partitions. The ZIP opens the Python calculation and carries the chart data.

In the [Medicare replay](../site/paired.html?demo=medicare), the chart uses sums by hospital volume to update while you drag. Once you pause or release the slider, DuckDB-Wasm reads the Silver hospital rows from `warehouse.inpatient_study` and applies the [Gold model](../warehouse/inpatient_research.sql). The query adds the selected integer cutoff to the two published boundaries. The result starts with the figure you selected, followed by the means, gap, hospital counts, stay counts, and available margins. Pick **Reset to paper** to recover the original comparison.

Each edition stays separate. The browser compares the selected figure with the unedited SQL result. An edited query stays in the menu as a draft. Intermediate slider positions drop out of the menu. See [the assumptions and their limits](claims-research.md).

When each discharge has equal weight and dates match, the [state comparison](../site/state-mix.js) adds two exploratory queries. Both restrict the analysis to states with hospitals in each group. **Actual state mix** pools the stays as observed. **Same state mix** gives each state its share of combined stays in both groups. Select either amount to run the query. The additional comparison leaves the published model unchanged.

## How would this run in the cloud?

Choose **Compare the open-source stack** in the introduction or **How it works** in datavibes. Switch the proposed design between Databricks, Snowflake, and Google Cloud. Your SQL, data, and execution engine stay where they are. You can also open the actual table lineage or Maine’s dbt test.

| Proposed platform | Load and check the filings | Query and govern the tables |
| --- | --- | --- |
| Databricks | Keep the originals in object storage. Publish [Delta tables](https://docs.databricks.com/aws/en/getting-started/concepts) and run [dbt in Lakeflow Jobs](https://docs.databricks.com/aws/en/jobs/how-to/use-dbt-in-workflows). | Query on a SQL warehouse. Use [Unity Catalog](https://docs.databricks.com/aws/en/data-governance/unity-catalog/data-lineage) to trace tables and columns. |
| Snowflake | Load staged files with [COPY INTO](https://docs.snowflake.com/en/sql-reference/sql/copy-into-table) and schedule [dbt with tasks](https://docs.snowflake.com/en/user-guide/data-engineering/dbt-projects-on-snowflake-orchestration). | Query in [Snowsight Workspaces](https://docs.snowflake.com/en/user-guide/ui-snowsight/workspaces). Grant access through [roles](https://docs.snowflake.com/en/user-guide/security-access-control-overview) and use [Snowsight lineage](https://docs.snowflake.com/en/user-guide/ui-snowsight-lineage) on Enterprise Edition or higher. |
| Google Cloud | [Load Parquet from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-parquet) into BigQuery. Recreate the worksheet reconciliation as a [Dataform assertion](https://docs.cloud.google.com/dataform/docs/test-data). | Run [GoogleSQL](https://docs.cloud.google.com/bigquery/docs/running-queries), grant access with [IAM](https://docs.cloud.google.com/bigquery/docs/control-access-to-resources-iam), and enable [lineage in Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/use-lineage). |

These are design examples. Each would require platform-specific SQL, identity, and deployment work. Whichever platform runs the build, retain the source archive, report ID, worksheet, line, and column. Automated lineage can identify an upstream table, while those coordinates identify the original amount.

## How would this work on Databricks?

In [datavibes](../site/catalog.html?group=medallion&panel=lineage), select **Medallion** in the catalog or click a layer badge beside a table name. The [medallion architecture](financial.md#the-medallion-architecture) describes the work performed on a record. Switch to **Release** to see which product published it. Both views preserve the SQL name and the current draft.

| Release | Silver · records and links | Gold · measures and comparisons |
| --- | ---: | ---: |
| Hospital finance | 8 | 5 |
| Medicare claims | 13 | 7 |
| Inpatient history | 5 | 6 |
| Care settings | 4 | 1 |
| Medicare evidence | 4 | 0 |
| Total | 34 | 19 |

Bronze preserves original source files and capture receipts locally. The typed worksheet mirror `warehouse.financial_cells` belongs to Silver. Gold includes `warehouse.financial_ranking`. The offline ZIP separately labels 459 selected worksheet values `bronze.worksheet_cells`. Its three schema names describe that smaller projection.

I built [datavibes](https://github.com/fenerty/datavibes) to try a [Databricks SQL editor](https://docs.databricks.com/aws/en/sql/user/sql-editor/) workflow in a browser. The [embedded build](../config/datavibes.lock.json) uses its editor markup, syntax highlighting, results grid, charts, query plan, and base styles. POA:SE supplies the warehouse connection, evidence links, read-only controls, the Jobs pane, and the dbt replay. The six browser tasks run SQL in DuckDB-Wasm. Only the recorded runs came from the full datavibes workspace. The [release checks](runbook.md#refresh-the-embedded-datavibes-editor) build the editor and local dbt importer from the same official commit. Visitors load all editor assets from the publication. The workspace follows the [Databricks typography guide](https://brand.databricks.com/) and uses the fonts, control sizes, and theme colors from [design system 2.0.21](https://www.npmjs.com/package/@databricks/design-system/v/2.0.21). We bundle [DM Sans](../site/vendor/dm-sans-license.md) and [DM Mono](../site/vendor/dm-mono-license.md) locally. The build verifies both font files and their licenses.

| Here | Enterprise counterpart |
| --- | --- |
| The live catalog groups tables by release. Use `warehouse.financial_ranking` online or `gold.financial_ranking` in the offline ZIP. | [Catalog Explorer](https://docs.databricks.com/aws/en/catalog-explorer/) can expose tables registered in Unity Catalog with a three-part name such as `poa_se.gold.financial_ranking`. |
| **Columns**, **Sample data**, and **Lineage** show types, row definitions, and reviewed table relationships. Links include checks and cohort restrictions. | An enterprise team could publish Delta tables and use platform lineage, ownership, and access controls. Here the relationships are curated from the build code. |
| [The editor](../site/catalog.js) runs DuckDB-Wasm against Parquet on the live site or SQLite against the portable snapshot. | The [Databricks SQL editor](https://docs.databricks.com/aws/en/sql/user/sql-editor/) can run queries on a SQL warehouse. A production deployment would need compute, identity, and governance. |
| [Project files](../site/catalog.html?panel=files) includes verified source files, with line numbers, search, downloads, and source hashes. | A [workspace browser](https://docs.databricks.com/aws/en/workspace/workspace-browser) lets teams navigate shared code. The public reader here is read-only. |

## Query every table locally

From the repository root, use the Python environment with DuckDB, the three parent releases, and the retained care setting inputs. Run `python -B -m pipeline.local_workspace --open`. Without `--open`, the command prints a private browser address. Keep the terminal open while querying. Press Ctrl+C to stop the session and remove its temporary copy. The GitHub checkout and offline review ZIP omit the original analytical releases, so they cannot start this mode by themselves.

The [local application](https://github.com/fenerty/poa-se/blob/main/pipeline/local_workspace.py) validates the three manifests and the pinned care setting inputs, materializes a temporary DuckDB database, and compares every row count. It binds to a random loopback port and serves the same editor with a single `warehouse` schema. Each query runs on a separate read-only connection with external access disabled. The local path is temporary and private. Never share it or expose this server externally.

| Selected release | Physical tables | Rows across tables | Local Parquet bytes |
| --- | ---: | ---: | ---: |
| Financial · 594e952b3ec457b4 | 13 | 3,203,250 | 36,897,811 |
| Medicare · ea7a36c7fa228737 | 20 | 3,214,070 | 30,909,585 |
| Inpatient history · fe51b73094277b21 | 11 | 3,492,446 | 84,389,315 |
| Care settings · 1f78aa31cf99b6da | 5 | 2,100,567 | Built from CSV and JSON |
| Medicare evidence · 52b20140953dd1b8 | 4 | 431,342 | Built from CSV and ZIP |
| Total | 53 | 12,441,675 | 152,196,711 |

These are storage counts. The rows include overlapping claims summaries, source cells, lookup records, and analysis outputs. For example, this DuckDB query counts only disclosed provider and diagnosis rows in the calendar series.

```sql
SELECT year, COUNT(*) AS published_groups, SUM(discharges) AS visible_stays
FROM warehouse.inpatient_service
GROUP BY year
ORDER BY year
```

The private session includes the five fields withheld from the public export. All 53 public tables can be queried online without starting the local server. The [public Parquet projection](public-fields.md) includes the care setting tables and totals 191,753,813 bytes. Anyone can download the static files, so access restrictions must be applied before export.

## Rebuild and verify

With the reviewed releases available, run `python -B -m unittest discover -s tests -p test_warehouse_metrics.py`. It compares the browser SQL with all 1,372 groups and checks individual reports, the Maine scenarios, annual Medicare figures, and research choices. Set `POA_PYTHON` to the project Python interpreter and run `node tests/national-metrics.cjs` to compare four measures under three inclusion rules across every group (16,464 results).

For the offline ZIP, run `python -B -m pipeline.catalog --verify` to compare every exported byte with the warehouse. A deliberate refresh runs `python -B -m pipeline.catalog`. Review the new rows, metadata, and digest before changing the reviewed hash in the builder. Update all affected expectations. The [reconciliation tests](../tests/test_catalog.py) check calendar totals, one-to-one dates, Maine scenarios, and all eight fiscal hypotheses independently in SQLite. The release selector checks the three parent IDs and pinned hashes without requiring local archives.

Run `python -B -m pipeline.workspace --verify` to compare every displayed source file to its original bytes. After a source change, rebuild with `python -B -m pipeline.workspace`. The portable builder repeats the comparison against its allowlist. Run `node tests/catalog.cjs` and `node tests/workspace.cjs` in the source checkout with Playwright available. Set `MOC_SITE` to a staged site directory to test the offline copy. Check the packaged [entry point](../site/catalog.html) and match the [hosted checksums](https://apf.fyi/poa-se/checksums.json) separately after publication.

The full offline catalog and file browser require about 22.2 MB before compression, or 6.6 MB with local gzip, including the shared runtime. No remote runtime, credentials, or application server are required. The bundled [sql.js](https://github.com/sql-js/sql.js) 1.17.0 inline WebAssembly build and [MIT license](https://github.com/fenerty/poa-se/blob/main/site/vendor/sql-js-license.md) are unmodified files from the [npm package](https://registry.npmjs.org/sql.js/-/sql.js-1.17.0.tgz). The portable builder pins their SHA-256 hashes.

The offline SQLite editor allows one read-only SELECT or WITH statement, 50 columns, 16,000 characters of SQL, and five seconds of execution per run. Stop discards the worker. The grid, chart, and CSV use the first 200 rows. Sort explicitly for a repeatable order. CSV leaves null fields empty and protects text that looks like a spreadsheet formula. Import identifiers as text. Drafts stay in memory while switching examples. No visitor SQL is placed in a URL, sent to a service, or executed against the original warehouse.
