# Reader experience and delivery

The [homepage](../site/financial.html) introduces Present on Admission: Standard Error through a working warehouse. At 1,100 CSS pixels or wider, the analysis opens on the left and datavibes takes the larger pane on the right. The [six finance chapters](../site/financial.html#dashboard) lead into [Medicare](../site/claims.html), covering inpatient volume, diagnosis groups, cost-report comparisons, and a payment simulation. Each chapter uses a verified, read-only projection.

The [earlier investigation](../site/explore.html) compares a published Maine ranking with state accounts. Follow the [two hospitals](../site/trace.html#pair) or [replay the ten matches](../site/observatory.html#maineMatch). The earlier overview’s map passes the selected state, year, hospital type and exclusion rule to the full dashboard. A second comparison links to [Geisinger’s patient origins](../site/origins.html). The [labor investigation](../site/labor.html) checks 20 published figures in two editions. Verify the [release register](../site/tracker.html#research-trace) separately on each deployment.

The [hospital finance dashboard](../site/dashboard.html) opens directly from the main navigation. Its four labeled links lead to the financial atlas, hospital profiles, ownership history and nonprofit tax filings. The map shows the share of hospitals that lost money on patient care. The trend divides total patient-service income by total net patient revenue. A single large hospital can move that ratio even when most hospitals report losses. Change the location, hospital type, fiscal year or exclusion rule and inspect the denominator alongside the result.

The [state comparisons](../site/reversals.html) isolate the 46 state, hospital type and year combinations where omitting all flagged reports changes the sign of the pooled margin. The [external evidence review](../site/proof.html) checks 16 reports against public records. Only Eastern Maine also appears among the 147 flagged reports in the state comparisons. Four of the 16 reconcile to an outside figure, eight have numerical support, three establish only the reporting scope and one remains an illustrative scenario. A sensitivity result alone cannot establish a filing error.

The [national investigation](../site/national.html) connects the screening rules to a searchable report list and a comparison of file editions. The [provider profile](../site/profile.html) loads the selected provider’s records from disk. The [financial cases](../site/integrity.html) show the filed result, the effect of omission and a specific accounting scenario. The [atlas](../site/index.html) retains its original report links and eligibility rules.

## How to choose a path

The [Maine simulator](../site/paired.html?demo=maine) opens the fourth finance chapter directly. The stack guide opens Maine’s dbt test in the current datavibes session on desktop. On a phone, tap a margin figure in **Analytics** to open the calculation in **Engineering**. The charts use the released figures immediately, even offline. The hosted editor independently reproduces both answers from the warehouse. In the ZIP, SQLite verifies the margin and the chart reorders the published list from the release.

The [Medicare study replay](../site/paired.html?demo=medicare) starts at the paper’s FY2014 payment comparison. Both editions carry a compact chart input from the reviewed hospital records and show the fiscal and calendar comparisons separately. Pages checks either edition against the hospital rows in DuckDB-Wasm. The ZIP has only FY2014 hospital rows in SQLite. For CY2014 it opens the model source, with no fiscal query substituted.

The [filing trace](../site/financial.html#lineage) starts with the original report in every scenario. Play, pause, or select any medallion layer manually. The hosted **Query plan** measures a second run of the latest successful SQL. The ZIP and the optional private workspace omit that control.

The desktop homepage embeds the [paired presentation](../site/paired.html) in `iframe#presentation`. **Hide intro** and the three view controls preserve the working documents, filters, and drafts. The chapter picker jumps directly to a dashboard, investigation, or lineage example. The introduction’s stack comparison opens the same guide as Help in datavibes.

Below 1,100 CSS pixels, the same player opens on **Analytics** and offers **Engineering** as a second tab. Switch back to **Analytics** to resume reading. The player preserves selections, drafts, and scroll position across tab changes. **Next** and **Back** change chapters in the active tab. At wider sizes, **Side by side** shows both panes together. **Home** on a standalone investigation returns to this shared introduction. Older compact links also open the current layout.

The [case library](../site/library.html) presents four worked examples. [Engineering](../site/observatory.html) connects worksheet records to filings, provider relationships, SQL and checks. It loads the FY2022 summary only when a visitor requests a Maine replay. Search the [full index](../site/library.html?topic=all) for every study and tool. The URL preserves search and topic.

The dashboard, atlas and provider profiles serve different questions. The dashboard tests inclusion rules. The atlas compares definitions and preserves eligibility details. Profiles show the longitudinal record of a single provider. The [Methods page](../site/guide.html) and [Sources & checks page](../site/tracker.html) open the requested topic, including saved links to sections and source records.

## How to use it

1. On the dashboard, select **Load Maine** to see 2022 short-term hospitals. Compare the share reporting a loss with the pooled margin. Open [Eastern Maine report 800403](../site/profile.html?ccn=200033&report=800403) and follow the [state reconciliation](../site/national.html#maine).
2. In the [Maine reversal](../site/reversals.html?case=ME-STH-2022), omit one report at a time. Compare the result with the [external evidence for Eastern Maine](../site/proof.html?report=800403). The [review methods](proof.md) explain the difference between sensitivity and reconciliation. In the [Madonna example](proof-network.md), three provider numbers share one hospital-wide result.
3. Use the [research archive](../site/library.html?topic=archive) for both CEO comparisons. The [2024 study](../site/study.html) examines differences across hospitals. The [longitudinal study](../site/transitions.html) examines changes around a reporting event. The [Loma Linda investigation](../site/signals.html) shows why one extreme report matters to that second analysis.
4. Use **Find hospital** or the slash key to search by name, city, state or provider number. The index uses each provider’s latest eligible report. Follow [ownership](../site/history.html) for historical names and [role dates](../site/events.html) for independent appointment records.
5. Follow the [engineering walkthrough](portfolio.md) and [tracker](../site/tracker.html#proof) for source editions, capture dates, checksums and validation. The [Methods page](../site/guide.html#proof) explains how to interpret the flags.

## Design choices and free references

| Principle | Local implementation | Reference |
| --- | --- | --- |
| Reduce competing choices | Start with one comparison. Explain each destination and link directly to it. | [Impeccable design guidance](https://impeccable.style/) |
| Preserve the selected case | Place the case list beside the evidence on wide screens and stack them on narrow screens. Retain the chosen outcome and identifiers in the URL. | [Google adaptive list and detail layouts](https://developer.android.com/develop/adaptive-apps/guides/list-detail) |
| Explain the pattern in words | Show headline, units, denominators, signed changes and uncertainty. Provide text and individual records alongside chart marks. | [Apple Human Interface Guidelines for charts](https://developer.apple.com/design/human-interface-guidelines/charts) |
| Keep precise quantities accessible | Offer exact annual counts in a table with row and column headers and local scrolling. | [US Web Design System tables](https://designsystem.digital.gov/components/table/) |
| Support keyboard and touch | Use native controls and dialog focus handling, visible focus, Escape dismissal, and generous touch targets on major actions. | [W3C target size guidance](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) |

No design resource is loaded remotely by a page. The white masthead pairs a compact, single-color [POA monogram](../site/mark.svg) with the complete publication title. The O borrows the shape of lowercase sigma. The [tab icon](../site/favicon.svg) uses the same shape. Both omit the small subscript for legibility. Cobalt highlights selections and links. Navy headings, a white masthead and orange chart accents carry through the atlas, research and source pages. Color supplements explicit labels. Desktop browser tests emulate narrow viewports. They cannot establish formal accessibility conformance, physical-device performance or screen reader usability.

## Portfolio address

[Present on Admission: Standard Error](https://apf.fyi/poa-se/) pairs the A3 monogram with “A second opinion on U.S. healthcare data.” The [source repository](https://github.com/fenerty/poa-se) maintains code, tests, source locks and selected extracts on `main`. The site’s Source code links open that repository. The [`gh-pages` branch](https://github.com/fenerty/poa-se/tree/gh-pages) contains only the reviewed static edition. Compare its [checksum manifest](https://apf.fyi/poa-se/checksums.json) with the staged copy before treating a release as live. GitHub Pages [inherits the user domain](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/about-custom-domains-and-github-pages) without a custom domain in this repository.

For every release, run `python -B -m pipeline.pages OUTPUT_DIR` from the project root with a new destination. The [release checks](runbook.md#refresh-the-embedded-datavibes-editor) try official datavibes main, validate Maine with its dbt importer, and exercise both editions in a browser. If an update fails, the same checks run against the saved revision. Review the selected commit and any warning. Include changes to the lock, both vendor files, and catalog URLs in the source commit. Build the ZIP after selection so it uses the same editor. Staging leaves deployment separate.

Use `python -B -m pipeline.pages OUTPUT_DIR --reproduce` only for an offline copy of the selected files. This skips the upstream, dbt, and browser checks. The [Pages builder](https://github.com/fenerty/poa-se/blob/main/pipeline/pages.py) starts with the same verified assets as the offline ZIP. It adds the public Parquet files and browser runtime, checks the three release IDs against the dashboard releases, and writes a separate checksum manifest. It reads back every staged file. A missing or changed input stops the build.

The root opens the warehouse homepage. The earlier overview remains at `site/explore.html`. Keep the separate dashboard at `site/dashboard.html` and the historical atlas at `site/index.html`. Preserve the relative links and `.nojekyll`. With Playwright available, set `POA_RELEASE` to the staged directory and run `node tests/project-path.cjs` and `node tests/warehouse-browser.cjs`. Deploy only the approved output to the Pages branch. Verify the root, Medicare chapters, rankings, map, profiles, résumé links, warehouse queries, and release checksums following a deployment.

The two collection definitions under `workflows/` are inactive examples. A static publication does not enable unattended refreshes. Raw inputs, local workspaces and private notes remain excluded.

## Publication investigations

The portfolio includes [Holy Family](../site/holy-family.html), the [profitability replay](../site/profitability.html) and [California](../site/california.html). Their shared browser evidence is loaded by those pages and the tracker. The original dashboards, reports and archives stay local. The [methods](investigations.md) include the edition checks.

## Delivery model

On Pages, the [Maine job](catalog.md) opens with a recorded datavibes run. Both layouts defer DuckDB-Wasm and Parquet until a visitor requests a calculation. The margin query uses about 8.4 MB of Parquet for `financial_reports` and `financial_pairs`. The job adds one 2022 worksheet partition for about 9.9 MB total plus the engine. **Query details** reports the worker’s mounted files, including cached inputs. The metadata counts all rows in those files. The engine can scan fewer.

Select **Combined margin** beside datavibes and verify **Matches** against the released percentage. Compare the expression under **Project files**, then return to **SQL editor** and confirm the draft and result remain. Confirm that **Home** from a standalone investigation and a legacy compact bookmark both restore the embedded presentation. Exercise both layouts in both delivery formats. Version changed styles, scripts, and data to avoid mixed releases.

### Which files can a visitor query?

The Pages builder marks the hosted landing page, Medicare chapters, and [catalog](https://apf.fyi/poa-se/site/catalog.html) with `poa-warehouse`. It removes the SQLite snapshot, engine, and offline queries from Pages. The [hosted editor](catalog.md) downloads pinned DuckDB-Wasm files from `site/duckdb/` and selected Parquet files from `site/warehouse/`. The [field review](https://github.com/fenerty/poa-se/blob/main/docs/public-fields.md) records publication decisions. Every hosted file is publicly downloadable, including fields outside the five-row previews. Keep local session data, original archives, and analytical databases out of both builds.

The staging report gives the total site size and separate byte counts for the engine and data. The builder checks GitHub's [1 GB site limit](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) and [100 MiB individual file limit](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github). Budget for the **100 GB monthly soft bandwidth limit** by measuring actual transfers on a first visit and a repeat query. Include the rest of the site, crawlers, and direct downloads. GitHub can rate-limit requests. Reassess hosting if frequent large scans or repeated releases drive up transfer volume or branch history.

### Offline review

Extract the entire ZIP and open `START.html` in a browser. Keep the folders together so scripts, maps and records can load locally. No server or database is required. The review edition includes the interactive site, documentation, evidence registers, source locks, release manifests and selected code and tests. The original PDFs, returns, workbooks, national input archives and analytical databases remain with the full project. Publisher links need internet access. Full pipeline replays use the original workspace.

The package includes the selected proof manifest and `drivers.csv` together under `data/proof/<id>/`. The CSV lists each omitted report in the 46 groups that changed sign. Import provider numbers and report IDs as text to preserve leading zeros. The summary for a group repeats on each member row. Count each group once when reporting group totals. The larger national source export stays with the full project.

To rebuild from the full project root, run `python pipeline/portable.py`. The builder checks the selected evidence release against its national parent, browser data, calculation inputs and report table. It also checks every selected provider file against the national manifest. It writes a ZIP under `data/delivery/` and reads each archived entry back to verify its bytes. The ZIP includes `checksums.json` with the SHA-256 digest of every other entry. Original document verification requires the source captures in the full project.

Hospital search loads its index on first use. Provider profiles use the first two characters of the Medicare provider number to select a file. The historical pay archive groups annual records into 16 files loaded by organization. For future hosting, retain versioned targets for bookmarked evidence and serve them with compression. Monitor delivery size and hosting costs as new editions are added.
