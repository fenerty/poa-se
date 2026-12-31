# Local operations

[Project plan](../PLAN.md) · [Sources & checks](https://apf.fyi/poa-se/site/tracker.html) · [Methods](https://apf.fyi/poa-se/site/guide.html)

Run from the Present on Admission: Standard Error root with Python 3.12 and DuckDB from [requirements.txt](../requirements.txt). The bundled [atlas](../site/index.html) and [Form 990 explorer](../site/mission.html) run without a server, account or API key. The commands assume an activated environment. The monthly [monitor](monitor.md) is prepared for hosting. GitHub Pages serves a reviewed static snapshot. Both monitoring jobs are inactive templates under `workflows/`.

## Test a source checkout

Open [the warehouse homepage](../site/financial.html) locally and continue to [Medicare claims](../site/claims.html). The [earlier overview](../site/explore.html) keeps its existing links. On Python 3.12, `python -B -m pipeline.portfolio_inputs --verify` validates the earlier dashboard projection and implementation excerpts using the standard library. For the complete Python suite, install `requirements-audit.txt`, then run `python -B -m unittest discover -s tests -v`. Each skip names an unavailable source family, warehouse table, or prerequisite. Inspect those reasons before interpreting a result. A complete release check requires the retained inputs and zero skips.

For browser checks install Playwright for Node and Chromium in an isolated environment, then run `node tests/browser.cjs` from the repository root. Set `MOC_BROWSER` to use an existing Chromium-based browser instead. The suite blocks external page requests. The project-path check uses a staged Pages build as described [below](#site-navigation-and-evidence).

## Verify a release

The following checks require the full build environment, including the original downloads. Use the pinned versions of Python packages in [requirements-audit.txt](../requirements-audit.txt).

```sh
python pipeline/capture.py --verify
python pipeline/build.py --check
python pipeline/reconcile.py
python pipeline/mission.py --check
python tests/audit_mission.py
python -m unittest discover -s tests -v
node tests/check-site.cjs
node tests/check-mission.cjs
python tests/replay.py
```

The first two checks verify all pinned source bytes, schema and row counts, both source locks, model identity, active browser data and product hashes. The independent recount reads the CSVs with Python’s standard library and compares 5,824 national and state counts with the selected JS. The Node check reads each annual shard and validates its report keys, locators, inclusion counts, documentation links, shared source registry and milestone references. Browser UI changes alone do not change the warehouse identity.

The replay drill works in a disposable copy. It builds from the pinned originals, compares all annual shards, runs again, modifies one test input, deliberately fails a SQL check and recovers a missing selector from a verified bundle. It temporarily needs roughly 150 MB of free space.

For UI testing install Playwright for Node in a separate tooling environment. Expose it on NODE_PATH and run `node tests/browser.cjs` with Playwright Chromium installed or MOC_BROWSER pointing to an Edge or Chromium executable. The tests open local files and reject external requests. MOC_SCREENSHOTS optionally selects an existing output folder.

## Build, refresh and recover

Read [mission recovery](mission.md#verify-and-recover) for the additional nonprofit inputs. A new financial selection invalidates the earlier mission selection. Build and verify both in isolation before moving a fresh site into use. The mission page checks the linked financial release ID before rendering. On a clean checkout create the mission bundle and run the publisher monitor before checking every UI route. The monitor can run independently against the source lock and writes observations only.

1. Run `python pipeline/capture.py` to restore missing files from their exact locked URLs. Retain a backup of [the lock](../config/cms.lock.json) and `data/raw/cms/`. CMS may revise or retire a distribution. A checksum mismatch stops the restore.
2. Run `python pipeline/build.py`. A fresh build uses a temporary directory, validates SQL, compares Parquet rows in both directions and checks each map value against the raw data. A complete bundle is promoted through one atomic replacement of `site/release.js`. An unchanged replay verifies the existing products without regenerating the database. Re-run the checks above.
3. For a publisher review run `python pipeline/capture.py --refresh`. This reads the public catalog and the configured annual files. It writes distinct bytes under their content hashes. A different candidate lock is staged in `data/raw/cms/locks`. Compare distribution IDs, modification dates, hashes and schema. Investigate row count changes and fiscal-year coverage. Record the old lock hash and keep its matching model version. If a new year appears, review its contract before extending the year lists in capture and reconciliation, the demo and tests.
4. To select a reviewed candidate use `python pipeline/capture.py --pin SHA` with the full candidate lock digest printed by refresh. The previous lock is retained. Then run the build and verification commands again. A lock change and a local release are distinct steps. During this interval the browser continues to use its selected edition.
5. On failure preserve the active JS, previous model code, locks and release directories. Recover the old model version and use `--pin` with the prior lock digest if needed. Re-run the build to reselect the matching verified bundle. Do not edit the selected JS or replace original bytes. If an interrupted run left a warehouse directory with no matching site directory, inspect the paths, move that incomplete generation to a separate recovery folder, and retry. If validation finds corruption, restore the complete matching bundle from a good copy or rebuild in a clean directory. Avoid simultaneous builds in the same folder.

The selected JS names the release. Its public data sits in `site/data/<id>/`, with a copy of the selected JS, the annual browser shards and a manifest. Private working products in `data/releases/<id>/` are a DuckDB database, reports Parquet and indicators Parquet. The manifest stores source identifiers, hashes, exact warehouse model hashes and sizes of the data products. The map uses [licensed state geography](../config/geography.lock.json). The geometry output is checked separately from the CMS CSVs. File paths into the warehouse and raw data work locally. Review download routes and artifact sizes before any external deployment.

## Reproduce an indicator

Open the selected finance.duckdb with DuckDB. Each report retains its original CMS reporting period. CSV record numbers are one-based after the header. Embedded line breaks count as part of one record.

```sql
SELECT file_year, kind, region, n, service_loss, net_loss, recovery
FROM indicators WHERE region = 'PA' AND kind = 'STH' ORDER BY file_year;

SELECT r.ccn, r.starts, r.ends, r.revenue, r.expense, r.service_income,
       r.net_income, r.disposition, r.csv_record, e.source_url, e.source_sha
FROM reports r JOIN editions e USING (file_year, source_sha)
WHERE r.ccn = '390100' AND r.file_year = 2024;
```

The recovery column counts service losses with positive net income in the same fiscal period. It does not measure a year-over-year recovery. Unknown values never count as zero. The warehouse contains out-of-scope rows and [the model](../warehouse/reports.sql) assigns one exclusion reason by precedence.

## Phase 2 operations

Follow the [mission replay](mission.md#verify-and-recover). Keep the original 895-link release and the current bundle. Restore the pinned hospital directories, PECOS, NPPES, QIES, preliminary HCRIS and compensation extracts before building. Normal verification hashes the compressed NPPES original and checks compact extracts. A full replay re-reads the ZIP as a stream. Keep the large archive, working files and unfiltered compensation inputs outside the site. Do not accumulate automatic monthly copies.

Inspect the [independent audit](../tests/audit_links.py), [review register](../config/link-reviews.json) and [held-out source](qies.md) before changing thresholds. A changed owner or CCN calls for a dated source and the affected filing, listing and period. Keep earlier releases available. Check shared CCNs across all comparable returns before narrowing to single listings. When the annual FY 2025 public file is available, reconcile its report identifiers and revised dates against the preliminary extract before promoting any financial fields.

## Ownership and study release

After verifying the selected financial and mission releases, use Python 3.12 and `python -m pip install -r requirements-audit.txt` in a clean environment. The lighter [study requirements](../requirements-study.txt) suffice for production estimates. Keep the original CHOW file, both Care Compare CSVs, their catalog metadata and the source locks. The flags on each hospital listing use the original Part V ordinal in the selected release.

```sh
python pipeline/ownership.py --fetch
python pipeline/outcomes.py --fetch
python pipeline/study.py
python pipeline/study.py --check
python tests/audit_study.py
python -m unittest discover -s tests
node tests/check-site.cjs
node tests/check-mission.cjs
node tests/check-study.cjs
```

After initial capture use `--verify` on both ingestion scripts for offline checks. The analysis builder verifies source hashes, its parent releases and clinical observation keys, then checks all five exports before selecting the browser files. The selection and archives live under `site/study-data.js`, `site/history-data.js` and `data/studies/<id>/`. A changed input, analysis plan, clinical code, reviewed provider or dependency version requires a new release. Keep the prior manifest and full bundle to recover both browser files together. A fresh build against regenerated parent warehouse files may have a new ID. Never silently update rate windows or the [study plan](study-plan.md) after seeing results.

Compare the [independent calculation](../tests/audit_study.py) to the release, verify affected analyses and update the field guide, tracker and findings. Inspect [Kootenai](../site/history.html?ccn=130049), a changed CCN and one of the [16 manually reviewed providers](identity-reviews.md). Run the existing optional headless Playwright smoke test to verify the timeline, form warnings, study toggles, linked evidence and mobile layouts. These local checks do not start an unattended job or publish a site.

## Annual leadership panel and portable review

The [historical pay](pay_history.md), [benefit](benefit_history.md) and [clinical](clinical_history.md) pipelines each pin original editions and local derivatives. Run them after the mission and ownership study. Complete the full rebuild in the order shown in the [README](../README.md). For local verification use the audit environment and run the following.

```sh
python pipeline/panel.py --check --deep
python tests/audit_transitions.py
node tests/check-panel.cjs
python pipeline/portable.py
```

Standard `--check` verifies original capture and output hashes. Deep mode also regenerates annual source derivatives in memory. A new annual release requires updated year bounds, edition locks, peer classification and the original study design preserved alongside any revisions. Validate fiscal windows, unknown years, cohort counts, unique switch years and historical provider joins. Recheck extreme observations and every selected clinical window. Rebuild the overview asset and the 16 filing partitions together. Retain earlier manifests and never replace different bytes under an existing versioned path.

`data/panels/<id>/` stores the analytical exports, browser copies and manifest. The selected site reads `panel-data.js` and loads filing partitions from `site/panel/<id>/`. The portable builder includes only the active browser release, methods and source metadata. Extract the ZIP and open `START.html`. Browser QA accepts an optional MOC_SITE directory pointing at the extracted site. Keep raw originals and databases outside the review edition. The portfolio copy has no hosted services.

## Phase 2 investigation release

The [case methods](watch.md), [worksheet evidence](hcris_trace.md), [community notes](community.md) and [event register](leadership-events.md) describe coverage and measurement. Run from the project root with the same environment as the longitudinal study.

```powershell
python -B pipeline/community.py --verify
python -B pipeline/hcris_trace.py --verify
python -B pipeline/worksheet.py --check
python -B pipeline/watch.py --check
python -B -m unittest discover -s tests
node tests/check-site.cjs
node tests/check-study.cjs
node tests/check-panel.cjs
node tests/check-mission.cjs
node tests/browser.cjs
python -B pipeline/portable.py
```

The national projection reads 14 locked compressed archives without retaining extracted national CSVs. Four archives already serve the Loma Linda trace. Run worksheet.py without the check switch to regenerate the compact G-2 CSVs and their lock from verified source ZIPs. Restore missing files from the exact paths and hashes in the worksheet, hcris_trace, community and loma locks. California API responses and public ZIPs can change. If publisher bytes change, preserve the earlier originals and review a new edition in a working copy. Recheck reported periods, revisions, exceptions, source locators and scope before promotion. The role register is manually reviewed. Original publisher links may drift.

Run watch.py without the check switch in a working copy to build the selected investigations and the two browser datasets. It reads the pinned atlas, study and longitudinal releases and verifies hashes before joining. Its manifest records code, locks, event data, versions, counts and output hashes. Each build keeps screen, changes and area Parquet files under its own data/watch directory. Compare the [test results](../tests/test_watch.py) and reconcile the narrative to the new counts and case identities before replacing the live selection. The compact ZIP includes the manifest and browser datasets. It omits raw extracts and warehouses. Extract it and verify the embedded checksums and browser tests with MOC_SITE pointing at its site directory.

## Financial integrity follow-up

[Case methods](integrity.md) document the three treatments and scope of the peer sensitivity. Use the installed study environment. Verify the current screen first.

```powershell
python -B pipeline/watch.py --check
python -B pipeline/case_trace.py --check
python -B pipeline/integrity.py --check
python -B -m unittest discover -s tests -p test_integrity.py
node tests/check-site.cjs
node tests/browser.cjs
python -B pipeline/portable.py
```

The first trace compares current annual ZIPs with two [historical snapshots](../config/case-archives.lock.json). Restore missing originals from the locked URLs only if digests match. The [Texas](../config/ad-east.json), [Hawaii](../config/kauai.json) and [Oklahoma](../config/muscogee.json) registers distinguish locally captured files from manually reviewed sources. Keep exact dates and location grains. Re-examine linked evidence on revision. Hawaii’s figures were transcribed and checked twice. The Texas workbook reader validates source names, locations and cells on each build.

For an intentional new release, run case_trace.py followed by integrity.py without the check option in a working copy. The first writes the selected public worksheet cells. The second verifies the source releases, reproduces the atlas denominators and peer results, then creates a versioned data/integrity directory and updates the selected browser dataset. Investigate any changed identities, classifications or counts before promoting the reviewed version with its source register, tests, tracker, guide, plan and portable edition. The ZIP includes the compact trace and source metadata. Full PDFs, workbooks and raw national files remain in the project.

## National financial integrity

Use the pinned study environment from the repository root. Current HCRIS files are already pinned in the worksheet lock. The revision lock adds the NBER editions, including the three existing archived ZIPs. The first three commands reproduce the selected projections, compare the historical releases and recompute the report flags, maps, sensitivity models and profile shards. The deeper revision command reopens the original ZIPs.

```powershell
python -B pipeline/statements.py --check
python -B pipeline/revisions.py --verify --deep
python -B pipeline/national.py --check
python -B pipeline/financial_monitor.py --against data/raw/national/reports.parquet
python -B -m unittest discover -s tests
node tests/check-site.cjs
node tests/browser.cjs
python -B pipeline/portable.py
```

The comparison command above is an identity check against the active release. For a new full release, pass the path to its separately generated statements Parquet. See the [monitor](financial-monitor.md) for remote metadata, streamed hash validation and candidate comparison. Only the on-demand monitor contacts the publisher in this workflow. The existing scheduled CSV workflow is separate. Neither remote checks nor candidate comparisons select a replacement release.

To rebuild the current selection in a working copy, run statements.py without the check switch, verify the archived projection and run national.py without the check switch. When new editions arrive, retain prior ZIPs, locks and the previous statement projection before updating the working copy. Reconcile the new report IDs, dates and source counts to the same atlas and study chain. Inspect changed status, amounts, missing values and sign flips separately. Review [Maine](eastern-maine.md), [national coverage](national.md), the [sensitivity design](sensitivity.md) and any changed narrative against the new baseline.

The manifest under data/national records input code and source hashes, a report-level evidence CSV and 59 browser shards grouped by the first two CCN characters. Inspect the CSV as text to retain leading zeros. The portable ZIP includes the browser profiles, audit code, manifest, source metadata and methods. Raw archives, full projections and the CSV stay with the project. Run the offline browser tests with MOC_SITE set to the extracted site directory. Keep its presentation and exact source ledger aligned before moving the selected files.

## Independent evidence and margin reversals

Use the [case review and driver methods](proof.md) with the full working copy. Verify the national edition first. The build reads its selected data and profile shards, the linked atlas and earlier screening Parquets, the current statement projection, and seven source registers. Check [public hospitals](../config/proof-public.json), [state comparisons](../config/proof-state.json), [shared statements](../config/proof-network.json), [Maine](../config/eastern-maine.json), [tax returns](../config/proof-bridges.lock.json), [Pennsylvania audits](../config/proof-pa.lock.json) and the [California state extract](../config/loma.lock.json).

For a missing original, use its recorded path, byte count and SHA-256. Restore from a retained copy or accept a download only after confirming the digest. A reviewed URL without a local path is a citation. Reopen it at the cited page or section before changing a conclusion. The Pennsylvania PDF amounts were read manually from the first entity column. Check page 33 for 2024 and page 29 for 2023 against the pinned files. The builder checks the expense values against Schedule D in the matching XML.

To reproduce the selected release without replacing it, run the following from the project root.

```powershell
python -B pipeline/national.py --check
python -B pipeline/proof.py --check
python -B -m unittest discover -s tests -p test_proof.py
python -B -m unittest discover -s tests -p test_drivers.py
node tests/check-site.cjs
node tests/browser.cjs
```

For an intentional build, run `python -B pipeline/proof.py` in a working copy after the upstream releases. It calculates a release ID from the national ID, DuckDB version, two scripts and seven registers. It writes `data/proof/<id>/manifest.json`, `proof-data.js` and `drivers.csv`, and selects the browser copy at `site/proof-data.js`. Treat CCNs and report IDs as text. Repeating a build compares existing versioned files byte for byte. Preserve the prior directory and selection if a check fails.

1. Compare the 22 focused IDs with the six earlier exact matches. Each of the 16 additions must have one reviewed record. A changed report ID, fiscal period, source column or revision requires a new comparison. The builder stops if this fixed review population changes. Update the case decisions, expected IDs and independent evidence tests together after reviewing the new edition.
2. Verify four reconciliations, one scenario, eight corroborations and three scope checks. In [Braxton](../site/proof.html?report=811195), one omission should still leave $1,955,821. In [Pennsylvania](../site/reversals.html?case=PA-CAH-2024), toggle the report and compare the pooled margins with the audit illustration.
3. Check all 1,344 local groups, the 46 broad reversals and the 147 report rows in the driver CSV. The independent tests recalculate thresholds, individual omissions, combinations and the sum of contributions. Recheck the [national dashboard](../site/dashboard.html), links and report selectors after a data or presentation change. The [statistical chart](../site/study.html#forest) uses the baseline study follow-up for 197 hospitals in 139 clusters. Verify both exposure choices against the selected study payload. Both final 95% intervals include zero.
4. Run the full test suite and `python -B pipeline/portable.py` after verification. Open the extracted site offline, check its hashes and repeat the browser tests with MOC_SITE set to that site directory. Keep the full source records and Parquet files in the working project for audit.

## Reporting boundaries, historical editions and leadership

Use the existing project environment. Work from the full project root, retaining raw inputs. These checks are offline.

```sh
python -B pipeline/campus.py --check
python -B pipeline/persistence.py --check
python -B -m pipeline.geisinger --verify
python -B pipeline/news.py --verify
python -B -m unittest discover -s tests
node tests/check-site.cjs
node tests/browser.cjs
python -B pipeline/portable.py
```

- [Campus comparisons](campus.md) require the atlas, national screen, proof release, historical Schedule H facility extracts and the original study inputs. Verify 52 exact sets and 19 eligible pairs. Review filing exceptions and the two Indiana groups. The analysis code pins the parent IDs and checks the original regression baseline. Rebuild with `python -B pipeline/campus.py` in a working copy. Preserve the previous site selection and data/campus release first.
- [Edition comparisons](persistence.md) use the archive projection, the original revision inputs and national checks. Run `python -B pipeline/persistence.py --check --deep` to stream all 12 source archives again. Review drift before changing the projection or its lock. A short 2022 vintage cannot support national inference.
- [Geisinger](geisinger.md) uses a separately reviewed configuration and verified financial rows. Rebuild with `python -B -m pipeline.geisinger`. Check all three supplemental article links, scheduled or unknown dates and same-day overlaps. Keep the original register and its parent study frozen.
- [News discovery](news.md) writes a candidate only with `python -B pipeline/news.py --poll`. It makes network requests. Validate URLs, parse status, source dates, historical coverage and duplicate decisions before selecting an inbox. This never promotes a leadership event. The weekly template has no deployment credentials.
- After packaging verify checksums and repeat browser checks against the extracted site via MOC_SITE. Raw CSVs, the full archive projection, notebook and analytical tables stay in the working project. The portfolio ZIP includes the selected evidence tables and monitor index.

## Patient origins and downstream use

Run these offline checks from the full project. Install pypdf 6.21.4 for the PDF replay as described in [the PHC4 notes](phc4.md). The compact review edition deliberately omits large inputs.

```sh
python -B -m pipeline.agent_review
python -B pipeline/origins.py --check
python -B pipeline/phc4.py --check --deep
python -B -m pipeline.sites340b --verify
python -B pipeline/research_trace.py --verify
python -B -m pipeline.investigations --verify
python -B -m pipeline.labor --verify
python -B -m pipeline.staffing --verify
python -B -m pipeline.publication --verify
python -B -m pipeline.retained --verify
python -B -m pipeline.ancillary --verify
python -B -m pipeline.payment_path --verify
python -B -m pipeline.medicare --verify
python -B -m pipeline.wage_inputs --verify
python -B -m pipeline.observatory --verify
python -B -m pipeline.relationships --verify
python -B -m pipeline.reconciliation --verify
python -B -m pipeline.financial --verify
python -B -m pipeline.claims --verify
python -B -m pipeline.inpatient --verify
python -B -m pipeline.catalog --verify
python -B -m pipeline.workspace --verify
python -B -m pipeline.ledger_inputs --verify
python -B -m pipeline.news --verify
python -B -m pipeline.news_triage --mode replay --suggestion data/monitor/agent-suggestion.json
python -B -m unittest discover -s tests
node tests/check-site.cjs
python -B pipeline/portable.py
```

- [Geography](origins.md) uses four pinned files under `data/raw/origins`. Review suppressed counts, join loss, coefficients, intervals and the 30 comparisons. Compare the 1–10 scenario with the independent endpoint tests and check the two national denominators. Check the selected CSV, manifest, map and `site/origins-lead.js` against `site/origins-data.js`. Preserve the previous selection. For a new edition retain its manifest and comparison CSV with the selected browser files. The rest of the working data stays outside the review copy.
- [PHC4](phc4.md) uses two PDFs and one filing under `data/raw/phc4`. The deep check needs pypdf. Verify exact periods and withhold unmatched rows. [340B](340b.md) uses one dated workbook under `data/raw/340b`. Only the selected registration fields and group summaries belong in the browser.
- [Research](research-trace.md) pins each document and compressed member under `data/raw/research-trace`. Verify the ten matches against the exact FY2022 summary, check the two report ID differences, and reconcile the original revenues before and after the join. Check the two leaders in Maine Report B, PDF pp. 87 and 47, against Report A, PDF p. 39, using the [state source lock](../config/eastern-maine.json). Confirm the $999,803,288 change in the lead. Separately verify Eastern Maine changes rank with the other nine held fixed. Keep verified equality of values separate from evidence of study inclusion. Attach a locator and version before escalating a match.
- [Dempsey filing comparison](dempsey.md) adds 33 records. Match each original state-hosted report to the preliminary wage file, compare the revised report with the final wage edition and preserve FY2028 as preliminary. Check the signed contribution schedules, aggregate state payroll, federal review policy, exclusion rosters and A-6 totals before selecting `python -B -m pipeline.dempsey_records --build`. Keep local correspondence outside the review edition.
- [Retirement costs and statewide floors](retirement.md) add 20 inputs. Rebuild the 15 selected S-3 extracts from the locked HCRIS archives with `python -B -m pipeline.retirement_extract` if missing. Retain the national report index. Verify projection hashes and the earlier Connecticut edition before running `python -B -m pipeline.retirement --build`. Review exclusions, same-period joins, dated pension deposits, Arizona cohort totals and Connecticut protections. Keep the OIG estimate separate from the public reconstruction and the conditional scenarios.
- [Connecticut and the publication replay](connecticut.md) add 35 records. Verify the wage edition and both HCRIS vintages. Run `python -B -m pipeline.connecticut --build` only after reviewing the audit notes, quarterly data and re-estimated sample. Keep GitHub files as text evidence. Never run downloaded scripts. The build uses the project’s audit and study dependencies. Check the two salary matches, pension change, unmatched dollars, per-year join counts and held-sample comparison.
- [Federal payment integrity](wage.md) adds 33 source records across the wage, wage-case, wage-floor and wage-precedents locks. Verify the payment edition first. Use `python -B -m pipeline.wage --build` for a reviewed update. Check all Table 2 identifiers, the FY2027 file disagreement, the national factors, rural populations, original and corrected indexes, exclusion counts and both fixed-volume models. A replacement CMS file must trigger a fresh review. Keep the original archive.
- [Medicare payments and Aspirus](payments.md) requires the national charge edition and audit dependencies. Rebuild with `python -B -m pipeline.payment_path --build` only for a reviewed edition. Check the 22 additional inputs across the payments, rates, dsh-years and aspirus-proof locks. Match seven hospital-year rates to their applicable contractor snapshots. Compare the later IFC Excel tab with the earlier text tables. Reconcile both calendar-year splits, confirm the two Minnesota statuses and review the SAS header diagnostic. The original archives stay local.
- [National charge audit](ancillary.md) uses the 14 locked CMS ZIP files and the verified publication and retained editions. On a fresh full checkout run `python -B -m pipeline.ancillary_extract` to generate the 14 local charge files and compare them with [their hashes](../config/ancillary.lock.json). Run `python -B -m pipeline.ancillary --build` only to materialize a reviewed edition. Check the original hospital roster, both sides of the department test and the complete allocation before interpreting sensitivities. Leave raw records, annual extracts and the national Parquet table local.
- [Retained income audit](retained.md) requires the verified publication Parquet, original 2017 and 2018 CMS archives, prior investigation sources and [24 additional records](../config/retained.lock.json). Use `python -B -m pipeline.retained --build` after both parent releases are materialized. Review both sides of the 2018 and 2019 charge tests, directory cells and ranking boundaries before selecting an edition. Preserve the 16 workbook records as filed.
- [Publication audit](publication.md) replays the charge check and 14 annual NASHP joins from frozen inputs. Inspect the annual totals, exclusions, status fields and two outside returns. Build with `python -B -m pipeline.publication --build` to materialize a reviewed version in a fresh full workspace. Keep the two Parquet tables local.
- [Staffing after buyouts](staffing.md) uses the pinned pandas, NumPy and SciPy in [the audit environment](../requirements-audit.txt). Reproduce all 16 Table 5 coefficients and t-statistics from masked data. Reconcile the 177 targets to acquisition years, trace deal 282 through each public-year cutoff and compare the fixed 52 with the 48 synchronized pairs. Check the SEC dates and keep the HCA inference at transaction level. Check the provider and date joins for 2013 and 2016, separate the 12-hospital comparison from later cohorts and test all five deal omissions. The build reads external code as evidence only.
- [Contract labor](labor.md) checks the original CMS worksheets, two archived editions and 49 locked records. Verify 82 populated values and all 20 ranking rows. Toggle the fiscal group, providers and article editions and check that the 2022 Saint Vincent report stays separate. The ranking checksum covers the numeric transcription and crosswalk.
- [Publication checks](investigations.md) use the local dashboard captures, workbook, article, archived FY2013 ZIPs and selected Atlas and worksheet data. Check all three NASHP workbooks at the 2024 provider level, all 114 Indiana matches, both six-provider HCRIS sums, all six omissions with the same hospital removed from both years, all 23 Wisconsin bars, all 40 profit reconstructions and the 61,603 provider-period joins. Verify local browser data, filter behavior and the tracker before packaging.
- [Collector exceptions](agent-triage.md) retain a trusted inbox and a separate review packet. Recompute the receipt for the current snapshot. A changed snapshot requires a fresh decision. The hosted workflow remains unactivated.
- Keep the new raw inputs local. Do not routinely retain daily workbooks or full research mirrors. Check the size and local links of each portable build. Verify its checksums after extraction and repeat the browser checks against the extracted site.

### Shared financial and claims releases

Verify [finance](financial.md) before [claims](claims.md). Each `--verify` builds a private candidate and checks the selected directory and browser projection. A reviewed refresh uses `--build` in the same order. Keep the prior selectors, manifests, source files and release directories together. If a child build fails after a parent change, restore the matching pair before staging. Never combine files from different selections.

1. Check `site/financial-release.js` and `site/claims-release.js`. Claims `ea7a36c7fa228737` names financial parent `594e952b3ec457b4`. Inspect the 13 financial and 20 claims tables in the retained releases. Compare both selectors against the staged package separately.
2. Reconcile the 3,044 provider records and 6,904,504 discharges against the enriched table. Confirm 145,879 service rows cover 4,952,481 disclosed discharges. Retain 138 providers without public detail. For `110209`, preserve 539 in the provider file and 540 in the service rows with coverage withheld.
3. Follow both Maine providers through all four payment comparisons. Confirm 84 shared diagnosis groups, 2,593 Bangor discharges and 4,475 Portland discharges. Check that both 2024 fiscal reports remain offset. Review the [population rules](claims-methods.md), suppression tests and separate FY2017 volume and FY2019 rate inputs to the Arizona model.

4. Verify [inpatient history](inpatient-history.md) after claims. Release `fe51b73094277b21` pins 39 source receipts, including the two CY2024 inputs. For a refresh, run `python -B -m pipeline.inpatient --build` only after auditing the candidate, then replay with `--verify`. Confirm 38,594 provider-years, 2,131,132 service rows, 14,825 matching dates, and four exceptions. Check the [legacy FY cohorts](claims-legacy.md) separately. Retain all eleven versioned year files plus the single selector. Compare [the study](claims-research.md) at both weights.
5. Run the [dbt check](../dbt/README.md) separately in its isolated environment. Do not copy a local dbt target, user profile, or log into a release. Check the previous and next controls from the opening slide, the final slide, and the archive.

## Medicare warehouse and Engineering Observatory

The [first migration](medicare.md) uses 15 existing Medicare archive editions, the pinned national index, 15 hashed S-3 extracts and five existing identity and wage sources. Run the four Medicare commands above in order. For a fresh full workspace or reviewed update, substitute `--build` first. Archive files and selected numeric projections stay in the working project. The warehouse selector is `data/medicare/selected.json`. Record its previous ID before a rebuild. An explicit retained ID can always be opened using `medicare.attach(db, key)`.

- Check each Parquet export, report counts, original totals, exact period matches, one-sided and ambiguous keys and unreconciled wage records. The worksheet refresh uses the full inventory. The later retirement cohort has separate eligibility rules.
- The combined wage replay evaluates wage, Connecticut, retirement and Dempsey once each. Individual verification commands remain available. Check the four delivery IDs and parent references before changing any pinned reader versions.
- Verify the [tracker receipts](../site/tracker.html#medicare) and [Observatory](../site/observatory.html). Exercise the Dempsey update, both Geisinger join settings, a shared NPI, a mismatched fiscal period and an empty search. Run `node tests/browser.cjs` against the workspace and extracted review edition. Keep site publication separate.

### Provider relationships

The [relationship release](relationships.md) stores its selector in `data/relationships/selected.json` and pins its parent Medicare edition. Preserve both IDs for replay. Check all 13 table round trips, 6,109 filing keys and both wage-line sums. Inspect the 11 shared NPIs and the 12 reviewed facility listings separately from candidate links. Review conflicting evidence before updating [location decisions](../config/provider-reviews.json).

Compare the corrected numeric wage rows with the October FY2023 archive first. Check the two historical exceptions against the earlier archive, both termination files, all six wage stages and area listings. Reconcile exact dates and cents. Keep the 27 nonnumeric wage identifiers separate. Inspect the [new tracker section](../site/tracker.html#relationships) and [provider view](../site/relationships.html) in both the working site and extracted review copy. This stage requires no new source collection.

### Wage reconciliation

Run the [reconciliation](reconciliation.md) after verifying provider relationships. Require 119 exact earlier matches, 118 later matches, 714 stage slots and 711 matched stages. Inspect the three missing preliminary periods. Confirm 43,160 cells in 287 reports, including 50 reports outside the discrepancy sample, and reconcile both dollar totals separately before accepting any new selection. Review the 15 large differences and the 26 missing-line comparisons before changing the pinned controls.

Open the [UW comparison](../site/reconciliation.html), toggle both archives and both Seattle providers, then inspect El Camino, Ochsner St. Mary and the earlier-only Delaware County record. Check the [source ledger](../site/tracker.html#reconciliation) against the locked files and all five tables. Run the browser suite on both copies. A zero residual establishes arithmetic agreement only.

## Site navigation and evidence

1. Check the staged root and `site/financial.html` with project-relative assets. At 1,100 CSS pixels or wider, verify the analysis on the left and a larger datavibes workspace on the right inside `iframe#presentation`. Hide and restore the introduction. Use the chapter picker to follow Maine through the dashboard, source rows, and research replay, then continue to `site/claims.html`. Test the four payment comparisons and their coverage. Check the earlier `site/explore.html` separately, including map filters, Geisinger, all six header destinations, and five reference examples. Preserve old deep links.
2. Give every public case or tool a library entry with the claim, a check and its limitation. Set the topic in `site/common.js` for the return link and verify both reference destinations. Put related supporting material in `details.caseMore` and make sure fragment links open it directly. Keep archive and proposal status visible. On both reference pages, keep section and generated receipt IDs stable. Check search, the matching evidence link, keyboard focus, Back and direct URLs.
3. When mission, study or panel parents change, run `python -B -m pipeline.ledger_inputs --build` followed by `python -B -m pipeline.ledger_inputs --verify`. This projects receipts and counts only. The package builder verifies the projection against all three selected parents and the atlas before export.
4. After a change to the ranking, atlas, national screen, warehouse, relationships, reconciliation or their selected implementation files, verify each parent first. Regenerate the public views with `python -B -m pipeline.portfolio_inputs --build` and run `python -B -m pipeline.portfolio_inputs --verify`. The package checks them again. Test all ten Maine matches, one wage export, all six lineage stages and the revision rules.
5. Run `node tests/check-site.cjs` and `node tests/browser.cjs`. Re-run the browser suite using `MOC_SITE` set to the extracted site. Stage a new directory with `python -B -m pipeline.pages OUTPUT_DIR` and run `node tests/project-path.cjs` with `POA_RELEASE` pointing there. This checks the Pages path locally and leaves publication separate.

## Rebuild the care setting comparison

The [facility source audit](outpatient-sources.md) and [orthopedic billing audit](psps.md) describe independent populations. Keep the original downloads under `data/outpatient/bronze` and `data/psps`. To restore missing inputs from the reviewed URLs, run `python -B -m pipeline.outpatient --fetch` and `python -B -m pipeline.psps --fetch`. Both reject changed bytes. Never replace a pin just to make an update pass.

```sh
python -B -m pipeline.psps --verify
python -B -m pipeline.outpatient --verify
python -B -m pipeline.public_warehouse --verify
python -B -m unittest tests.test_psps tests.test_outpatient tests.test_public_warehouse tests.test_warehouse_metrics
```

On a new edition, audit the CMS methodology, file identifiers, hashes, CSV encodings, missingness, code definitions, and row counts. Reconcile the source keys and all 50 matched jurisdictions. Review the national payment sensitivity separately from the surgeon claims. Build a new reviewed chart with `python -B -m pipeline.outpatient` and update the project files with `python -B -m pipeline.workspace`. The public build validates the complete field list and every Parquet row before publishing the manifest. Keep the manifest digest in the browser client synchronized.

## Refresh the embedded datavibes editor

Run `python -B -m pipeline.pages OUTPUT_DIR` with a new destination for each publication. The former `--update-datavibes` option is now the default. No scheduled job runs. The command stages a release without pushing either branch.

Use the project Python environment, Git, Node 24, pnpm 11.25.0, the [local dbt environment](../dbt/README.md), and a Chromium browser. The builder looks for dbt in `.work/dbt-env`, then on PATH. Set `POA_DBT` to an absolute executable path to override it. Set `DV_BROWSER` to select a browser for both the importer and smoke test. Keep the approved financial inputs, public warehouse, and DuckDB-Wasm runtime available locally.

1. Run a fresh dbt build and compare the compiled SQL with the reviewed browser replay. A failed test or stale replay stops the release.
2. Resolve [official main](https://github.com/fenerty/datavibes) once. The [release builder](../pipeline/datavibes_release.py) reads that exact Git object from its cache, the sibling clone, or GitHub. It builds the runner and editor from the same clean source with frozen dependencies. Check that the editor includes its parameter scanner and renders SQL before checking asset hashes. This executes the official project's build and CLI locally. The sibling checkout, its working files, and its existing runner stay untouched.
3. The [import check](../pipeline/datavibes_import.py) maps three verified Parquet inputs into a temporary project. The official importer must confirm the matching dbt run, model, and test. The Maine check must pass and then fail for a $1 increase to the expected total. Keep these input copies, logs, and dbt artifacts under the ignored workspace.
4. The [browser check](../tests/datavibes-smoke.cjs) opens the candidate Pages and offline files. It checks the revision, dashboard query, header, and narrow layout. Pages must pass the replay and catch the $1 change. The ZIP must offer source review only.
5. On an unavailable or incompatible update, look for the warning and selected SHA. The saved [pin](../config/datavibes.lock.json) must pass the same checks. If it fails too, no edition is selected. Check the [editor boundaries](../pipeline/datavibes.py), the CLI import report, and the browser output before trying again. Commit a successful pin change with the catalog URLs and both vendor files. Build the ZIP next. Run the full paired checks below and verify the hosted manifest separately.

`python -B -m pipeline.datavibes --update` runs the same checks without keeping the Pages directory. Omit `--update` for a read-only pin check. Use `pipeline.pages OUTPUT_DIR --reproduce` only to recreate selected files offline. For regression tests, run `python -B -m unittest tests.test_datavibes tests.test_datavibes_release tests.test_datavibes_import tests.test_dbt_replay tests.test_pages tests.test_maine_job tests.test_maine_job_record`.

After a [local dbt build](../dbt/README.md), run `python -B -m pipeline.dbt_replay --target .work/dbt-target --verify`. The [replay builder](../pipeline/dbt_replay.py) matches compiled SQL, the model, the test, and the build results. It replaces three file paths with identical public relations and the view reference with a CTE. An intentional change requires reviewing the compiled SQL, its digest, and the browser cache key before regenerating without `--verify`. Run the passing query and the $1 negative control on staged Pages. Confirm the ZIP offers source review only. Keep local dbt targets and logs out of both editions.

## Tracker upkeep

- Check [Outpatient](../site/paired.html?demo=outpatient&v=rosters2) in the three study tabs. For 2024, verify 70.5% with the national facility rows, 72.1% across the shared states, and 77.8% after adding fracture DRG 522 to the national inpatient definition. Check surgeon submissions separately at 88.6% and 107.5% with surgery centers. Clicking a figure on Pages must execute its actual query. The offline ZIP should offer the corresponding source instead.
- In both editions, move from the study through Bayonne, hospital income, Medicare cross-checks, profit replication, and the California investigation. Go back five times and check the filters. Only the last investigation offers **Return to start**. Check the narrow-screen chapter picker and the SQL or source for each selection in **Engineering** with `tests/paired.cjs`.

- Run `python -B -m pipeline.study_years --verify` and `python -B -m unittest tests.test_study_years tests.test_warehouse_metrics`. After a reviewed source update, regenerate the projection, review its hash, and rebuild `pipeline.workspace` when a displayed file changes. Check the [annual comparison](../site/paired.html?demo=years&v=rosters2) in both editions. FY2014 with equal stay weights goes from +$939.12 to +$1,002.47. CY2024 goes from −$900.12 to +$166.89. The hosted annual query should fetch one service partition. The ZIP should open the annual source. Keep the abstract boundary and fixed geography checks separate from the annual series.

- Exercise all three treatments in the [Maine simulator](../site/paired.html?demo=maine). Confirm that counting once yields second place and $870,166,742 for Eastern Maine, a combined margin of −19.83% across 17 short-term reports, and a 10-hospital comparison. Omitting the report leaves nine listed hospitals and 16 margin reports. Click a ranking figure to verify its position. Check the original filing in **Play trace**, then select report 791705 and confirm the uncertain worksheet stays withheld. Test the phone link with reduced motion.
- Run `python -B -m pipeline.study_replay --verify` to rebuild the chart input from the approved study Parquet and cross-check the 16 reference comparisons. After an intentional release change, rebuild with `python -B -m pipeline.study_replay`, review the projection and digest, and repeat verification before packaging. Keep the original 99 and 100 thresholds in the Gold model.
- Run `python -B -m pipeline.hospital_studies --verify` and `python -B -m pipeline.markup_study --verify`. With original inputs, repeat both using `--replay`. Follow the [hospital study checks](hospital-studies.md) and [national audit](markup-study.md) before refreshing either receipt. Regenerate and verify the workspace, then check both editions with `node tests/hospital-stories.cjs` using the same environment as `tests/paired.cjs`. Check Appendix A with `python -B -m pipeline.markup_study --appendix PATH`. Expect 1st, 497th, and 820th for DRG 192, Bayonne in the top half for payments across all 23 diagnoses where it led on charges, and 375 of 860 improvements. Between published and independent lists, confirm 48 names overlap, 49 and 50 hospitals contribute stays, and matched charges are 72.16% and 72.21% higher, respectively. Inspect unknown, blank, and negative funding entries separately.
- In the [Medicare study replay](../site/paired.html?demo=medicare), confirm $70,516,410, then $57,180,405 with equal discharge weights. Try the 428-hospital comparison at 225 and check −$3,234,892. Select a group mean, reset, change rounding, and switch to calendar 2014. Check SQL for both years on Pages and only fiscal 2014 in the ZIP. Calendar 2014 in the ZIP should open the source. Test keyboard changes, edited drafts, and deferred mobile downloads with `tests/paired.cjs`.
- For the exploratory state check, confirm the 428-hospital FY2014 group at 100 first, then 225. Inspect both state queries. The 29 states with both groups have 77,318 stays. Check −$86.67 under the actual distribution and +$108.07 with common shares. Run `python -B -m unittest tests.test_study_replay tests.test_warehouse_metrics`. Verify [every cutoff](claims-research.md#what-holds-across-the-full-slider) and distinguish selection from weighting.
- On a paired UI change, advance the same `?v=` revision on the financial, player, and paired story controllers, plus changed scripts and styles. The controllers pass that version through each nested HTML request, including chapter switches. Test the root with cached older frames at 1920 × 1050. The analysis and three topic tabs belong on the left. The wider datavibes workspace belongs on the right. Check the direct link, mobile view, and extracted ZIP separately.
- Run `node tests/warehouse-profile.cjs` against the local public assets and `node tests/paired.cjs` against each edition. On Pages, check **Query plan** for a measured scan and join, preserved results, and no new Parquet requests. Edit a query and confirm that profiling waits for a fresh run. Verify the ZIP and private server omit profiling. Check both local font files and licenses against the pins in `pipeline/portable.py`.

- After verifying the care settings inputs, use `python -B -m pipeline.enrollment --verify`, `python -B -m pipeline.geography --verify`, and `python -B -m pipeline.benchmark --verify`. For a clean build, acquire the locked inputs with each module’s `--fetch` first. Verify the 4,790 matches and 1,706 withdrawn intervals against [the audit](benchmark.md). Check all three [enrollment](enrollment.md) rate choices, including 2018’s small increase, and the 2014 [spending](geography.md) exception. Keep the dated ZIPs local. Rebuild the project files after any edits to displayed code.
- Run `python -B -m pipeline.interval_replay --verify` and `python -B -m pipeline.interval_order --verify` with the study requirements installed. Confirm [six scenarios](benchmark.md#how-many-hospital-labels-might-move), the historical flag errors, and the [order simulation](interval-order.md). Preserve every withdrawn source value, and never promote the modeled labels to a ranking. The R package is a reference only. The interval replay and source code ship in both editions, with runnable warehouse SQL on Pages.
- Run `python -B -m pipeline.interval_width --verify` and `python -B -m unittest tests.test_interval_width`. Follow the [source audit](interval-width.md#verification) for new QualityNet files. Compare [heart failure and bypass surgery](../site/paired.html?demo=widths&v=rosters2) in both editions. Check that the homepage margin guide preserves slide one and all three proposed cloud designs preserve the draft.
- Use `python -B -m pipeline.roster --verify`, `python -B -m unittest tests.test_roster`, and `Rscript --vanilla tests/roster.R` for the [low-volume replay](roster.md). Check the [slider](../site/paired.html?demo=roster&v=rosters2) on Pages and in the ZIP. Verify 729 exact August pairs, 24 fixed counts, 12 gap shuffles, and the 403-pair May control. Confirm the source opens at `make_roster`. Test the desktop connector with motion enabled and reduced.
- Use `python -B -m pipeline.interval_join --verify` for the [reviewed R experiment](interval-join.md). Check `python -B -m unittest tests.test_interval_join` and the literal factor test in `tests/interval_join.R`. Both editions should open [the simulation](../site/paired.html?demo=joins&v=rosters2) at the two ID conversions. Compare 851 pairs in August with 407 in May under the earlier assignment. Keep the stroke control outside the 12 selected measures and check both releases separately.
- Run `python -B -m pipeline.withdrawal --verify` with the study requirements installed. It checks the [18-measure comparison](withdrawal.md), the aggregate transition counts, and the [order diagnostic](withdrawal-order.md). Recheck `tests.test_withdrawal`, `tests.test_withdrawal_order`, and `tests.test_withdrawal_days`. For the shared rate measures, compare 1,314 and 1,344 changes on identical coverage. Keep the 779-comparison gap and the signed-day model separate. Review the added member hashes and rerun the public warehouse check before release. Open the [provider order comparison](../site/paired.html?demo=order&v=rosters2) beside the Python source. Verify 12, six, three, and four measures in the four views, with 73.1%, 0.5%, and 59.1% of variance removed in the third. Verify that these controls leave the label scenarios alone.
- For a live workspace refresh, follow the [DuckDB-Wasm build](catalog.md#query-all-53-tables-online). Audit added fields, suppression, editions, and partitions before approving a new manifest digest. Keep the worker, manifest, and runtime checks synchronized. Run `python -B -m pipeline.public_warehouse --verify` and `python -B -m pipeline.duckdb_wasm` before staging. Use `node tests/warehouse-browser.cjs` with `POA_RELEASE` set to the staged Pages directory. Verify the live manifest, and rerun with `POA_LIVE=1` after publication. Keep the original databases and unreviewed columns local.
- For datavibes, run `node tests/medallion.cjs` to check the role of every published table against the three release receipts. Update `site/medallion.js` and the guide when a role changes. Test both themes on the homepage, workspace, and national dashboard. Confirm that file search, a new draft, and switching between Release and Medallion preserve previous SQL and make no new Parquet requests. Keep the private workspace asset list in sync.
- Run `node tests/paired.cjs` with `POA_RELEASE` set to the staged Pages directory. Test the extracted ZIP separately with `MOC_SITE` pointing to its `site` folder and `POA_RELEASE` unset. After publication use `POA_LIVE=1` alone. Check both desktop expansion controls, selected provider rows, draft restoration, and the two optional finance studies. Test phone and tablet widths below 1,100 CSS pixels. Expect two tabs with **Analytics** selected initially. Tap a figure to open its SQL in **Engineering**, edit it, and return via **Analytics**. Switch tabs again and verify the selection, scroll position, and draft. In both tabs, **Next** and **Back** should navigate chapters without changing tabs. Verify **Side by side** is available at 1,100 pixels. Recheck source anchors in `site/paired-evidence.js` whenever a model changes. Open the stack comparison and follow both the dbt and lineage controls.
- Set `POA_RELEASE` to the staged Pages directory and `MOC_SITE` to the extracted ZIP’s `site` folder. Run `node tests/maine-job.cjs`. Verify the initial recording, full run, failed exercise, repair, and full rerun. Confirm the failure leaves the dashboard and SQL drafts intact and damaged input stops validation. The ZIP must offer only recorded results and source for this job. Keep the [reviewed recording](../pipeline/maine_job_record.py) tied to its actual datavibes revision, project digest, financial release, and compiled SQL. Recheck all four before replacing it.
- On staged Pages, defer DuckDB-Wasm and Parquet until the visitor requests a calculation. The job loads only the 2022 worksheet partition after verifying the filing links. Inspect the margin query in **Query details**. Expect `financial_reports` and `financial_pairs` (about 8.4 MB of Parquet, plus the engine). Match the input row counts to the mounted files’ metadata, including cached files. Verify that standalone **Home** and an old compact bookmark lead to the same embedded player.
- Select financial dashboard figures beside datavibes. Verify **Matches** against the original release, with exact dollars and counts and two decimals for margin percentages. Edit the query and verify the comparison pauses. Agreement tests reproducibility. Review source accuracy separately.

- Verify the [offline extract](catalog.md) after its three parents. Run `node tests/catalog.cjs` and `node tests/workspace.cjs` against the extracted ZIP using `MOC_SITE`. Regenerate the source browser with `python -B -m pipeline.workspace` when an included file changes. Update versioned script and style URLs. For Pages, run `python -B -m unittest discover -s tests -p test_warehouse_metrics.py` and `node tests/national-metrics.cjs` with `POA_PYTHON` pointing to the project interpreter. Set `POA_RELEASE` to the staged Pages directory and run `node tests/workspace.cjs` with Playwright. Check the highlighted source, filter values, navigation, and retained edits. After publication, unset `POA_RELEASE`, set `POA_CATALOG_URL=https://apf.fyi/poa-se/site/`, and repeat the workspace checks. Compare the local and hosted manifests.
- In the full build environment, run `node tests/local-workspace.cjs` with `POA_PYTHON` pointing to the project's Python executable. This smoke test starts a temporary DuckDB session and shuts it down. Keep its address, temporary database, and local metadata off the public site.
- Record both [shared release IDs](#shared-financial-and-claims-releases) and verify the original source locks. Review the dashboard, Maine G-2 rows, study under all four editions and the claims coverage exception.
- The [coverage review](warehouse-readiness.md) and [comparison SQL](../warehouse/financial_coverage.sql) distinguish matches, ties, and different report IDs. Keep different IDs out of exact worksheet lineage. Check [calendar and fiscal editions](inpatient-history.md) separately.
- For a proposed source update [core sources](../site/sources.js) or [context sources](../site/opportunities.js). Add a stable ID, publisher link, proposed vintage, record definition, join keys, limitations, question and skill. The tracker and guide both use these files. Keep proposals visibly separate from measured releases.
- When work begins, record the observed publisher URL and date, capture timestamp and original digest per edition. Preserve input identity across corrections. For additional pipelines extend the evidence renderer and release verification to show the new input and its actual stage. Remove it from the proposal-only list once integrated. Leave unsupported stages unclaimed.
- For a new model include the SQL or code in the build identity, add checks and independent expected results, then update the selection only after validation. Reconcile counts by edition. Verify the live evidence for an individual row. Update the [delivery plan](../site/roadmap.js), this guide and [plan](../PLAN.md) for changes in demo behavior or next work.
- Run the checks, inspect an edition from the tracker, follow the original bytes and the browser data, and verify the demo across both hospital types. Track deployment, scheduling, actual monthly cost and human maintenance separately from an offline success.
