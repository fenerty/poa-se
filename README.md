<img align="right" width="86" src="site/mark.svg" alt="POA">

# Present on Admission: Standard Error

**A second opinion on U.S. healthcare data.**

[Austin P. Fenerty](https://apf.fyi/) · Healthcare data engineering · Python, DuckDB, SQL and Parquet

[Explore the portfolio](https://apf.fyi/poa-se/) · [National dashboard](https://apf.fyi/poa-se/site/dashboard.html) · [Data lineage explorer](https://apf.fyi/poa-se/site/observatory.html#lineage)

## Which Maine hospital earned more patient revenue?

A published ranking put Eastern Maine **$338 million ahead** of Maine Medical Center. Maine’s hospital accounts put it **$662 million behind**.

I matched all ten published revenue figures to individual Medicare records. Two lines on Eastern Maine’s worksheet each contributed the same $1.18 billion to gross revenue. Counting it once brought net patient revenue within **$1** of the state figure.

The other hospital’s $179.5 million difference remains open. The Medicare snapshot postdates the ranking, so the matches alone cannot establish which file the publisher used.

[Compare the two sources](https://apf.fyi/poa-se/site/trace.html#pair) · [Replay the ten matches](https://apf.fyi/poa-se/site/observatory.html#maineMatch) · [Inspect the matching code](pipeline/research_trace.py#L118) · [Check the arithmetic](docs/research-trace.md#which-hospital-led)

## How I built the Medicare warehouse

I preserved **15 archive editions, 92,299 filings and 967,098 worksheet cells**. A filing keeps its original report number, fiscal dates, source file and row. Each release records the code and file checksums needed to reproduce it.

At the University of Washington, a later cost report omitted **$34,505,484 and 221,660 hours** of physician administration. Six Medicare wage releases retained the entry. I traced all 119 discrepancies in the comparison to individual worksheet lines. The arithmetic identifies what changed. Whether a payment was wrong is a separate question.

[![The lineage explorer follows two Medicare sources to the University of Washington's $34,505,484 difference. Line 15 explains the full amount.](docs/medicare-lineage.png)](https://apf.fyi/poa-se/site/observatory.html#lineage)

| Engineering question | Decision | Implementation and tests |
| --- | --- | --- |
| What if a build fails halfway through? | Validate a candidate before switching the selected release. Reuse an identical build. | [Release selection](pipeline/medicare.py#L260) · [Failure tests](tests/test_medicare.py) |
| Can a shared identifier merge two hospitals? | Keep facility, enrollment and filing identifiers separate. One NPI led to Sanford hospitals in two states. | [Provider matching](warehouse/relationships.sql) · [Identity tests](tests/test_relationships.py) |
| Would a refresh miss a revision? | Compare four update rules on 6,079 paired filings. Status and receipt date missed 459 cost changes. | [Comparison SQL](warehouse/wage_comparison.sql) · [Try the rules](https://apf.fyi/poa-se/site/observatory.html#refresh) |
| Does each difference add up? | Check wages and wage-related costs separately, preserve missing cells and reconcile signed changes in cents. | [Calculation](pipeline/wage_bridge.py#L119) · [Reconciliation tests](tests/test_reconciliation.py) |

## Try another question

- [Geisinger](https://apf.fyi/poa-se/site/origins.html) · Why did the gap in area poverty shrink from 3.60 percentage points to 0.01 when I used patient origins?
- [Arizona](https://apf.fyi/poa-se/site/retirement.html) · Why would 53 other hospitals have received 95.3% of a modeled payment increase that auditors helped prevent?

## Run the checks

After cloning `main`, open `site/explore.html` in a browser. The interactive portfolio runs offline. The publisher links require internet access.

**Start with Python 3.12.** These checks use only the standard library. They verify the dashboard figures, detect mismatched releases and compare the code in the explorer with the selected source files.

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

For this release, **347 tests passed** in a clean checkout. The other 87 require retained sources or build outputs. **All 434 passed** in the full build environment. The public checks include the ten ranking matches against 6,069 records and all 119 wage reconciliations.

For the offline browser suite, use Node.js with Playwright and Chromium installed.

```sh
node tests/browser.cjs
```

The [runbook](docs/runbook.md#test-a-source-checkout) covers setup, full-source checks and release verification. [Medicare rebuild instructions](docs/medicare.md#reproduce-locally) list the inputs for the warehouse.

</details>

## What’s in the repository

`main` contains the source, tests, source inventories and selected public extracts. [GitHub Pages](https://github.com/fenerty/poa-se/tree/gh-pages) serves a smaller release. Original downloads, private working files and analytical databases stay outside the repository. The historical path `data/raw/cases/trace.json` holds a [generated worksheet extract](pipeline/case_trace.py) for four providers. The monitoring templates are inactive.

[Methods](https://apf.fyi/poa-se/site/guide.html) · [Sources & checks](https://apf.fyi/poa-se/site/tracker.html) · [Release manifest](https://apf.fyi/poa-se/checksums.json) · [Map source](config/geography.lock.json) and [license](site/states.js)
