# Present on Admission: Standard Error

**A second opinion on U.S. healthcare data.**

Austin P. Fenerty · [Start here](site/financial.html) · [Medicare claims](site/claims.html) · [Sources & checks](site/tracker.html)

## Can we trust the healthcare numbers behind a decision?

**Direction adopted 22 December 2026.** Show how one healthcare warehouse supports executive analysis, original investigations, and independent checks of published research. Follow the same Maine hospitals from their financial reports to a second decision about Medicare payments. The [warehouse review](docs/warehouse-readiness.md) distinguishes the working local releases from proposed research.

**The hiring goal**

> “Austin could build our healthcare data platform, understand what goes into it, and recognize when the conclusions coming out of it are wrong.”

Demonstrate engineering through reuse and reproducibility. Demonstrate healthcare expertise through accurate definitions and relationships. Demonstrate informatics, analytics, and actuarial judgment through population selection, exposure weights, replication, and uncertainty. Make the value of that expertise visible in a decision that changes or deserves a second look.

## What to build next

**Can a reviewer reproduce a headline?** Start with the [executive dashboard](site/financial.html#dashboard). Select a figure and run the model’s own SQL with the same filters against the public warehouse. Use the adjacent SQL editor and [Project files](site/catalog.html?panel=files) tabs to compare the result with the highlighted source without losing edits. Show where a final calculation comes from Python or JavaScript. Keep Back and Next fixed across both paths.

**Lead with the working warehouse.** The [homepage](site/financial.html) opens the analysis on the left and a larger datavibes workspace on the right at 1,100 CSS pixels or wider. Let readers hide the introduction, expand either pane, and jump between chapters without losing drafts. The [compact view](site/financial.html?view=compact#start) offers datavibes first, an editable Maine ranking query, and a [presentation](site/paired.html) that alternates chapters with evidence on smaller screens.

**Does the 2014 finding travel?** [Across years](site/paired.html?demo=years&v=setting1) now compares all seven fiscal and 12 calendar files from inpatient release `fe51b73094277b21`. Retain every reporting DRG 470 hospital, fix the cutoff at 100, and separate geographic coverage from differences in state weights. Inspect the 2023 boundary and the 2024 reversal. The [outpatient comparison](site/paired.html?demo=outpatient&v=setting1) checks whether the size of the inpatient decline is consistent with a change in care setting.

**Where did the joint replacements go?** Care settings release `1f78aa31cf99b6da` adds five tables. The [facility records](docs/outpatient-sources.md) cover 12 years of inpatient geography and ten years of outpatient geography and hospital totals. Between 2017 and 2024, national inpatient group 470 lost 450,436 discharges. The 317,419 outpatient hip and knee services in 2024 equal 70.5% of that decline. Compare [surgeon billing](docs/psps.md) independently across inpatient hospitals, outpatient departments, and surgery centers. Keep the 100-stay payment study inpatient until hospital-level procedure counts and comparable payments are available.

**Show what the check proves.** Compare the unedited SQL result with the selected financial dashboard value. A match establishes consistency with the release. Use independent records to test the filing itself. Expose the query’s Parquet inputs, the dbt check, and table lineage. Keep the proposed Databricks stack distinct from the open-source implementation.

**Would you budget for $70.5 million in savings?** The [Medicare study replay](site/paired.html?demo=medicare&v=setting1) reproduces the published payment arithmetic from inpatient release `fe51b73094277b21`. Start with all 2,702 hospitals at 100. The exploratory 428-hospital extension shows how fiscal dates, volume groups, and state shares affect the answer. Disclose the retrospective choice of 225. Keep those exploratory choices separate from the fixed annual comparison. Keep clinical outcomes open pending the quality data, exclusions, and adjustment inputs.

**What if we counted it once?** The [Maine simulator](site/paired.html?demo=maine&v=setting1) changes one assumption at a time. Reorder the published ten and recompute Maine’s short-term hospital margin independently. Let the reader see both outcomes, profile the hosted DuckDB query, and play the selected filing’s Bronze, Silver, and Gold trace. Preserve the two uncertain worksheet links as exceptions. Use the same three financial scenarios and the same approved release. A change in the result warrants checking the filing with the hospital.

**Workspace · 23 December 2026.** [datavibes](site/catalog.html?group=medallion&panel=lineage) is the independent browser workspace inside Present on Admission: Standard Error. Keep the POA identity on the portfolio. Let a reviewer browse by release or medallion layer, trace a table to the original code, and switch themes without losing a draft. The hosted catalog contains 30 Silver and 19 Gold tables. Bronze sources stay local. Test all 49 layer assignments and the 30 files in the source browser on every refresh.

**Warehouse access · 23 December 2026.** The [hosted workspace](https://apf.fyi/poa-se/site/catalog.html?mode=warehouse) uses DuckDB-Wasm to query public versions of all 49 tables. The [reviewed export](docs/public-fields.md) covers 12,010,333 overlapping rows and 747 of 752 fields in 108 Parquet files (188,623,104 bytes). A single calendar year of 2024 inpatient diagnosis detail takes 3.58 MB. Keep ZIP suppression intact and keep raw archives, the original database, and the five omitted fields local. The desktop opening query loads about 8.4 MB of Parquet in addition to the engine. Defer both on small screens. The offline ZIP retains 11 SQLite views. It includes the care settings summary and source code. Pages recomputes the selected comparison in the browser. Verify the dashboard SQL across all 1,372 financial groups and the national dashboard’s three inclusion rules. On each refresh, reconcile counts and joins, rerun browser tests, and compare staged and hosted manifests before declaring publication. Track bandwidth and file sizes as coverage grows.

**Selected locally on 22 December 2026.** The [financial release](docs/financial.md) `594e952b3ec457b4` preserves 2,941,625 current financial cells and 156 historical observations. The [claims release](docs/claims.md) `ea7a36c7fa228737` builds on that exact version. Its 20 tables extend the 13 financial tables with inpatient payments, patient origins, fiscal-period links, and a reimbursement model. The local warehouse powers the finance and Medicare chapters. Verify the public projections in the [hosted checksums](https://apf.fyi/poa-se/checksums.json) separately.

**Inpatient history** `fe51b73094277b21` builds on `ea7a36c7fa228737`. Its [eleven tables](docs/inpatient-history.md) keep CY2013–24 and FY2011–17 separate. The [joint replacement replay](site/claims.html#research) reproduces the published $70.5 million hypothetical and shows how discharge weighting changes it to $57.2 million. The [Maine dbt test](dbt/README.md) checks arithmetic across the 15 exact worksheet links. The ranking, worksheet, and decision chapters explain the remaining uncertainty, and the chapter picker keeps optional investigations within reach. Use Oxford commas in project prose.

| Order | Work | Evidence and remaining tests |
| --- | --- | --- |
| 1 | **Connected locally.** The Atlas, national statements, and Medicare filing index feed typed report, pair, and cell tables. | Annual dollar and count checks pass on both sides. Of 86,212 summaries, 82,027 match exactly, 4,183 have different IDs, and two lack a period match. Six statements have no summary. |
| 2 | **Reused locally.** The same tables produce the executive dashboard, Maine tests, California comparison, and four-edition research replication. | The presentation shows tested SQL and the lineage of 17 Maine reports. Extend source inspection beyond Maine and compare affected products between successive financial releases. |
| 3 | **Linked locally.** The 2024 inpatient provider file covers 6,904,504 discharges. The service breakdown discloses 4,952,481 across 145,879 provider and diagnosis-group rows. | Compare Maine payments on 84 shared groups. Test Arizona payments with two sources of volume. On 53 paired hospitals the modeled change differs by $356,109. Only 1,207 of 3,044 providers have an eligible cost report aligned to the calendar year. |
| 4 | **Make publication review repeatable.** Register a ranking, a research exhibit, and a regression replication. | Each shows the original figure, vintage, population, method, result, competing explanation, and limits. Keep subsequent corrections and inconclusive checks. |
| 5 | **Test the walkthrough with readers.** Follow the dashboard, Maine evidence, and engineering explanation into the claims comparison. | Can an unfamiliar reader explain the project in 15 seconds and a decision within 90? Check whether they notice the change of period and population. |

**Next expansion.** Test the hospital markup rankings against historical cost reports, then ask how well they predict Medicare payments. Keep diagnosis code versions, payment rules, and coverage explicit. Cloud deployment, unattended collection, and additional years remain proposals.

## The guided first visit

1. **What I built.** Show one sentence and a compact diagram of public records flowing into validated, related tables and then into a dashboard, research replications, and original analyses. Keep the introduction outside the six finance chapters. Give both paths the same question and a common example.
2. **What the dashboard reveals.** Open the 2022 Maine short-term cohort. Sixteen of 17 eligible reports show patient-service losses. The combined margin is positive. Keep counts, revenue, expense, margin, and coverage visible. Let the reader see which filing has the largest effect.
3. **What put Eastern Maine first?** Switch both leaders between the published ranking and the state accounts. A $338 million lead becomes a $662 million gap in the other direction. Show the two $1.18 billion worksheet entries. Counting one with deductions unchanged comes within $1 of the state figure. Hold the ranking pending reconciliation. The publisher’s input and Portland’s $179.5 million gap remain unresolved.
4. **What changes downstream?** Return to the same 17 reports. Keep changing one input, comparing two published sources, and dropping a whole report visibly distinct. The published top ten and the 17-report dashboard are different populations. Explain differing fiscal dates. Preserve the original alongside every test.
5. **How I know.** Follow the same number through its edition, source row, join, formula, checks, and dependent outputs. Show how the local design would translate to an enterprise platform.
6. **What does Medicare pay for comparable stays?** Switch explicitly to calendar 2024 Original Medicare inpatient discharges. Portland’s average exceeds Bangor’s by $2,603. After restricting to groups both disclose and applying common discharge weights, the gap is $1,144. Show how much volume remains and why the comparison cannot establish efficiency. Use **Medicare preview** to move from finance into the five claims chapters or skip ahead.
7. **Would the published conclusions hold?** Keep three investigations in order. Start with the Medicare study and its annual and outpatient checks. Continue to the [profit replication](site/paired.html?demo=profit&v=setting1), then the [California surplus](site/paired.html?demo=california&v=setting1). Only the last investigation offers **Return to start**. Keep the chapter picker available on phones and restore the study selection on Back.

Keep default actions sequential. Preserve normal scrolling, Back, keyboard access, direct links, and saved comparison state. Let readers who want to explore change state, period, hospital type, or measure in place. An unavailable comparison should explain the missing evidence.

### Headlines worth opening

Use one lead and at most two short follow-ups at a time. Each gets a headline, one line of evidence, and a way to investigate. Rotate by what the case teaches. Keep an observed result and a simulated change visibly distinct even in the teaser.

| Candidate | What the reader can verify |
| --- | --- |
| [Maine’s top two hospitals trade places. The lead swings nearly $1 billion.](docs/research-trace.md) | A documented disagreement between published sources. The original ranking omits fiscal dates. |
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
5. **Does the population at risk change the trend?** Test whether Medicare enrollment can support annual procedure rates with compatible Part A and Part B coverage. Look for a hospital-level source that separates hip and knee replacement from other procedures in outpatient group 5115. Keep both questions open.

### Retained leads

1. **Where did the wage entries go?** Preserve the [54-provider comparison](site/reconciliation.html#transition). Look for the first intervening archive or worksheet change history for the 26 missing entries. Compare UW’s physician allocation and related costs, Ochsner’s two equal entries, and Tarzana’s $1 hourly result. Do not infer payment error from the differences.
2. **Which revisions matter?** The [local comparison](docs/warehouse-readiness.md) found 11 of the 963 FY2023 pairs with different report IDs differ on at least one of four financial fields. Trace those 11 to individual source rows. Resolve the 36 competing tax-location links only where dated independent records support a match.
3. **What would overturn a headline?** Test county estimate uncertainty for Geisinger. Resolve Maine Medical Center’s $179.5 million difference and verify the denominator behind the published system share. For Connecticut, the supporting contribution schedules and contractor adjustments remain missing.

## Work kept off the front page

Keep modest shifts and failed hypotheses in the methods. Preserve the anonymized staffing replication without guessing identities. Earlier leadership and clinical work remains searchable. Broader funding, trial, and corporate research stays parked until a specific claim needs it. Keep synthetic Claim Replay independent. Link to it only once the companion can demonstrate claim corrections and deterministic replay on its own.

## Release discipline

Retain old editions and exact reporting periods. Keep reporting entities, provider identifiers, tax filers, systems, and locations distinct. Check totals before and after joins. Test the local site, extracted package, and staged Pages paths. Update the [guide](site/guide.html), [tracker](site/tracker.html) and [library](site/library.html) with each release.

Keep hosting under $10 a month and routine maintenance under one hour a month as design targets. Research time is separate. Measure the download and storage cost of new sources. Prefer small, on-demand extracts and preserve raw evidence in the build workspace.
