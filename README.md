<img align="right" width="86" src="site/mark.svg" alt="POA">

# Present on Admission: Standard Error

**A second opinion on U.S. healthcare data.**

[Austin P. Fenerty](https://apf.fyi/) · Healthcare data engineering · Python, DuckDB, SQL, and Parquet

[Explore the warehouse](https://apf.fyi/poa-se/) · [Open datavibes](https://apf.fyi/poa-se/site/catalog.html) · [Open the Dashboard](site/financial.html#dashboard) · [Follow the Medicare payments](site/claims.html)

## Can we trust the healthcare numbers behind a decision?

I built a warehouse that lets you question a hospital ranking, test the effect on a statewide margin, and trace the result to the original filing. Then follow the same two Maine hospitals into Medicare’s inpatient claims data and see how much the mix of services changes a payment comparison.

The selected local [financial release](docs/financial.md) `594e952b3ec457b4` and [claims release](docs/claims.md) `ea7a36c7fa228737` share one set of provider and period checks. The warehouse runs locally. [Compare the same controls](docs/catalog.md#how-would-this-run-in-the-cloud) on Databricks, Snowflake, and Google Cloud.

## Can you reproduce the result?

[Could a one-line join mix up hospital results?](https://apf.fyi/poa-se/site/paired.html?demo=joins&v=rosters2) I recreated a documented conversion in R. Across the 12 measures selected in the first test, the revised join fits May better on average, and the earlier join fits August better. Only 851 of 28,514 August intervals [match both published endpoints](docs/interval-join.md) with the earlier conversion. The original production build remains unverified.

[What if we put low-volume hospitals back in order?](https://apf.fyi/poa-se/site/paired.html?demo=roster&v=rosters2) Try 1 to 24 cases per added entry. For joint complications, the mixed scenario raises exact matches from 30 to 117. For readmissions after joint replacement, they fall from 96 to 18. The [placement check](docs/roster.md) separates the effect of a longer list from the location of the gaps.

[Why did mortality and readmissions split?](https://apf.fyi/poa-se/site/paired.html?demo=widths&v=rosters2) Follow the [25-case rule through the published CMS programs](docs/interval-width.md), then compare simulated and published interval widths. Try heart failure and bypass surgery.

[How many hospital comparisons might change?](https://apf.fyi/poa-se/site/paired.html?demo=withdrawals&v=rosters2) CMS withdrew confidence intervals and comparisons for 18 measures. In the August 2026 archive, I found intervals for 17. I held each hospital’s score fixed and estimated new intervals from May’s data. **1,699 of 35,197 rate comparisons change** after rounding. Including excess days in acute care brings the [combined estimate](docs/withdrawal.md) to 4,842 comparisons across 2,351 reporting IDs. Three CMS packages share an edited R notebook. Could we [adjust away the suspected error](https://apf.fyi/poa-se/site/paired.html?demo=order&v=rosters2)? Compare the two orderings, reverse tied scores, and [check the assumptions](docs/withdrawal-order.md). The production cause and official corrections remain unknown.

[Why did 1,706 comparisons disappear?](https://apf.fyi/poa-se/site/paired.html?demo=quality&v=rosters2) CMS withdrew hip and knee complication intervals while every published hospital rate stayed put. The [interval replay](docs/benchmark.md#how-many-hospital-labels-might-move) estimates 31 labels would move under an earlier precision pattern. Try the historical check before trusting that estimate. You can also change the [Medicare enrollment assumption](https://apf.fyi/poa-se/site/paired.html?demo=enrollment&v=rosters2), or [rank spending at standardized prices](https://apf.fyi/poa-se/site/paired.html?demo=spending&v=rosters2).

[Did the missing inpatient joint replacements move outpatient?](https://apf.fyi/poa-se/site/paired.html?demo=outpatient&v=rosters2) Medicare’s national count of inpatient discharges in group 470 fell by 450,436 between 2017 and 2024. CMS reports 317,419 hospital outpatient hip and knee replacement services in 2024, equivalent to **70.5% of that decline**. Compare the [hospital files](docs/outpatient-sources.md) with [surgeons’ bills](docs/psps.md). An operation can appear in both. These summaries cannot trace individual patients or reproduce the payment study across settings.

[Does the payment gap hold up over time?](https://apf.fyi/poa-se/site/paired.html?demo=years&v=rosters2) At the same 100-stay cutoff, the FY2014 gap survives a geographic adjustment. By calendar 2024, the observed gap and the comparison using equal state shares point in opposite directions. Explore each year and [check the populations and methods](docs/claims-research.md#does-the-payment-gap-hold-up-over-time).

[Replay the Medicare study](https://apf.fyi/poa-se/site/paired.html?demo=medicare&v=rosters2). What happens if every discharge gets equal weight? The same 458,259 stays give a hypothetical payment difference of $57.2 million instead of the published $70.5 million. Move the volume cutoff, compare the financial matches, and check the calculation in SQL. Neither estimate establishes what Medicare would save by moving patients.

[Try the Maine simulator](https://apf.fyi/poa-se/site/paired.html?demo=maine&v=rosters2). I found the same $1.18 billion on two lines in Bangor’s filing. Switch from **As filed** to **Count once**. Bangor falls from first to second on the published list, and the combined patient-service margin for Maine’s 17 eligible short-term hospitals falls from +1.00% to −19.83%. That’s a reason to ask the hospital about those two lines. The original figures stay intact.

Choose **Query plan** to see where DuckDB spent time during a measured rerun in your browser. Choose **Trace the filing** and **Play trace** to follow the revenue from the original summary row through the worksheet checks to the dashboard.

**Could a duplicate leave revenue unchanged?** Open [the Maine revenue check](https://apf.fyi/poa-se/site/catalog.html?panel=job) in **Jobs**. Choose **Run now**, then **Repeat one cell**. Trace the failed check to report 800403, inspect the SQL, and choose **Repair run**. A full rerun checks all six tasks. The exercise leaves the dashboard and source filing unchanged.

On wide screens, the [homepage](https://apf.fyi/poa-se/) opens the analysis on the left and a larger datavibes workspace on the right. Select **Combined margin** to run the model with your filters. **Matches** means the SQL reproduced the dashboard value. The Maine investigation shows why a filing can still be wrong. Continue from the Medicare study to [Bayonne’s billing](https://apf.fyi/poa-se/site/paired.html?demo=bayonne&v=rosters2), [hospital income](https://apf.fyi/poa-se/site/paired.html?demo=income&v=rosters2), **Medicare cross-checks**, the [profit replication](https://apf.fyi/poa-se/site/paired.html?demo=profit&v=rosters2), and the [California surplus](https://apf.fyi/poa-se/site/paired.html?demo=california&v=rosters2). Back restores the study selection. The [hospital studies](docs/hospital-studies.md) include a [national markup comparison](docs/markup-study.md). Switch between the [published and independently selected hospitals](https://apf.fyi/poa-se/site/paired.html?demo=markup&v=rosters2) to compare what they billed with what Medicare paid.

On phones and tablets under 1,100 CSS pixels wide, the [homepage](https://apf.fyi/poa-se/?v=jobs1) opens on **Analytics**. Tap a figure to see its SQL in **Engineering**. Tap **Analytics** to return to the same spot. Your selections and edits stay in place. **Next** and **Back** move between chapters in the active tab. Tap the step counter to jump ahead. If you open an investigation directly, **Home** takes you back to that same homepage.

The catalog groups the 53 tables by release or [medallion layer](https://apf.fyi/poa-se/site/catalog.html?group=medallion&panel=lineage). DuckDB-Wasm reads the [public fields](docs/public-fields.md) from Parquet as needed. The selected edition’s 12,441,675 stored rows overlap across analyses.

Select the file count beside the result to open **Query details**. Switch between **SQL editor** and [Project files](site/catalog.html?panel=files) to inspect 48 files covering SQL, dbt tests, Python, and R. The offline ZIP includes the care settings summary, Medicare cross-checks, and calculation code. On the live site, DuckDB runs the query against Parquet in your browser. The [workspace guide](docs/catalog.md) explains which calculations started in Python and how the offline edition works.

With the retained releases, run `python -B -m pipeline.local_workspace --open` for all 53 tables in a private DuckDB session. The [local application](https://github.com/fenerty/poa-se/blob/main/pipeline/local_workspace.py) requires the original build environment. No local service is required to use the public website.

## What changes when each stay gets equal weight?

[Recreate a $70.5 million study estimate](site/claims.html#research), then use discharge weights on the same hospitals. The hypothetical falls to $57.2 million. The [inpatient history](docs/inpatient-history.md) adds separate FY2011–17 and CY2013–24 series, 38,594 provider-years, and a financial match by exact dates. Read the [study shortlist](docs/claims-research.md) or [run the Maine check with dbt](dbt/README.md).

## Which Maine hospital earned more patient revenue?

A published ranking put Eastern Maine **$338 million ahead** of Maine Medical Center. Maine’s hospital accounts put it **$662 million behind**.

I matched all ten published revenue figures to individual Medicare records. Two lines on Eastern Maine’s worksheet each contributed the same $1.18 billion to gross revenue. Counting it once brought net patient revenue within **$1** of the state figure.

The other hospital’s $179.5 million difference remains open. The Medicare snapshot postdates the ranking, so the matches alone cannot establish which file the publisher used.

[Compare the two sources](https://apf.fyi/poa-se/site/trace.html#pair) · [Replay the ten matches](https://apf.fyi/poa-se/site/observatory.html#maineMatch) · [Inspect the matching code](pipeline/research_trace.py#L118) · [Check the arithmetic](docs/research-trace.md#which-hospital-led)

## How much more does Medicare pay per discharge in Portland?

**$2,603 more than in Bangor** across the two hospitals’ 2024 Original Medicare inpatient populations. Restrict the comparison to the 84 diagnosis groups both hospitals disclose and the gap narrows to $1,568. Apply the same discharge weights and it narrows again to **$1,144**. The shared groups cover 67% of Bangor’s discharges and 57% of Portland’s. The result alone cannot establish which hospital is more efficient.

The [claims comparison](site/claims.html) separates Medicare’s share from total payments and billed charges. The [source checks](docs/claims-methods.md) explain why one hospital has 540 discharges in the detailed rows and 539 in the provider file. I kept both counts and withheld its coverage percentage.

## How I built the Medicare warehouse

I preserved **15 archive editions, 92,299 filings, and 967,098 selected S-3 worksheet cells**. The financial layer adds 2,941,625 current G-2 and G-3 cells. The claims layer links calendar years to actual fiscal dates. Of 3,044 providers in the 2024 inpatient file, only 1,207 had an eligible financial report covering precisely the same dates.

At the University of Washington, a later cost report omitted **$34,505,484 and 221,660 hours** of physician administration. Six Medicare wage releases retained the entry. I traced all 119 discrepancies in the comparison to individual worksheet lines. The arithmetic identifies what changed. Whether a payment was wrong is a separate question.

[![The lineage explorer follows two Medicare sources to the University of Washington's $34,505,484 difference. Line 15 explains the full amount.](docs/medicare-lineage.png)](https://apf.fyi/poa-se/site/observatory.html#lineage)

| Engineering question | Decision | Implementation and tests |
| --- | --- | --- |
| What if a build fails halfway through? | Validate a candidate before switching the selected release. Reuse an identical build. | [Release selection](pipeline/medicare.py#L260) · [Failure tests](tests/test_medicare.py) |
| Can a shared identifier merge two hospitals? | Keep facility, enrollment, and filing identifiers separate. One NPI led to Sanford hospitals in two states. | [Provider matching](warehouse/relationships.sql) · [Identity tests](tests/test_relationships.py) |
| Would a refresh miss a revision? | Compare four update rules on 6,079 paired filings. Status and receipt date missed 459 cost changes. | [Comparison SQL](warehouse/wage_comparison.sql) · [Try the rules](https://apf.fyi/poa-se/site/observatory.html#refresh) |
| Does each difference add up? | Check wages and wage-related costs separately, preserve missing cells, and reconcile signed changes in cents. | [Calculation](pipeline/wage_bridge.py#L119) · [Reconciliation tests](tests/test_reconciliation.py) |

## Try another question

- [Geisinger](https://apf.fyi/poa-se/site/origins.html) · Why did the gap in area poverty shrink from 3.60 percentage points to 0.01 when I used patient origins?
- [Arizona](https://apf.fyi/poa-se/site/retirement.html) · Why would 53 other hospitals have received 95.3% of a modeled payment increase that auditors helped prevent?

## Run the checks

For local review, open `site/financial.html` in a browser and continue to `site/claims.html`. The [earlier overview](site/explore.html) remains available. The interactive portfolio runs offline. Publisher links require internet access.

**Start with Python 3.12.** These checks use only the standard library. They verify the dashboard figures, detect mismatched releases, and compare the code in the explorer with the selected source files.

```sh
python -B -m pipeline.portfolio_inputs --verify
python -B -m unittest discover -s tests -p "test_portfolio_inputs.py" -v
```

<details>
<summary>Run the full Python suite and browser tests</summary>

From the repository root in a fresh Python 3.12 virtual environment, run

```sh
python -m pip install -r requirements-audit.txt
python -B -m unittest discover -s tests -v
```

The public checks include ten ranking matches against 6,069 records and 119 wage reconciliations. Some tests require retained source files or Parquet exports and report a skip in a source-only checkout. With those inputs available, run `python -B -m pipeline.financial --verify` followed by `python -B -m pipeline.claims --verify` to rebuild and compare both releases without switching the selected versions.

For the offline browser suite, use Node.js with Playwright and Chromium installed.

```sh
node tests/browser.cjs
```

The [runbook](docs/runbook.md#test-a-source-checkout) covers setup, full-source checks, and release verification. [Medicare rebuild instructions](docs/medicare.md#reproduce-locally) list the inputs for the warehouse.

</details>

## What’s in the repository

`main` contains the source, tests, source inventories, and selected public extracts. [GitHub Pages](https://github.com/fenerty/poa-se/tree/gh-pages) serves a smaller release. Original downloads, private working files, and analytical databases stay outside the repository. The historical path `data/raw/cases/trace.json` holds a [generated worksheet extract](pipeline/case_trace.py) for four providers. The monitoring templates are inactive.

[Methods](https://apf.fyi/poa-se/site/guide.html) · [Sources & checks](https://apf.fyi/poa-se/site/tracker.html) · [Release manifest](https://apf.fyi/poa-se/checksums.json) · [Map source](config/geography.lock.json) and [license](site/states.js)
