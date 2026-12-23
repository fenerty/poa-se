# Can one healthcare warehouse answer several questions?

Austin P. Fenerty · Present on Admission: Standard Error · Local assessment, 22 December 2026

[Project plan](../PLAN.md) · [Selected editions](../site/tracker.html) · [Financial coverage SQL](../warehouse/financial_coverage.sql) · [Checks](../tests/test_warehouse_readiness.py)

**Two local releases now work together.** The [financial briefing](../site/financial.html) uses `594e952b3ec457b4` for its dashboard, ranking and study replay. [Medicare claims](../site/claims.html) uses `ea7a36c7fa228737`, with that financial release as its parent. Both use the same provider numbers and fiscal periods. Their measures retain separate populations. The inventory below records the starting point and remaining research opportunities.

## What is already here

These are local, selected inputs and analytical outputs. The public site serves compact extracts. The rows below overlap. Adding their counts would count some filings several times.

| Area and edition | What works today | What another analysis still needs |
| --- | --- | --- |
| [Financial atlas](verification.md) · `8444ff6172dc2394` | DuckDB and Parquet hold 86,212 CMS summary reports for file years 2011–24. The [eligibility SQL](../warehouse/reports.sql) keeps 61,603, with reasons for every exclusion. The 1,372 groups cover states and national totals. | Use [the shared tables](financial.md#data-contract) for new analyses. Keep the original eligibility rules visible when comparing snapshots. |
| [National statements](national.md) · `4646dd7c92d5eb2a` | The [extractor](../pipeline/statements.py) retains 86,216 reports. The shared release exposes 2,941,625 current G-2 and G-3 cells with source coordinates. | An exact worksheet link requires the same edition and report. Preserve absent, zero and text entries distinctly. |
| [Medicare archives](medicare.md) · `abe1c2248db71041` | Six Parquet tables hold 15 editions, 92,299 filings and 967,098 selected S-3 cells. The filing index comprises 86,216 current records plus 6,083 observations from an earlier FY2023 archive. Every current national statement matched the filing index on year, report, provider, and both dates in the local check. | Link the existing statement rows to the correct edition. Retain the earlier archive as a separate observation. Extending the financial cell history to earlier editions requires separate coverage checks. |
| [Provider relationships](relationships.md) · `2d1ddc8f2fa14366` | Thirteen tables preserve dated locations, ownership, enrollment, NPI, system, tax and wage evidence. The provider-period table covers 6,109 current FY2023 reports. | Reuse the 2023 controls. Require dated support before using a relationship in another period. A location, tax filer and system can each include several providers. |
| [Wage reconciliation](reconciliation.md) · `66b6c3550ed70067` | Five tables trace 119 differences in the comparison of 3,007 numeric wage records. The existing [attachment function](../pipeline/reconciliation.py) also attaches both parent releases. Together these three releases expose 24 tables. | Adapt this parent verification and row-level reconciliation pattern to financial measures. Keep wage edits separate from payment effects. |
| [Publication audit](publication.md) · `58b185d3a41fecc5` and [charge audit](ancillary.md) · `7cd01484055bd1d0` | The publication join retains all 64,375 NASHP rows, including 1,765 without a matching period. National charge checks retain department-level evidence and separate alternative explanations. | A common register should connect each publication to its source family, edition, measure, cohort, observations, corrections and scenarios. |
| [Tax filings](mission.md) · `41ff039c56e6d39d`, [study](study.md) · `3ef3f3ddf1a2c047` and [county context](community.md) · `9071ddb025718a51` | Separate outputs already hold 2,278 filings, 3,788 facility listings, 480 study pairs, clinical measures and 86,212 report-to-county decisions. | Keep the filing as the financial unit. Reuse the dated links and exclusion reasons. Prevent a one-to-many listing join from multiplying benefit dollars. |
| [Discharge origins](origins.md) · `bbd3bb2d51b6107c` | The claims layer now exposes 1,156,701 provider–ZIP rows, 146,995 with disclosed counts, plus county weights and contributions. | Keep geographic estimates separate from service payments. The origin file includes applicable Medicare Advantage activity. |
| [Medicare inpatient payments](claims.md) · `ea7a36c7fa228737` | CY2024 provider totals cover 6,904,504 discharges. The 145,879 disclosed provider and diagnosis-group records cover 4,952,481. | Retain 138 providers without detail. Review the one case in which disclosed volume exceeds the provider total. |
| [Payment models](payments.md) and [Arizona audit](retirement.md) | The shared model retains FY2017 MedPAR volume separately from FY2019 payment rules. | Keep the hypothetical change and observed payments separate. A settlement requires its own evidence. |

### What can be connected safely?

I compared the Atlas summary with the national statement extract in both directions. First require file year, the six-character provider number and both fiscal dates. Pair only unique periods. Then compare the report IDs. The existing [production rule](../pipeline/national_rules.py) also requires the IDs to agree. The wider pairing here is a diagnostic. It does not change that rule or automatically replace any value.

| CMS file year | Summary rows | Statement rows | Same ID | Different ID | At least one of four amounts differs |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2011 | 6,152 | 6,152 | 6,143 | 9 | 0 |
| 2012 | 6,227 | 6,227 | 6,206 | 21 | 0 |
| 2013 | 6,248 | 6,248 | 6,221 | 27 | 0 |
| 2014 | 6,250 | 6,250 | 6,228 | 22 | 0 |
| 2015 | 6,258 | 6,258 | 6,228 | 30 | 0 |
| 2016 | 6,211 | 6,211 | 6,176 | 35 | 0 |
| 2017 | 6,175 | 6,175 | 6,129 | 46 | 0 |
| 2018 | 6,161 | 6,161 | 6,072 | 89 | 2 |
| 2019 | 6,125 | 6,125 | 6,009 | 116 | 3 |
| 2020 | 6,060 | 6,060 | 5,627 | 433 | 2 |
| 2021 | 6,058 | 6,058 | 5,783 | 275 | 6 |
| 2022 | 6,069 | 6,069 | 5,720 | 349 | 7 |
| 2023 | 6,109 | 6,109 | 5,146 | 963 | 11 |
| 2024 | 6,109 | 6,113 | 4,339 | 1,768 | 34 |
| **Total** | **86,212** | **86,216** | **82,027** | **4,183** | **65** |

The four amounts are net patient revenue, total operating expense, patient-service income and overall net income. Missing differs from zero. All same-ID pairs agree on these fields. Of the 4,183 different-ID pairs, 4,118 agree and 65 differ. This finding identifies comparisons to review. It cannot establish which edition was correct or why the fields changed.

- **Keep both sides.** Two summary and six statement records have no exact period counterpart, all in 2024. Provider 452068 starts August 1, 2024 in both files but ends August 31, 2025 in one and July 31, 2025 in the other. A provider-and-year join would obscure that difference.
- **Keep the denominator.** Of 61,603 eligible summary reports, 58,019 have the same ID and 3,584 have another ID for the period. Among these, 62 differ on the three patient-service fields in the [existing comparison](investigations.md#california). Adding overall net income gives 63. The additional case is CCN 161366, reports 817294 and 839675. Its net income differs while the patient-service measures agree.
- **Test the consequence.** The [LAC+USC example](investigations.md#california) moves California’s 2018 short-term pooled margin across zero between snapshots with the same 248 reports by period. The dates describe the same periods in both calculations. The comparison says nothing about a decline over time.

## First build acceptance test

**Use one selected release to answer three questions.** All three checks below now pass on the [local financial release](financial.md). The comparison above remains an independent check against its two original projections.

1. **Which hospital led?** Replay all ten published Maine revenues against the 6,069 summary records. Keep the $6,025,809,731 ten-hospital checksum unchanged through linking. Preserve both IDs for Portland and St. Joseph. The [published and state pairs](research-trace.md) give opposite leads, a $999,803,288 swing. The comparison alone does not establish the publisher’s input vintage.
2. **Can the same row change an executive measure?** Keep all 17 eligible short-term Maine reports from the 2022 file, including two with different worksheet IDs. Revenue totals $6,783,996,949 and service income totals $67,672,867. The ratio of sums is +1.00%. [Eastern Maine 800403](eastern-maine.md) has $1,179,340,387 at G-2 column 1 on lines 18 and 27.02, numeric records 7,399,690 and 7,399,694. Subtract one occurrence from both totals with deductions and expenses fixed. The ratio becomes −19.83%. This local arithmetic test keeps the population fixed. It is separate from the state accounts and from omitting a report.
3. **Would a later download reproduce a published figure?** The [Health Affairs comparison](investigations.md#health-affairs) reproduces ten patient-care profit amounts with the July 2015 FY2013 archive and seven with the October 2026 edition. Reuse the G-3 rows and edition handling. Implement the paper’s lines 3 minus 4 plus 23 explicitly. The original authors’ precise input and full sample remain unverified.

Test a new question by adding an analytical query and its expected result. If it requires another parser for an existing file, a second provider dictionary or a copy of a dashboard formula, the shared layer has more work to do.

## How to build the shared layer

| Component | Implementation and exit test |
| --- | --- |
| Release manifest | Reference the existing release IDs, source hashes, schema and transformation versions. Read the Atlas receipt from its selected manifest. Verify the statement projection against the revisions lock. Attach the deepest required Medicare release once. Reject a stale parent before calculating anything. |
| Financial relationships | Start from the [coverage query](../warehouse/financial_coverage.sql). Store both IDs, original row numbers, dates, match status and reviewed decision. Keep ambiguous candidates unpaired. Reconcile row counts, nonmissing counts and dollar sums separately for each side and edition. |
| Worksheet evidence | Read selected coordinates from the existing statement projection. Emit one numeric observation per edition, report, worksheet, line and column. Preserve original text, member and row separately. Check an exact cell against the locked ZIP. Leave absent values absent. |
| Measures and populations | Keep source values immutable. Store the definition, units, date basis, eligible population, exclusions, numerator, and denominator. Distinguish the ten ranked hospitals from the state cohort. Give source comparisons, omission and digit tests separate scenario IDs. |
| Analysis and delivery | The [California comparison](../warehouse/financial_gold.sql) and [origins estimates](../warehouse/claims_origins.sql) run from local analytical inputs. Each briefing receives a checked projection. Reconcile the rows before extending the comparison. |
| Orchestration | Verify parents before building each child. Reconcile the ordered exports before selection. Reuse identical releases. The financial, claims, and history selectors update separately, so verify the financial ID recorded in the claims manifest before staging. Incremental rebuilding by affected output remains proposed. |

**Enterprise translation.** The local implementation uses Python, DuckDB, Parquet and static delivery. A proposed Databricks deployment could map the dependencies to Lakeflow Jobs, typed tables to Delta, analytical views to Databricks SQL and table or column lineage to Unity Catalog. Preserve source-row evidence and explicit total checks in the model. Demonstrate portability by running the same small cohort and a rejected duplicate join before describing any cloud implementation as deployed.

## A research program that reuses the warehouse

Maintain a common publication register. For each candidate, record the author, outlet, link, publication and retrieval dates, archived version, precise statement or table, public evidence of reach and a decision it could affect. Rank by consequence, reproducibility and independent evidence. A large citation count can prioritize a question. It cannot validate a method.

| Review step | What the reviewer should be able to inspect |
| --- | --- |
| Reproduce | Original source edition, study period, sample rules, exclusions, measures, units, estimate and uncertainty. Record full, partial or unavailable reproduction. |
| Trace | Which source records entered the calculation, which were only eligible and which cannot be identified. Group republished copies under the same source family. |
| Cross-check | Compare independent accounts, instructions and adjacent years at the same scope. Test competing explanations, including benign ones. |
| Challenge | Change one assumption. Show the effect on membership, totals and the decision. Keep exploratory checks distinct from prespecified tests. |
| Conclude | Show what stands, what is sensitive, what remains unknown and the smallest decisive next check. Preserve subsequent corrections with their dates. |

Use [Maine](research-trace.md) for a ranking, [Holy Family](investigations.md#one-zero) for a published dashboard, [Scripps](ancillary.md#which-side-is-wrong) for charges versus payment inputs and [staffing](staffing.md) for a regression whose interpretation needs scrutiny even when all reported statistics reproduce. The masked staffing data cannot support a new named-hospital link. The existing news pilot tracks leadership announcements and remains inactive.

### Claims and financial reporting

The [Arizona reconstruction](retirement.md) uses 146,607 FY2017 MedPAR cases, FY2019 rates and an auditor-supplied alternative wage index. It models $11.52 million of potential additional base payments prevented, 95.3% outside the originating hospital. This calculation cannot establish payments received or isolate the pension component.

**CY2024 results.** The [claims bridge](../warehouse/claims_bridge.sql) keeps 1,207 aligned providers, 1,667 with offset dates and 170 without an eligible match. Among the aligned reports, just 29 Title XVIII discharge counts equal the provider-file volume. Check population definitions before interpreting differences. Across the two Maine hospitals the Medicare payment gap narrows from $2,603 to $1,144 per discharge under common weights for 84 shared diagnosis groups. [Review the four comparisons](claims-methods.md) before attributing the difference to case mix.

**Expanded coverage.** [Inpatient history](inpatient-history.md) repeats the comparisons across twelve years and links a distinct fiscal archive to the [study replay](claims-research.md). Reconcile code revisions, changing coverage and provider identity before comparing years. For Turning Point Hospital (`110209`), provider row 810 reports 539 stays while service rows 40,627–40,629 sum to 540. Preserve both, withhold the coverage ratio and check whether the mismatch persists in another edition. The existing observation cannot establish why the counts differ.

Never combine separate hospital-by-ZIP and hospital-by-diagnosis aggregates to invent a distribution of patients. Use a separate synthetic companion for individual claim events. Keep the warehouse’s empirical results independent of it.

## Reproduce the coverage check

In the full local environment, from the repository root, run

```sh
python -B -m unittest tests.test_warehouse_readiness -v
```

The first type of check uses small fixtures with a tied key, differing dates, zero and missing amounts. The retained-file check verifies both input hashes, preserves row counts and financial totals, checks match groups and checks the Maine cohort. It skips if the retained Parquet inputs are absent. To inspect the comparisons by CMS file year after the hash checks, run the following in Python from the same directory.

```python
from pathlib import Path
import duckdb

with duckdb.connect(":memory:") as db:
    db.read_parquet("data/releases/8444ff6172dc2394/reports.parquet").create_view("atlas_reports")
    db.read_parquet("data/raw/national/reports.parquet").create_view("statement_reports")
    db.sql(Path("warehouse/financial_coverage.sql").read_text(encoding="utf-8")).create_view("pairs")
    db.sql("""
        SELECT file_year, count(atlas_id) AS summaries, count(statement_id) AS statements,
               count_if(pairing = 'same_id') AS same_id,
               count_if(pairing = 'different_id') AS different_id,
               count_if(service_fields_differ OR net_income_differs) AS differing_amounts
        FROM pairs GROUP BY file_year ORDER BY file_year
    """).show()
```

Use the [release runbook](runbook.md#patient-origins-and-downstream-use) for the complete review. These local checks do not select a release, publish a site or run a scheduled collector.
