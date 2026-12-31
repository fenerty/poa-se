# Present on Admission: Standard Error

**A second opinion on U.S. healthcare data.**

Austin P. Fenerty · [Start here](site/financial.html) · [Medicare claims](site/claims.html) · [Sources & checks](site/tracker.html)

## Can we trust the healthcare numbers behind a decision?

**Direction adopted 22 December 2026.** Show how one healthcare warehouse supports executive analysis, original investigations, and independent checks of published research. Follow the same Maine hospitals from their financial reports to a second decision about Medicare payments. The [warehouse review](docs/warehouse-readiness.md) distinguishes the working local releases from proposed research.

**The hiring goal**

> “Austin could build our healthcare data platform, understand what goes into it, and recognize when the conclusions coming out of it are wrong.”

**Engineering comes first.** Give a hiring team a warehouse they can test. Let them follow one filing into a dashboard, introduce a fault in a copy, see which check stops it, and verify the recovery. Use the analysis to show why the engineering decision matters. Keep population selection, fiscal periods, exposure weights, replication, and uncertainty visible.

## What to build next

**Could the revenue total be right while the pipeline is wrong?** Engineering now opens with [the Maine job](#could-a-bad-refresh-reach-the-dashboard) on the [updated editor](#which-datavibes-build-should-we-use). Next, package the editable project, use [a second edition](#why-did-20-records-become-36) to demonstrate a backfill, and follow with [the Databricks implementation plan](#how-would-we-run-this-on-databricks). Keep monitoring inactive.

### What the current walkthrough must preserve

**Can a reviewer reproduce a headline?** Start with the [executive dashboard](site/financial.html#dashboard). Select a figure and run the model’s own SQL with the same filters against the public warehouse. Use the adjacent SQL editor and [Project files](site/catalog.html?panel=files) tabs to compare the result with the highlighted source without losing edits. Show where a final calculation comes from Python or JavaScript. Keep Back and Next fixed across both paths.

**Can we trust the data?** Ask why records disagree when the math in the CMS file checks out. Invite the reader to follow a figure through the warehouse and run the SQL. Keep the dbt test with the filing and the stack guide. Keep the full masthead for direct visitors. The [homepage](site/financial.html?v=jobs1) opens the analysis on the left and a larger datavibes workspace on the right at 1,100 CSS pixels or wider. Center each introduction over its pane and balance the supporting copy across two lines. Center the opening margin example and the cloud comparison over the page. Keep both panes in place while either guide is open. Save the repeated amount for the filing and preserve the direct simulator bookmark. A small engineering sketch assembles three database layers once and highlights a row in the top table. A blue signal and a teal return signal travel between the panes in a continuous eight-second loop. Show the finished drawing immediately when readers prefer reduced motion. Keep the space between the panes free of source and destination labels. Let readers hide the introduction, expand either pane, and jump between chapters without losing drafts. Keep **Side by side** for widths of 1,100 CSS pixels or more. Below that threshold, start on **Analytics** and defer the query engine until needed. Honor the last tab selected while the dashboard loads. Tapping a figure opens its SQL in **Engineering**. Preserve selections, drafts, and scroll position when switching tabs. Keep **Next** and **Back** in the active tab as readers change chapters. Direct links to the [presentation](site/paired.html) offer **Home** to return to the same start page. Retire the separate preview and keep older bookmarks working.

**Does the 2014 finding travel?** [Across years](site/paired.html?demo=years&v=rosters2) now compares all seven fiscal and 12 calendar files from inpatient release `fe51b73094277b21`. Retain every reporting DRG 470 hospital, fix the cutoff at 100, and separate geographic coverage from differences in state weights. Inspect the 2023 boundary and the 2024 reversal. The [outpatient comparison](site/paired.html?demo=outpatient&v=rosters2) checks whether the size of the inpatient decline is consistent with a change in care setting.

**Where did the joint replacements go?** Care settings release `1f78aa31cf99b6da` adds five tables. The [facility records](docs/outpatient-sources.md) cover 12 years of inpatient geography and ten years of outpatient geography and hospital totals. Between 2017 and 2024, national inpatient group 470 lost 450,436 discharges. The 317,419 outpatient hip and knee services in 2024 equal 70.5% of that decline. Compare [surgeon billing](docs/psps.md) independently across inpatient hospitals, outpatient departments, and surgery centers. Keep the 100-stay payment study inpatient until hospital-level procedure counts and comparable payments are available.

**Why did 1,706 hospital comparisons disappear?** The [quality investigation](site/paired.html?demo=quality&v=rosters2) matches 4,790 records from August 13 and September 30, 2026, covering April 2023–March 2025. All 1,706 published rates and case counts stayed the same when CMS withdrew the intervals and labels. The [CMS R code](docs/benchmark.md) reveals a change to how it matches uncertainty estimates to hospitals. The August production version remains unknown.

**How many labels might change?** The [interval replay](warehouse/interval_replay.sql) applies May’s relationship between case volume, rate, and precision to August. With one decimal place, 31 labels change in this scenario. An earlier check disagrees with eight May labels. Keep the [six scenarios](site/interval-data.js) separate from official results. Local edition `c874c82acb78ecc5` reuses the same Silver tables.

**Did the problem extend beyond joint replacements?** The [cross-measure replay](site/paired.html?demo=withdrawals&v=rosters2) covers all 18 measures in the CMS notice. Of these, 17 have August intervals to test. Hybrid hospital-wide readmission has none. With May 2026 as the reference, the rounded scenario changes 1,699 of 35,197 rate comparisons across 1,173 reporting IDs. The separate [excess days model](docs/edac.md) changes 3,143 of 8,292 comparisons. Together, [4,842 comparisons change across 2,351 IDs](docs/withdrawal.md). Keep the 779-label gap between national totals and disclosed hospital records outside the estimate. Local edition `1b9b5dd62da3cec5` preserves the [scenario results](site/withdrawal-data.js).

**Where does the CMS investigation stop?** Keep the [withdrawal check](docs/withdrawal.md) as an optional example of a release check. The same scores and case counts survived while 43,489 hospital-measure intervals disappeared. A pipeline that checks only rates would miss the change. Pause further simulations. The [roster experiment](docs/roster.md) reduced average error while matching fewer intervals exactly. Reopen the cause analysis if CMS supplies the production revision, corrected intervals for the same cohort, or an explanation that we can test.

**Why the mortality and readmission split?** [Compare the intervals](site/paired.html?demo=widths&v=rosters2). Local edition `6f3c490246e236f7` checks all 28,514 August intervals, plus a cross-edition comparison for 26,533 matched hospital-measure pairs. The simulated average widened on all 12 measures. Both CMS code packages use the same sampling routine. The [trace](docs/interval-width.md) distinguishes reporting rules from sampling. Verify the production revision and same-cohort results before attributing an error.

**Do low-volume hospitals help?** [Move the case-count slider](site/paired.html?demo=roster&v=rosters2). Local edition `09157748b5872d1e` adds 12,636 positions and still tests 28,514 August intervals. Across 12 measures, the mixed scenario lowers mean error by 15.7% but matches 122 fewer pairs. Most of the gain survives shuffling the positions. Keep both results and the [limitations](docs/roster.md) together on Pages and in the ZIP. Verify the production cohort before drawing a conclusion about the code.

**Can we reproduce both endpoints?** [Compare the two joins in R](site/paired.html?demo=joins&v=rosters2) against the same 12 August measures. Local edition `2d6741690c89fa92` uses 4,500 resamples per measure and release. In August the earlier conversion has lower average error than the revised one on all 12, but matches only 851 of 28,514 interval pairs. In May the revised join wins all 12. Keep stroke separate and remember that the original selection used August widths. Seek the [production revision and a same-cohort rerun](docs/interval-join.md#how-to-request-the-original).

**Could the same code explain the pattern?** The three CMS R packages share a modeling notebook. In the [order check](docs/withdrawal-order.md), 12 of 14 August rate measures track score rank more closely than each hospital’s own modeled uncertainty. The [interactive check](site/paired.html?demo=order&v=rosters2) shows how removing a curve in provider order consumes a median 73.1% of variance under rank assignment and 0.5% under own assignment. Three rates favor rank in the remaining detail. Reversing ties adds a marginal fourth. Keep the full comparison and the residual check separate. Verify the production revision and look for a corrected CMS release covering the same measures, periods, and populations before attributing the cause or treating any estimate as a correction.

**Could changing enrollment account for the decline?** In the [enrollment check](site/paired.html?demo=enrollment&v=rosters2), Original Medicare Part A person-years fell 12.4% between 2017 and 2024. DRG 470 discharges per 100,000 person-years fell 85.7%. Change the reference rate to see how the arithmetic changes. Keep [Part B outpatient rates](docs/enrollment.md) separate.

**Who spends more when Medicare prices are standardized?** The [state comparison](site/paired.html?demo=spending&v=rosters2) ranks all 50 states and D.C. by beneficiary residence. California leads on actual payments per person in 2024. Florida leads after CMS price standardization. The [11-year check](docs/geography.md) shows why the ranking alone cannot tell us which population needs more care.

**Medicare cross-checks · Pages and ZIP.** Edition `52b20140953dd1b8` uses four Silver tables. [Ten CMS hospital archives](config/benchmark.lock.json) yield 420,974 hospital observations and 76 national rows. The [August 2026 enrollment edition](config/enrollment.lock.json) supplies 9,676 monthly rows beginning in January 2013. The [2014–24 geographic file](config/medicare-geography.lock.json) supplies 616 all-age rows. The [comparison SQL](warehouse/medicare_checks.sql) uses these tables and the existing joint activity model. Keep the archived quality observations out of current hospital rankings.

**Show what the check proves.** Compare the unedited SQL result with the selected financial dashboard value. A match establishes consistency with the release. Use independent records to test the filing itself. Expose the query’s Parquet inputs, the dbt check, and table lineage. Compare the [open-source stack](docs/catalog.md#how-would-this-run-in-the-cloud) with one proposed deployment at a time on Databricks, Snowflake, or Google Cloud.

**Was the hospital that billed the most also paid the most?** [Bayonne and the hospital income study](docs/hospital-studies.md) use edition `cfe1bff9080eb53e`. Rank 60 disclosed groups by charge, total payment, and Medicare payment, then compare annual inpatient claims with all-payer results. In the [national extension](docs/markup-study.md) (`c26a8bede3aa8c76`), match all 50 Appendix A names to CMS provider numbers. The published and independent lists share 48. For the 49 with disclosed stays, charges were 72.16% higher and Medicare payments 3.03% lower than at peers with the same mix. Original selection rules and source vintage remain unresolved.

**When did net income rise despite falling stays and patient-service income?** Compare 1,067 linked hospitals with the January group in JAMA Health Forum. Inspect the 375 increases in 2020, require matching worksheet IDs, and check G-3 line 24.50. Keep unknown amounts and negative entries visible. Recover the authors’ RAND vintage before comparing membership.

**Would you budget for $70.5 million in savings?** The [Medicare study replay](site/paired.html?demo=medicare&v=rosters2) reproduces the published payment arithmetic from inpatient release `fe51b73094277b21`. Start with all 2,702 hospitals at 100. The exploratory 428-hospital extension shows how fiscal dates, volume groups, and state shares affect the answer. Disclose the retrospective choice of 225. Keep those exploratory choices separate from the fixed annual comparison. The separate quality archives cannot reproduce the original paper’s clinical outcomes without matching patients, exclusions, and adjustment inputs.

**What if we counted it once?** The [Maine simulator](site/paired.html?demo=maine&v=rosters2) changes one assumption at a time. Reorder the published ten and recompute Maine’s short-term hospital margin independently. Let the reader see both outcomes, profile the hosted DuckDB query, and play the selected filing’s Bronze, Silver, and Gold trace. Preserve the two uncertain worksheet links as exceptions. Use the same three financial scenarios and the same approved release. A change in the result warrants checking the filing with the hospital.

**Workspace · Pages and ZIP.** The [embedded editor](site/catalog.html?group=medallion&panel=lineage) uses a [pinned build](config/datavibes.lock.json) of the official datavibes editor. Each Pages release tests the latest official revision against a fresh Maine dbt build, the $1 failure case, and both browser editions. If the update fails, revalidate the saved revision before using it. Stop if neither version passes. POA:SE owns the data, navigation, and audit trail. Both editions show the Maine dbt model and test. The Pages edition also runs the compiled test SQL on request. Local dbt Core verified one model and zero failing rows for financial release `594e952b3ec457b4`. Hosting is a separate release step. Keep the POA identity on the portfolio. Let a reviewer browse by release or medallion layer, trace a table to the original code, and switch themes without losing a draft. The selected Pages catalog contains 34 Silver and 19 Gold tables. Bronze sources stay local. Test all 53 layer assignments and the 48 files in the source browser on every refresh.

**Warehouse access · Pages.** The [Pages workspace](https://apf.fyi/poa-se/site/catalog.html?mode=warehouse) uses DuckDB-Wasm. The [selected export](docs/public-fields.md) covers 53 tables, 12,441,675 overlapping rows, and 810 public fields in 112 Parquet files (191,753,813 bytes). A single calendar year of 2024 inpatient diagnosis detail takes 3.58 MB. Keep raw archives, omitted fields, and the original database local. Opening the job shows a recording without fetching DuckDB-Wasm or Parquet. On demand, the margin uses about 8.4 MB of Parquet. The job uses those two files and one 2022 worksheet partition, about 9.9 MB total plus the engine. The offline ZIP retains 11 SQLite views, reviewed comparison results, and source code. On Pages, DuckDB recomputes the selected comparison in the browser. Verify the dashboard SQL across all 1,372 financial groups and the national dashboard’s three inclusion rules. On each refresh, reconcile counts and joins, rerun browser tests, and compare staged and hosted manifests before declaring publication. Track bandwidth and file sizes as coverage grows.

**Selected locally on 22 December 2026.** The [financial release](docs/financial.md) `594e952b3ec457b4` preserves 2,941,625 current financial cells and 156 historical observations. The [claims release](docs/claims.md) `ea7a36c7fa228737` builds on that exact version. Its 20 tables extend the 13 financial tables with inpatient payments, patient origins, fiscal-period links, and a reimbursement model. The local warehouse powers the finance and Medicare chapters. Verify the public projections in the [hosted checksums](https://apf.fyi/poa-se/checksums.json) separately.

**Inpatient history** `fe51b73094277b21` builds on `ea7a36c7fa228737`. Its [eleven tables](docs/inpatient-history.md) keep CY2013–24 and FY2011–17 separate. The [joint replacement replay](site/claims.html#research) reproduces the published $70.5 million hypothetical and shows how discharge weighting changes it to $57.2 million. The [Maine dbt test](dbt/README.md) checks arithmetic across the 15 exact worksheet links. The ranking, worksheet, and decision chapters explain the remaining uncertainty, and the chapter picker keeps optional investigations within reach. Use Oxford commas in project prose.

| Order | Work | Evidence and remaining tests |
| --- | --- | --- |
| 1 | **Connected locally.** The Atlas, national statements, and Medicare filing index feed typed report, pair, and cell tables. | Annual dollar and count checks pass on both sides. Of 86,212 summaries, 82,027 match exactly, 4,183 have different IDs, and two lack a period match. Six statements have no summary. |
| 2 | **Reused locally.** The same tables produce the executive dashboard, Maine tests, California comparison, and four-edition research replication. | The presentation shows tested SQL and the lineage of 17 Maine reports. Extend source inspection beyond Maine and compare affected products between successive financial releases. |
| 3 | **Linked locally.** The 2024 inpatient provider file covers 6,904,504 discharges. The service breakdown discloses 4,952,481 across 145,879 provider and diagnosis-group rows. | Compare Maine payments on 84 shared groups. Test Arizona payments with two sources of volume. On 53 paired hospitals the modeled change differs by $356,109. Only 1,207 of 3,044 providers have an eligible cost report aligned to the calendar year. |
| 4 | **Make publication review repeatable.** Register a ranking, a research exhibit, and a regression replication. | Each shows the original figure, vintage, population, method, result, competing explanation, and limits. Keep subsequent corrections and inconclusive checks. |
| 5 | **Test the walkthrough with readers.** Follow the dashboard, Maine evidence, and engineering explanation into the claims comparison. | Can an unfamiliar reader explain the project in 15 seconds and a decision within 90? Check whether they notice the change of period and population. |

**Next expansion.** Keep the published list as the opening comparison. Revisit markup only if new evidence can change the interpretation, such as actual negotiated payments for a defined population. Keep diagnosis code versions, payment rules, and coverage explicit. Cloud deployment, unattended collection, and additional years remain proposals.

## The guided first visit

1. **What I built.** Pair a short question about the repeated Maine amount with an invitation to query the same warehouse in the browser. Keep the introduction outside the six finance chapters. Give both paths the same question and a common example.
2. **What the dashboard reveals.** Open the 2022 Maine short-term cohort. Sixteen of 17 eligible reports show patient-service losses. The combined margin is positive. Keep counts, revenue, expense, margin, and coverage visible. Let the reader see which filing has the largest effect.
3. **What put Eastern Maine first?** Switch both leaders between the published ranking and the state accounts. A $338 million lead becomes a $662 million gap in the other direction. Show the two $1.18 billion worksheet entries. Counting one with deductions unchanged comes within $1 of the state figure. Hold the ranking pending reconciliation. The publisher’s input and Portland’s $179.5 million gap remain unresolved.
4. **What changes downstream?** Return to the same 17 reports. Keep changing one input, comparing two published sources, and dropping a whole report visibly distinct. The published top ten and the 17-report dashboard are different populations. Explain differing fiscal dates. Preserve the original alongside every test.
5. **How I know.** Follow the same number through its edition, source row, join, formula, checks, and dependent outputs. Show how the local design would translate to an enterprise platform.
6. **What does Medicare pay for comparable stays?** Switch explicitly to calendar 2024 Original Medicare inpatient discharges. Portland’s average exceeds Bangor’s by $2,603. After restricting to groups both disclose and applying common discharge weights, the gap is $1,144. Show how much volume remains and why the comparison cannot establish efficiency. Use **Medicare preview** to move from finance into the five claims chapters or skip ahead.
7. **Would the published conclusions hold?** Keep six investigations in order. Start with the Medicare study and its annual and outpatient comparisons. Follow with [Bayonne](site/paired.html?demo=bayonne&v=rosters2), [hospital income](site/paired.html?demo=income&v=rosters2), [Medicare cross-checks](site/paired.html?demo=quality&v=rosters2), the [profit replication](site/paired.html?demo=profit&v=rosters2), and the [California surplus](site/paired.html?demo=california&v=rosters2). Only the last investigation offers **Return to start**. Keep the chapter picker available on phones and restore study selections on Back.

Keep default actions sequential. Preserve normal scrolling, Back, keyboard access, direct links, and saved comparison state. Let readers who want to explore change state, period, hospital type, or measure in place. An unavailable comparison should explain the missing evidence.

### Headlines worth opening

Use one lead and at most two short follow-ups at a time. Each gets a headline, one line of evidence, and a way to investigate. Rotate by what the case teaches. Keep an observed result and a simulated change visibly distinct even in the teaser.

| Candidate | What the reader can verify |
| --- | --- |
| [Maine’s top two hospitals trade places. The lead swings nearly $1 billion.](docs/research-trace.md) | A documented disagreement between published sources. The original ranking omits fiscal dates. |
| [Why did 1,706 hospital comparisons disappear?](docs/benchmark.md) | CMS withdrew the intervals and labels while the published hip and knee complication rates held steady. |
| [How far did the comparison problem reach?](docs/withdrawal.md) | The public files contain 43,489 comparisons. Changing the interval assumptions moves 4,842 labels in one scenario. |
| [Could one zero take a hospital group from first to last?](docs/investigations.md#one-zero) | A five-hospital total matches a Wisconsin dashboard. A one-zero test puts it last among 23 groups. The intended entry is unknown. |
| [Can one 8 explain a $1.19 billion gap?](docs/ancillary.md#which-side-is-wrong) | A Scripps charge test closes the gap to gross revenue within $3. [Follow the payment model](docs/payments.md) separately. Actual settlements remain unknown. |
| [I reproduced the regression. Did staffing recover?](docs/staffing.md) | All 16 reported coefficient and t-statistic pairs match. The early and late samples include 177 and 52 acquired hospitals respectively. Paid hours and bedside staffing answer different questions. |

## Current portfolio edition

The review ZIP and Pages both open the [warehouse homepage](site/financial.html). The chapter picker includes [Medicare claims](site/claims.html). Preserve the established URLs below for readers who want to explore.

| Destination | What the visitor can do |
| --- | --- |
| [Earlier overview](site/explore.html) | Compare the two Maine leaders, test an exclusion in the dashboard, and explore Geisinger’s patient geography. |
| [Case studies](site/library.html) | Test four decisions. Verify a ranking in Maine, define Geisinger’s population, check a labor measure, or model Arizona’s avoided payments. |
| [Engineering](site/observatory.html) | Follow any of 119 wage differences. Inspect source rows and code, compare four update rules, and export a trace. |
| [National dashboard](site/dashboard.html) | Try the Maine example or compare states. Use the atlas, a profile, ownership history, or tax filings for one hospital. |
| [Methods](site/guide.html) | Check definitions, scope, assumptions, and uncertainty for a specific measure. |
| [Sources & checks](site/tracker.html) | Inspect the editions, records, and checks that support the same result. |

A study should answer one question before offering more detail. Each onward link should explain why that record, control, or next check helps answer it. Keep a clear way back. Label estimates and unresolved questions explicitly. Preserve old links when folding secondary analyses into expandable sections.

The [full index](site/library.html?topic=all) keeps all tools and analyses searchable. The [research archive](site/library.html?topic=archive) holds earlier studies and tentative leads. Proposed sources stay outside measured results.

The [earlier overview](site/explore.html) preserves research release `51c5c6b5bfba2f56`, 1,372 dashboard groups and origins release `bbd3bb2d51b6107c`. The [Medicare warehouse](docs/medicare.md) `abe1c2248db71041`, [provider relationships](docs/relationships.md) `2d1ddc8f2fa14366` and [wage reconciliation](docs/reconciliation.md) `66b6c3550ed70067` retain their analytical selections. The [portfolio build](pipeline/portfolio_inputs.py) verifies those views and their implementation hashes.

Track the [source repository](https://github.com/fenerty/poa-se) on `main` separately from the [hosted portfolio](https://apf.fyi/poa-se/) on `gh-pages`. Compare the [published checksums](https://apf.fyi/poa-se/checksums.json) with the staged Pages copy to verify a deployment. Keep the collector templates inactive. [Release procedures](docs/runbook.md) · [Earlier work and decisions](docs/project-history.md)

## Next investigations

Select influential papers and widely read reporting with a consequential, checkable claim. Record the basis and date for any claim of influence. Reproduce the original result before changing an assumption. Check definitions, sample membership, and data editions. Distinguish reuse from independent corroboration. Report a robust result as willingly as a reversal. No outreach or new collection is scheduled.

1. **Can the same data reproduce a paper years later?** The [Health Affairs Exhibit 3 replay](docs/investigations.md#health-affairs) now uses shared financial cells. One archive matches all ten patient-care profits. Later editions match seven. Next, review whether the original sample and discharge denominator can be reconstructed before attempting the full ranking.
2. **How far did the figure travel?** Trace a named financial measure from facility records to a ranking, dashboard, or article. Seek the precise inclusion rule, source edition, numerator, and denominator. A paper citing the dataset alone stays a lead. Preserve examples where the suspect amount never entered the calculation.
3. **Does the payment comparison hold across years?** The [four-stage comparison](docs/inpatient-history.md) now covers all 12 calendar years. Compare the [research candidates](docs/claims-research.md) next. Review changes to diagnosis groups and provider identities. Compare each year’s eligible population and a stable set separately.
4. **Does the discharge discrepancy persist?** For provider `110209` the 2024 service rows sum to 540 discharges against a provider total of 539. None of the 2013–23 files shows the same pattern at this provider. CCN `340168` has separate discrepancies in 2015, 2017, and 2021. Check revised editions. Preserve the mismatch and withhold the coverage rate until resolved.
5. **Does the population at risk change the trend?** The [enrollment comparison](docs/enrollment.md) shows a steep decline even per Part A person-year. Look for a hospital-level source that separates hip and knee replacements from other procedures in outpatient group 5115.
6. **What would resolve the benchmark question?** Seek the production version of the bootstrap code and an official rerun for the same dates and eligibility. Compare the rerun with the archived results before drawing conclusions about any hospital. Keep the separate September hospital-report errors out of the explanation unless CMS documents a connection.

### Retained leads

1. **Where did the wage entries go?** Preserve the [54-provider comparison](site/reconciliation.html#transition). Look for the first intervening archive or worksheet change history for the 26 missing entries. Compare UW’s physician allocation and related costs, Ochsner’s two equal entries, and Tarzana’s $1 hourly result. Do not infer payment error from the differences.
2. **Which revisions matter?** The [local comparison](docs/warehouse-readiness.md) found 11 of the 963 FY2023 pairs with different report IDs differ on at least one of four financial fields. Trace those 11 to individual source rows. Resolve the 36 competing tax-location links only where dated independent records support a match.
3. **What would overturn a headline?** Test county estimate uncertainty for Geisinger. Resolve Maine Medical Center’s $179.5 million difference and verify the denominator behind the published system share. For Connecticut, the supporting contribution schedules and contractor adjustments remain missing.

## Work kept off the front page

Keep modest shifts and failed hypotheses in the methods. Preserve the anonymized staffing replication without guessing identities. Earlier leadership and clinical work remains searchable. Broader funding, trial, and corporate research stays parked until a specific claim needs it. Keep synthetic Claim Replay independent. Link to it only once the companion can demonstrate claim corrections and deterministic replay on its own.

## Which datavibes build should we use?

**Goal 1 · Editor release, 31 December 2026.** The [editor pin](config/datavibes.lock.json) now selects official main at `41f685f8`. Local staging passed the editor, fresh dbt build, importer, $1 negative control, and browser checks. Compare the [hosted checksums](https://apf.fyi/poa-se/checksums.json) with the selected Pages build.

| Version checked | What it means for Present on Admission: Standard Error |
| --- | --- |
| Previous editor · `23ad78a6` | The previous lock and [published branch](https://github.com/fenerty/poa-se/blob/bd241dc883a8d6899e4011e1f0b44c8d67e8c245/config/datavibes.lock.json) agree. An isolated SQL render passed. The embed supplies editing, results, charts, and query plans. POA:SE owns the data connection, navigation, and evidence. |
| [Latest tagged download, v0.3.0](https://github.com/fenerty/datavibes/releases/tag/v0.3.0) · `d4089eb7` | Its [reader supports versions 1–19](https://github.com/fenerty/datavibes/blob/v0.3.0/README.md). The previous POA:SE adapter failed on the first SQL render with this source. |
| [Main and successful Pages deployment](https://github.com/fenerty/datavibes/actions/runs/52885840704/job/163728268018) · [`41f685f8`](https://github.com/fenerty/datavibes/tree/41f685f8ecaf4c1f7fd6705d7b987de1a53be054) | The updated adapter passes the render check. The full workspace reads through format 39. Required refresh checks need 36, retry details 37, disabled tasks 38, and If/else jobs or branch history 39. Name the tested reader beside each sample. |

**Compatibility fix.** The previous [adapter](pipeline/datavibes.py) started copying [ui.js](https://github.com/fenerty/datavibes/blob/41f685f8ecaf4c1f7fd6705d7b987de1a53be054/src/ui.js) at `const numeric`, dropping the import of `markers` from `parameters.js`. Even `SELECT 1` failed at render time. The updated adapter includes the official scanner and checks the rendered output before staging.

1. Bundle the scanner from the same Git object with the existing editor surface. Use the locked build tool to resolve dependencies. Preserve the legacy path for the old pin, which lacks this module. Keep the license, content digests, cache keys, offline loading, and read-only query policy. Exclude app startup, file access, storage, and native execution. Longer term, request a supported editor entry point from datavibes.
2. Add a render test before the expensive release checks. Exercise plain SQL, `:revenue::INT`, comments, strings, and date-range tokens where supported. Verify preserved text, line numbers, and scrolling. Highlighting a parameter does not bind it. Retain negative checks for missing dependencies, mismatched assets, and an unavailable upstream.
3. Follow the [release procedure](docs/runbook.md#refresh-the-embedded-datavibes-editor). Resolve official main once, build the editor and importer together, and record the attempted and selected SHAs and any fallback reason. If main has moved, retest the new object. Revalidate the old pin on failure and stop if both fail. Ship the lock, both vendor assets, and catalog URLs together. Check paired navigation, the extracted ZIP, and hosted checksums separately.

**Release boundary.** The [importer](pipeline/datavibes_import.py) runs locally. The embedded editor does not start the full datavibes application. Check the [browser smoke test](tests/datavibes-smoke.cjs) and the [Maine job](tests/maine-job.cjs) separately for both editions.

## Could a bad refresh reach the dashboard?

**Goal 2 · Maine revenue check.** [Engineering opens on Jobs](site/catalog.html?panel=job). The dashboard links back through **Inspect the Maine job**. Selecting a figure still opens its SQL. Both editions show three recorded datavibes runs. The Pages edition also executes six read-only SQL tasks in DuckDB-Wasm over the verified public data. A repair reuses the three input checks from this tab and repeats the model, exceptions, and assertion. A full rerun rechecks all six. The dashboard always shows the accepted release. The editable project, named Jobs designer workflow, and scheduling remain separate proposals.

The following review targets include planned extensions.

| Reviewer time | What the reviewer should be able to do |
| --- | --- |
| 15 seconds | See the financial release, number of filings, last accepted result, and whether a candidate is safe to use. Distinguish a recorded run from a check just executed in this browser. |
| 90 seconds | Choose **Repeat one cell** in an isolated copy. See the total stay fixed, the test fail, and the accepted result remain available. Inspect the exact row, restore the SQL, and compare the repair with a full rerun. |
| Five minutes | Inspect parent hashes, fiscal dates, model and test SQL, unmatched reports, column lineage, and affected outputs. Open the editable datavibes project to reproduce the run and change one assumption. |

### What the local rehearsal proved

Use financial release `594e952b3ec457b4` and its [Maine model](dbt/models/maine_revenue.sql) and [test](dbt/tests/maine_worksheet.sql). Keep the full release check. For the exercise, filter the approved public Parquet to the 17 included 2022 Maine short-term reports. Keep 17 pairs by file year, provider number, both fiscal dates, and Atlas report ID. Select 86 worksheet cells by statement edition, statement ID, and the model’s line and column filters. These three extracts totaled 15,821 bytes locally. All 17 model rows matched the full public input in both directions with `EXCEPT ALL`. Preserve the two comparison-only links and withhold their worksheet values.

| Test on datavibes main | Observed result in the isolated project |
| --- | --- |
| Run the generated **Workspace validation** job | Three file scans, two view scans, and one SQL assertion passed. Revenue was $6,783,996,949 across 17 reports, with 15 exact links, two comparison-only links, and zero exceptions. |
| Repeat a G-3 cell in memory | In edition `hcris-2022`, repeat report `800403`, worksheet `G3`, line `00100`, column `001`. The pivot still returned the same amounts. The cell count rose from three to four. [datavibes eval](https://github.com/fenerty/datavibes/blob/41f685f8ecaf4c1f7fd6705d7b987de1a53be054/docs/EVALS.md) confirmed exactly one exception for that report. A separate CLI run on a duplicate-bearing copy failed the assertion and wrote no candidate project. |
| Introduce the duplicate through a temporary SQL edit in Jobs, then restore the model | Five tasks passed and one failed. **Repair run** reran three and reused three. **Compare runs** showed the partial result. **Run now** passed all six. Saving, reopening, reconnecting, and running again passed in offline Edge. This sample saved as format 17. |

Explain why it failed. The check includes cell counts as well as arithmetic. Show both occurrences pointing to the same source row. Keep the $1 change as an independent control. The **actual** [G-2 finding](docs/eastern-maine.md) is different. Two distinct lines contain $1,179,340,387 each. Published arithmetic passes. Separate accounts justify human review. Preserve the filing, the diagnostic scenario, and the published ten-hospital ranking separately.

### How to deliver the job

**Show where the data came from.** Put the validation graph inside the wider [financial build](pipeline/financial.py). Start with one archived source and its receipt, verify the Atlas, statement, and Medicare parents, and trace one typed cell through the report match. End with a reconciliation and an explicit decision to keep or replace the accepted release. Identify which steps Python and dbt performed and which datavibes can repeat. A successful SQL scan alone cannot certify the original ingestion.

1. **Build a reproducible project.** Generate the three public slices, mappings, SQL, checks, and evaluation cases from the pinned release. Compare rows, key uniqueness, exclusions, and dollar totals at each join. Archive hashes and source locators. The datavibes `bronze.*` names in this exercise are local input aliases required for variations. The public warehouse calls these typed records Silver. Original Bronze files stay private. The [CLI](https://github.com/fenerty/datavibes/blob/41f685f8ecaf4c1f7fd6705d7b987de1a53be054/docs/CLI.md) command `run` carries checks and recent history into the project. A plain `build` omits them.
2. **Put the evidence on Pages.** Show a compact graph from a reviewed build record. Link each task to its inputs, SQL, status, exception count, and dependent outputs. Reuse the existing DuckDB-Wasm connection for a live, read-only replay. Label which steps ran locally during the build. Keep the ZIP on SQLite with source and recorded results for this test. Load the separate full workspace only on request. Pair the project with the three reconnectable files and a tested reader. Never embed private dbt targets, browser history, local paths, or unreviewed logs.
3. **Use the full workspace for operations.** Add catalog descriptions, keys, tags, and quality expectations. The rehearsal had one SQL assertion and zero catalog expectations. Trace `silver.maine_revenue.revenue` to `bronze.financial_reports.revenue`, then show how the joins affect eligibility. Link the file boundary to POA:SE’s reviewed source rows. Use [financial_uses](warehouse/financial_views.sql) locally to list affected outputs by source family, edition, and report. Never sum dollars across this one-to-many index.
4. **Author a named job in the [Jobs designer](https://github.com/fenerty/datavibes/blob/41f685f8ecaf4c1f7fd6705d7b987de1a53be054/docs/LOCAL-JOBS.md).** Save the full project with pinned task revisions. Use one SQL query returning a single integer count of exception rows. Keep the mandatory zero-exception assertion independent of the routing decision.

```mermaid
flowchart LR
  A["Scan three inputs"] --> B["Check Maine model and exception view"]
  B --> C["Count exceptions"]
  C --> D{"Count = 0?"}
  D -->|Yes| E["Validate dashboard queries"]
  D -->|No| F["Run diagnostic SQL notebook"]
  B --> G["Assert zero exceptions"]
```

Both condition outcomes count as successful decisions. Require the assertion and a complete validation before recommending acceptance. Show the unchosen branch as excluded. The dashboard task verifies queries. A reviewer controls publication. Test both routes and a missing scalar, plus a stopped run. Retry transient execution failures only. For changed inputs or a reopened session, start a new full run.

**Then demonstrate a rejected refresh.** Add a required `blockRefresh` expectation on a one-row violation count. Replace a file with a failing copy and verify the prior tables and dashboard remain available. Fresh opens establish a new baseline. Keep the deliberate-fault evaluation separate because catalog expectations run again on each variation. Use a small dashboard with linked filters for report, link decision, and exceptions. Verify filters cannot narrow the release checks.

## Why did 20 records become 36?

Use a second exercise to show why edition-aware keys matter. In a scratch query, add the four [FY2013 vintages](docs/financial.md) in order. Join `financial_research_reports` to `financial_replication` with **both** inputs restricted to the same cumulative set. These are observed local counts using the public projection.

| Included through | Report alone, deliberately unsafe | Edition and report | Exhibit 3 matches within the added edition |
| --- | ---: | ---: | ---: |
| July 2015 | 10 | 10 | 10 of 10 |
| October 2015, November mirror | 36 | 20 | 9 of 10 |
| February 2023 | 46 | 30 | 7 of 10 |
| October 2026 | 62 | 40 | 7 of 10 |

The [warehouse SQL](warehouse/financial_research.sql) already uses the correct key. The extra rows are cross-edition combinations in the exercise. Agreement measures one profit column to $100,000. Keep it separate from join integrity. Let a reviewer add the second join key in the visual pipeline and inspect both row counts. Supply the equivalent SQL as a notebook with an edition parameter, offending keys, and a reconciliation. Verify that replaying an edition twice preserves all 40 pairs. Compare the row sets, bytes read, and elapsed time of a targeted rebuild and a full rebuild before claiming incremental processing.

## How would we run this on Databricks?

**Build the job first. Decide on scheduling separately.** The full datavibes workspace supports manual SQL jobs. Its [CLI runner](https://github.com/fenerty/datavibes/blob/41f685f8ecaf4c1f7fd6705d7b987de1a53be054/cli/jobs.cjs) runs generated workspace validation. It cannot schedule work or run a saved browser graph by name. A scheduled local pilot could use Windows Task Scheduler on an available build host to invoke the approved batch, dbt, validation, and evaluations. Keep monitoring templates inactive.

| Engineering decision | Proposed Databricks implementation and acceptance test |
| --- | --- |
| Trigger and scope | Define a [Lakeflow Job](https://docs.databricks.com/aws/en/jobs/) in a [Declarative Automation Bundle](https://docs.databricks.com/aws/en/dev-tools/bundles/) with manual start, a paused trigger, and one concurrent run. Prefer [arrival of an approved manifest](https://docs.databricks.com/aws/en/jobs/triggers) over polling individual files. A [weekly UTC schedule](https://docs.databricks.com/aws/en/jobs/scheduled) could instead check for approved changes. Skip unchanged hashes. No automatic collection or publishing. |
| Ingest and replay | Pass source, edition, parent release, and processing window explicitly. Retain immutable files and checksums. Register scoped Delta tables in Unity Catalog. Validate schema and keys before writing candidate rows. Quarantine ambiguous links with reasons. Preserve prior editions. Prove a duplicate delivery is a no-op and a late revision is queryable alongside its predecessor. |
| Transform and decide | Port path reads and DuckDB-specific SQL to governed relations and [dbt-databricks](https://docs.databricks.com/aws/en/jobs/how-to/use-dbt-in-workflows). Test decimal totals, nulls, row sets, and exception IDs against the local reference. Use a [task value and If/else](https://docs.databricks.com/aws/en/jobs/tasks/if-else) for routing. Fail hard checks, retain diagnostics, and hold business discrepancies for review. |
| Observe and recover | Record run and parent IDs, code revision, input hashes, task durations, counts, checks, and candidate vs. accepted release IDs. Link [Unity Catalog lineage](https://docs.databricks.com/aws/en/data-governance/unity-catalog/data-lineage) to explicit file locators. Test [repair](https://docs.databricks.com/aws/en/jobs/repair-job-failures), [backfill](https://docs.databricks.com/aws/en/jobs/backfill-jobs), and rollback. A failed candidate must leave the approved SQL warehouse view on its previous release. |

**Delivery order.** The six-task Maine job passed local review. Verify each deployment against the hosted manifest. Offer the editable project next. Add branching, refresh protection, and the four-edition exercise after those pass. Update the [guide](site/guide.html), [tracker](site/tracker.html), and plan with each demo change, distinguishing local, staged, hosted, and offline behavior. Check that a new reviewer can explain the failed test and the release decision in 90 seconds.

Treat a cloud run as a separate, optional proof. Start with only the public sample, least-privilege access, separate development and production targets, and a cost ceiling. Require bundle validation, a real development run ID, failed and recovered task results, and a local comparison before describing that implementation as tested. No Databricks resources or recurring jobs were created.

## Release discipline

Retain old editions and exact reporting periods. Keep reporting entities, provider identifiers, tax filers, systems, and locations distinct. Check totals before and after joins. Test the local site, extracted package, and staged Pages paths. Update the [guide](site/guide.html), [tracker](site/tracker.html) and [library](site/library.html) with each release.

Keep hosting under $10 a month and routine maintenance under one hour a month as design targets. Research time is separate. Measure the download and storage cost of new sources. Prefer small, on-demand extracts and preserve raw evidence in the build workspace.
