# Present on Admission: Standard Error

**Project identity** — Austin Fenerty · `poa-se`. [GitHub Pages](https://apf.fyi/poa-se/) uses the approved A3 monogram and tagline, “A second opinion on U.S. healthcare data.”

[Start here](site/explore.html) · [National financial integrity](site/national.html) · [Provider profiles](site/profile.html) · [Financial integrity](site/integrity.html) · [Loma Linda](site/signals.html) · [Leadership timeline](site/events.html) · [County needs](site/community.html) · [Shared reporting over time](site/transitions.html) · [Explore the Atlas](site/index.html) · [Form 990 explorer](site/mission.html) · [Provider history](site/history.html) · [Research Lab](site/study.html) · [Build tracker](site/tracker.html) · [Field guide](site/guide.html) · [Runbook](docs/runbook.md)

> “No margin, no mission.” — [Sister Irene Kraus, Daughters of Charity National Health System](https://trustees.aha.org/how-boards-can-encourage-philanthropy-benefit-hospitals-and-communities)

A healthy margin can support care, investment and resilience. Our question is how financial capacity translates into benefits for patients and communities. Neither a surplus nor a loss settles that question. We will show positive, negative and inconclusive findings with the same care.

Present on Admission: Standard Error investigates how American hospitals earn, spend and report money. A hiring team should be able to spot a pattern on a map, inspect one hospital and reproduce the result from a source record. Add a dataset only when a specific investigation needs it.

## Six ways to explore the evidence

| Experience | What a visitor can do |
| --- | --- |
| Atlas | Move through historical maps and compare state trends with the national baseline. |
| Hospital Explorer | Follow one hospital’s filings, income statements, reporting periods and exclusions. |
| Research Lab | Define comparable groups, run analyses and see how assumptions affect the answer. |
| Funding Explorer | Trace reported research transfers to recipients and registered trials. |
| Investigations | Read one reproducible study per quarter, including findings that challenge the original hypothesis. |
| Engineering Observatory | Inspect source versions, checks, coverage, release history and recovery after failed updates. |

## Delivery sequence

### 1. Establish the financial baseline · Complete locally

How often do hospitals report losses on patient services yet finish with positive net income? The local DuckDB warehouse holds 86,212 reports from 14 annual [CMS editions](https://data.cms.gov/provider-compliance/cost-reports/hospital-provider-cost-report/api-docs), 2011–2024. The Atlas separates short-term and critical access hospitals across all 50 states and DC. The tracker and guide document the pipeline and comparison rules.

**Exit check** — Rebuild from pinned CSVs, reconcile all 1,456 state and national groups independently, verify Parquet exports and trace a map result to its source rows. Replaying unchanged inputs must preserve the selected release.

**Verified** — The [release drill](docs/verification.md) passed and the [publisher monitor](docs/monitor.md) checked the live catalog and all 14 files without changing the release. The public site uses a static release. Monthly checks are staged as a workflow template.

### 2. Connect hospitals to nonprofit organizations · Local investigations and monitoring pilot

**Reporting boundaries.** [Compare campuses](site/campus.html) across all 14 CMS summary editions. Of 52 exact financial groups, 19 enter a combined two-type comparison more than once and two repeat within a state, type and year. Fifteen of 19 have common-filer support. Keep the filed results visible. Compare deduplication with exclusion and replay the models by evidence strength. The [revision study](site/editions.html) found 46 of 49 older groups retained the same amounts and membership in paired 2011–21 reports.

**Leadership coverage.** [Geisinger](site/events.html?q=Geisinger#register) adds 12 reviewed notices across six provider numbers to the original 25. [Newsroom discovery](site/news.html) is separate. Two public directories supplied 604 dated URLs and 12 candidate notices. A Monday workflow is prepared, with human review before a selected update. Unattended hosting remains unverified.

**Local release · Whose community?** [Patient origins](site/origins.html) uses the 2024 CMS Hospital Service Area file and Census geography. In a fixed sample of 444 hospitals, 106 poverty estimates move at least one percentage point. None of 30 exploratory model differences clears the family-wide threshold. [PHC4](docs/phc4.md) and [HRSA 340B](docs/340b.md) test fiscal and registration boundaries. Both remain separate from the regressions.

**Local release · Who uses the numbers?** [Trace eight reports](site/trace.html) into research inputs, reconstruct 12 calendar totals and test a published ranking. Study inclusion is unresolved. The [agent pilot](docs/agent-triage.md) validates responses to the news collector. The chosen repository name is `poa-se`. The [public edition](https://apf.fyi/poa-se/) serves the reviewed extracts. See [delivery](docs/delivery.md#portfolio-address) for the release process. Automated collection is separate.

**Next investigations.** Validate the largest geographic shifts against same-period sources. Seek one versioned study sample or replication file that can establish exact use of a flagged amount. Review the first newsroom recommendation. Compare a second 340B edition only after defining which registration change would matter. Keep the first visit focused on Geisinger and one traceable downstream consequence.

**The Price of Tax Exemption — Where America’s Nonprofit Hospitals Invest Their Resources**

How much of reported community benefit comes from financial assistance versus unreimbursed Medicaid costs? How does that mix vary with financial performance and executive compensation?

**Delivered** — The [TY 2024 explorer](site/mission.html) links 1,392 of 3,788 listings to same-period financial reports, up from 895. Of 2,278 returns, 1,043 have at least one matched CCN and 840 reach 311 historical systems. The [evidence review](site/mission.html#coverage) separates 278 preliminary FY 2025 reports, excludes ownership conflicts and checks against a held-out directory. The comparison includes 1,333 qualifying filings, 1,102 with one listing and 480 one-to-one financial pairs. [CEO pay](site/mission.html#pay) reconciles across two schedules for 909 returns, of which 563 qualify for the benefit comparison. Ten additional roles were verified against original XML. [Methods](docs/mission.md) document timing, repeated roles and the limitations of the checks.

**Historical identities** — The [ownership explorer](site/history.html) reconciles 779 reported transactions with 14 years of cost reports. Six linked listings have events inside their fiscal periods. The [16 provider reviews](docs/identity-reviews.md) retain the automated QIES exceptions with documented context.

**First study** — The [Research Lab](site/study.html) tests seven primary relationships and six secondary comparisons, including two measures of heart failure outcomes. Same-role compensation recurs across 189 of 563 filings. Among the 197 hospitals with both role evidence and qualifying prior periods, adding pay, a recorded system indicator and prior margin reduced the estimated shared-role margin difference from 10.19 to 0.01 percentage points. [Methods and caveats](docs/study.md) separate planned tests from that follow-up.

**Longitudinal follow-up** — The [annual panel](site/transitions.html) joins tax years 2009–2024 to dated reporting sites. Of 12,888 reconciled CEO observations, 2,816 share a name, positive total and five components within year. Beginning with 2012 title evidence, the first observable switches occur in 2013. Sixty-seven filings mark first appearances, but only 20 support full margin pairs. [Review of 40 public returns](docs/transition-reviews.md) found no precise local appointment dates. These are reporting changes. [Results](docs/transitions.md) show missingness, extreme observations and limitations.

**Delivery** — [Overview](site/explore.html), sitewide hospital lookup, an on-demand 16-year archive, outcome explorer and [source ledger](site/tracker.html#longitudinal) are available locally. The [portable edition](docs/delivery.md) targets offline review, with a verified asset list and no source database dependency.

**Investigation** — The [Loma Linda trace](docs/watch.md) reconciles the 2014 cost report to its underlying cells, a prior version, separate California records and the nonprofit return. Of 23,400 reports with testable line 27 values, only Loma Linda exactly repeats a same-side subtotal. A broader screen finds four one-year margin spikes. The national comparison remains unchanged. The interface supports three additional sensitivity views.

**Role dates** — A [register of 25 records](docs/leadership-events.md) separates 17 position dates, three agreement or affiliation dates and five notices with unknown starts. These cases were reviewed selectively and cannot support a national estimate of leadership effects.

**County needs** — [Three annual series](docs/community.md) provide 43,999 county-years. The 2024 comparison covers 451 hospitals across 374 counties. All three adjusted intervals include zero. Inspect the estimates and the matching gaps before drawing conclusions.

**Financial integrity** — The [three follow-up cases](site/integrity.html) reconcile 11 Medicare reports to 494 worksheet cells. The [state and national tests](docs/integrity.md) separate the filed numbers, omission and illustrative classification changes. Hawaii’s critical access results are especially sensitive. None of the three reports enters the shared reporting analysis. Excluding Loma Linda separately moves the matched margin estimate from +3.80 to −0.60 points. Both intervals include zero. Original study releases stay selected.

**National financial integrity** — The [ten-rule screen](docs/national.md) reaches 86,216 reports with 578 additions to the previous list. [Profiles](site/profile.html) cover 7,131 provider numbers. The [revision study](docs/revisions.md) pairs 67,210 earlier reports with the same provider and fiscal period for FY2011–21 and separates the sparse FY2022 snapshot. [Study replay](docs/sensitivity.md) tests two levels of exclusion. The [on-demand monitor](docs/financial-monitor.md) checks current ZIP metadata, supports byte verification and compares candidate projections before promotion.

**External evidence** — The [case review](docs/proof.md) covers all 16 reports added to the six earlier exact matches. The state tables for Maine and the district audits for three Louisiana years reconcile four reports. Braxton requires a two-entry scenario. Eight reports have supporting figures and three have evidence about the reporting entity or period alone. The original CMS amounts remain visible in every case.

**Margin reversals** — Removing every broadly flagged report changes the sign of pooled patient-service margin in 46 of 1,344 state, hospital type and year groups. In 40, one report can change the sign on its own. Six require a combination. The focused rules alone reverse two groups. The [methods](docs/proof.md) explain the different populations and the effect of changing the annual movement threshold.

**Demo** — Start with the [national dashboard](site/explore.html). Compare [Maine’s repeated subtotal](site/proof.html?report=800403) with [Braxton’s $2 residual](site/proof.html?report=811195). Toggle the flagged report for [Pennsylvania critical access hospitals](site/reversals.html?case=PA-CAH-2024) and compare the omission with keeping the hospital under a different revenue definition. For a change between CMS editions, inspect [South Nassau’s revised allowance](site/profile.html?ccn=330198&report=813015).

**Next** — Recheck the same fiscal periods when CMS publishes revisions. Prioritize facility-level evidence for unresolved cases, including the pharmacy treatment at Braxton and the scope of the Florida group accounts. Keep the dated decisions with each release. Expand independent appointment evidence, assess pre-trends and add annual follow-up as public releases mature. Keep the ownership and filing-coverage checks in place. Revisit the FY 2025 preview when complete financial data are available.

**Exit check** — Reconcile totals to filings, publish unmatched coverage, and demonstrate that a multi-hospital return enters each comparison once. Repeat the analysis on single-hospital filers.

### 3. Test a clinical question · Historical heart failure pilot available

Two [CMS heart failure measures](docs/clinical_history.md) now span 15 reporting windows each. Five readmission pairs and nine mortality pairs qualify for the first longitudinal comparison. Neither supports a statistical test. A prospective design and SEP-1 ingestion remain planned. Pilot quarterly [CMS sepsis care data](https://data.cms.gov/provider-data/topics/hospitals/measures-and-current-data-collection-periods). Test whether financial trends coincide with changes in documented completion of the SEP-1 care bundle. Align exact periods, preserve suppression flags and avoid treating overlapping annual windows as independent quarters.

**Exit check** — Save the hypothesis, cohort, exclusions and analysis before testing. Publish sample sizes, uncertainty, sensitivity to hospital size and ownership, and a reproducible comparison among continuously reporting hospitals. Describe associations without assigning cause.

### 4. Follow research funding · Planned

Start with one annual [Open Payments](https://www.cms.gov/openpayments) research release. Retrieve only referenced [ClinicalTrials.gov](https://clinicaltrials.gov/data-api/about-api) records and preserve their retrieval dates.

**Exit check** — Reconcile dollars before and after linking. Report match rates by record count and dollars for trial identifiers (NCT) and hospital identifiers (CCN), separately and together. A reported transfer alone cannot establish a trial’s budget.

### 5. Examine consolidated accounts · Selected comparisons available locally

The [shared statement cases](docs/proof-network.md) show why a result can appear under several provider numbers. [Florida](docs/proof-state.md#florida) compares one hospital with the larger group after eliminations. A systematic comparison of public company SEC filings and private system audits remains planned. Record the entities consolidated in each financial statement.

**Exit check** — Trace each figure to a filing, page and period. Explain scope differences before comparing system and hospital accounts. Leave unsupported allocations unresolved.

## Research beyond hospital records

The [source library](site/guide.html#proposals) gives every proposal a publisher, vintage, unit of observation, link, limitation and testable question. Each addition must improve an investigation or demonstrate a specific engineering capability. Keep it on the backlog until then.

| Sequence | Study | Engineering demonstration |
| --- | --- | --- |
| Establish comparable groups | Check ownership changes and system affiliation. Compare similar hospitals using USDA rurality. | Versioned CCN and county links, many-to-many safeguards and denominator checks |
| First outside data | Compare hospital salary growth with BLS county wages. Show patient revenue in nominal and CPI-adjusted dollars. | Align calendar quarters and monthly price indexes to fiscal periods. Preserve data revisions. |
| Community benefit | Investigate changes in charity care alongside Census population, estimated uninsured rates and poverty. | Keep estimation intervals and geographic vintages. Separate changes in population from changes in hospital activity. |
| Later experiment | Examine bad debt after local unemployment rises or inpatient days after a FEMA disaster declaration. | Lock pre-event windows, deduplicate declarations and disclose missing observations and potential confounders. |

Use verified county codes for the correct period. Treat county conditions as context for a hospital location. Patient catchment areas and causal effects require additional evidence. For the first outside pilot, test linkage in one state, reconcile the hospital counts before and after joining, then decide whether the match coverage and update cost justify national expansion.

## Keep it manageable

Allow gigabytes where they answer a named question. Estimate the compressed download, expanded data, temporary space and annual growth before adding a large source. Prefer selected columns, incrementally archived editions and small browser extracts. Reassess designs that trend toward terabytes. Avoid collecting all nonprofit XMLs, all price files or an unbounded trial history by default.

Target **under $10 per month for hosting** and **under one hour per month for routine upkeep**. Research time is separate. Serve static releases and run batch jobs on demand. No hosted refresh is active. Plan monthly checks for nonprofit amendments and linked trial snapshots, quarterly clinical releases and operator filings, and annual financial and research files with revision checks. Defer expansion when upkeep exceeds budget.

CMS assigns files by [fiscal start date](https://resdac.org/articles/creation-fiscal-year-cost-report-files). Keep actual dates and snapshot versions. [CMS can revise prior years](https://www.cms.gov/data-research/statistics-trends-and-reports/cost-reports/hospital-2552-2010-form), so a reconstructed trend may differ from what was available at the time. Preserve each prior release, review changes, and update the guide and tracker together.

## Parallel project · Claim Replay

Build an independent training simulator with entirely synthetic claims, remittances, reversals and corrections. Keep its identifiers, storage, builds and releases separate from Present on Admission: Standard Error. Require a balanced ledger after every scenario and zero duplicate payments on replay.
