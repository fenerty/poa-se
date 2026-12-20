# Present on Admission: Standard Error

**A second opinion on U.S. healthcare data.**

[Austin Fenerty](https://apf.fyi/) · [Explore the live dashboard](https://apf.fyi/poa-se/) · [Review the source](https://github.com/fenerty/poa-se)

I trace hospital data from public filings to the decisions those numbers inform. [Reconstruct a published ranking in Maine](https://apf.fyi/poa-se/site/trace.html#ranking) or [compare patient origins at Geisinger](https://apf.fyi/poa-se/site/origins.html).

**“No margin, no mission.”** — [Sister Irene Kraus, Daughters of Charity National Health System](https://trustees.aha.org/how-boards-can-encourage-philanthropy-benefit-hospitals-and-communities)

Financial strength can support care. What do hospitals and their parent organizations report doing for their communities?

Start with [Geisinger’s patients](site/origins.html). Change the definition of the community and see what happens to a national model. Then [follow a reported dollar amount](site/trace.html) into research data and a published hospital ranking.

[National dashboard](site/explore.html) · [Check the evidence](site/proof.html?report=811195) · [Test a margin reversal](site/reversals.html?case=PA-CAH-2024) · [Hospital profiles](site/profile.html) · [Revisions](site/national.html#revision)

[Compare hospital financials](site/campus.html) · [Check earlier releases](site/editions.html) · [Geisinger leadership](site/events.html?q=Geisinger#register) · [Newsroom pilot](site/news.html)

Two Wisconsin hospitals show the same $439.6 million patient-service loss on separate Medicare reports. Follow [the investigation](docs/campus.md) to see when a second copy enters an analysis and when removing a hospital would distort it. Compare the [working timeline](docs/geisinger.md) with the [automated review queue](docs/news.md). Weekly collection is a review-only workflow template.

The [national screen](site/national.html) checks 86,216 Medicare cost reports for repeated amounts and other unusual patterns. In the 16 additional reports selected for review, independent records reconcile four amounts directly. One case comes within $2 only after two assumptions. The [case notes and methods](docs/proof.md) show how much the evidence supports and where it stops.

[Explore financial integrity](site/integrity.html) and [see which results change](site/integrity.html#research). Trace a single entry through patient revenue, operating income, annual comparisons and the state map. [Read the case methods](docs/integrity.md).

[Start with the Loma Linda case](site/signals.html) · [Compare leadership dates](site/events.html) · [Explore county needs](site/community.html) · [Review findings and assumptions](docs/watch.md)

[Open the financial atlas](site/index.html) · [Explore Form 990](site/mission.html) · [Build tracker](site/tracker.html) · [Field guide](site/guide.html) · [Project plan](PLAN.md) · [Runbook](docs/runbook.md)

The local release opens from disk. On the dashboard, choose a location, hospital type and fiscal year. Compare pooled margins with all eligible reports, then omit focused flags or all flags. In the [atlas](site/index.html), switch between patient services and overall net income. Expand a hospital row for its dates, CMS report number, source position and arithmetic.

## Run locally

Open `site/explore.html` after cloning. The checked-in extracts support the interactive site without a database or an API key. To reproduce the public edition from those extracts, run `python -B -m pipeline.pages OUTPUT_DIR` with Python 3.12 and a new directory. The [delivery notes](docs/delivery.md) explain the source lists and checks. Replaying the full research pipelines also needs the original pinned downloads, which are omitted here.

## A two-minute walkthrough

1. Open the [national dashboard](site/explore.html). Compare [Maine’s $1.18 billion entry](site/proof.html?report=800403) with [Reeves Memorial’s $28.5 million transfer](site/proof.html?report=605672). One looks like a repeated subtotal. The other has a matching expense and a district audit.
2. In [Braxton’s 2024 report](site/proof.html?report=811195), removing a repeated line still leaves $1,955,821 unexplained. The second assumption concerns pharmacy revenue. Follow the hospital column and Form 990 to check the difference.
3. Toggle the single flagged hospital in [Pennsylvania’s 2024 critical access group](site/reversals.html?case=PA-CAH-2024). A −0.58% pooled margin becomes +0.14% without it. Keeping it with figures from the audit gives −0.92%. All three views preserve the filed amounts in the atlas.
4. Compare [California short-term hospitals in 2016](site/reversals.html?case=CA-STH-2016). At least ten reports must be omitted to reverse the sign. Across 1,344 populated state, type and year groups, 46 reverse under the broad screen and two under the focused screen.

## Trace a report through the atlas

1. Open the [2024 Pennsylvania view](site/index.html?year=2024&state=PA). In this edition 64 of 128 eligible short-term hospitals had a patient-service loss. Of those, 27 posted positive net income. Switching measures shows 41 overall losses across the full group.
2. Search for [Lancaster General, CCN 390100](site/index.html?year=2024&state=PA&q=390100#hospitals). The report started July 1, 2024 and ended June 30, 2025. CMS assigns the file year by fiscal start.
3. Open the [2024 evidence](site/tracker.html#fy2024). Inspect the original file and release hash. Switch the hospital list to excluded reports to see why a specific record did not enter the map.
4. Open the [planned research](site/guide.html#proposals) and choose **Outside healthcare**. Each proposal names a question, a join, a limitation and an engineering skill.

## Follow leadership over time

The [dashboard’s statistical chart](site/explore.html#forest) holds 197 hospitals in 139 clusters fixed. Switch between shared compensation reporting and a doubling of CEO pay. The estimated margin gap for shared reporting falls from 10.19 to 0.01 percentage points after accounting for pay, system affiliation and prior margin. The final 95% interval runs from −3.55 to +3.57 points. This [exploratory comparison](docs/study.md) cannot establish a leadership effect.

The [before-and-after investigation](site/transitions.html) covers 37,283 returns in 2009–2024. The core test looks for first shared reporting from 2013 onward. Read the [study findings](docs/transitions.md), [40-return review](docs/transition-reviews.md), [design and delivery notes](docs/delivery.md) and [annual ledger](site/tracker.html#longitudinal).

## What runs today

The atlas uses 14 [CMS hospital cost-report summary files](https://data.cms.gov/provider-compliance/cost-reports/hospital-provider-cost-report) from FY 2011–2024. Their 86,212 reports include repeated providers and nonstandard periods. The map uses 61,603 eligible reports, separately by type. Of those, 58,019 match the [detailed worksheet edition](docs/national.md) on report ID, provider, year and exact dates. The rest stay in the totals. See the [financial model](warehouse/reports.sql), [quality gates](warehouse/checks.sql) and [independent recount](pipeline/reconcile.py).

The financial release and [publisher check](docs/monitor.md) pass locally. A monthly workflow is prepared but is not running on a host. The ownership and clinical pilots run locally. GitHub Pages serves a static release. The funding pipeline is planned. Claim Replay remains separate.

## From a nonprofit return to a hospital

1. [Lancaster General](site/mission.html) reports one net community benefit amount for a filing listing two facilities. Part VI names the parent and the broader affiliation. Only one listing meets the strict CMS link rule.
2. [Southern Illinois Hospital Services](site/mission.html?filing=OID-202630299349301573) connects one filing to three CCNs without tripling its community benefit. [St. David’s](site/mission.html?ccn=450431) shows why a provider match need not identify a unique filer.
3. [Compare filing groups](site/mission.html#compare) and switch the income definition for the matched sample. Read [the methods](docs/mission.md) for scope, timing, selection and why the historical system lookup is a lead rather than legal evidence.

4. [Trace the NPI at Aspirus Medford](site/mission.html?filing=OID-202631349349303833#facilities), then [compare link coverage](site/mission.html#coverage). Dated evidence adds 497 same-period links. The 278 [FY 2025 previews](site/mission.html?status=later) stay outside financial results.
5. [Explore CEO compensation](site/mission.html#pay). Inspect filer and related pay separately and test the effect of excluding recurring names.

6. [Follow Kootenai Health through a recorded transaction](site/history.html?ccn=130049). Its provider number remained unchanged across the event. [Review a merger between two CCNs](site/history.html?ccn=520204).
7. [Test the shared leadership finding](site/study.html). Compare the same 197 providers before and after accounting for prior margin. Open the model results, check both heart failure outcomes and inspect a hospital’s source records. Read the [study](docs/study.md) and [design](docs/study-plan.md).

## Rebuild from pinned inputs

Use Python 3.12 in a fresh environment. The base warehouse uses DuckDB. The study adds NumPy and SciPy. The independent audit adds statsmodels and pandas. Node is used for site checks. The commands below cover the atlas through the leadership panel. For the later investigations, restore the pinned source records and follow the [runbook](docs/runbook.md#phase-2-investigation-release) in order. The portable review copy omits raw inputs.

```sh
python -m pip install -r requirements-audit.txt
python pipeline/capture.py
python pipeline/build.py
python pipeline/nonprofit.py
python pipeline/systems.py --fetch
python pipeline/narratives.py --fetch
python pipeline/historical.py --fetch
python pipeline/npi.py --fetch
python pipeline/qies.py --fetch
python pipeline/provisional.py --fetch
python pipeline/pay.py --fetch
python pipeline/mission.py
python pipeline/ownership.py --fetch
python pipeline/outcomes.py --fetch
python pipeline/study.py
python pipeline/benefit_history.py --fetch
python pipeline/benefit_floors.py
python pipeline/pay_history.py --fetch
python pipeline/clinical_history.py --fetch
python pipeline/panel.py
python tests/audit_transitions.py
python tests/audit_study.py
python pipeline/monitor.py
python pipeline/reconcile.py
python tests/audit_mission.py
node tests/check-mission.cjs
node tests/check-study.cjs
node tests/check-panel.cjs
```

After rebuilding the national screen, run `python -B pipeline/proof.py` in a working copy. [Verify the case review and margin reversals](docs/runbook.md#independent-evidence-and-margin-reversals) before packaging with `python -B pipeline/portable.py`. The checks compare selected source bytes, report keys, exact dollars and every local group against the published results.

Run `python tests/audit_links.py` with the retained baseline `data/mission/86254ebb96738d22/mission-data.js` to verify the improvement independently. The NPPES national ZIP stays compressed locally. The public-facing browser uses selected evidence only. A checkout without generated files requires the exact locked sources. If a distribution no longer matches its checksum, recover the original from a retained copy. The [runbook](docs/runbook.md) explains non-destructive refreshes, failure handling and validation.

## Reuse and provenance

The project uses content-addressed captures, verified local release selection, an independent count check and edition-level source evidence. The map reuses the simplified 2017 U.S. Census state boundaries from the exploratory prototype, with a [geography lock](config/geography.lock.json) and license in [states.js](site/states.js). The old release, data, credentials and runtime are not dependencies.
