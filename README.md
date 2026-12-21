# Present on Admission: Standard Error

**A second opinion on U.S. healthcare data.**

[Austin P. Fenerty](https://apf.fyi/) · [Hosted edition](https://apf.fyi/poa-se/) · [Case studies](site/library.html)

I trace hospital numbers from public filings into published conclusions. I check whether the sources describe the same people, place and time, then test what changes when they disagree.

## Start with one question

[What put Eastern Maine at the top of the list?](site/explore.html) A ranking put it $338 million ahead of Maine Medical Center. The state’s accounts put it $662 million behind. Switch between the two sources, then see what happens to Maine’s combined margin when you leave one hospital out.

| If you have time for one more | Try this |
| --- | --- |
| Two nearly identical poverty rates in different communities | [Compare where Geisinger’s patients live](site/origins.html) |
| A definition that reverses a trend | [Check the workers behind Geisinger’s contract labor figure](site/labor.html) |
| A federal estimate you can reconstruct | [See which Arizona hospitals stood to gain](site/retirement.html) |
| An engineering decision you can reproduce | [Match ten revenues to 6,069 rows](site/observatory.html#maineMatch) or [trace a $34.5 million difference to a worksheet line](site/observatory.html#lineage) |

## Go straight to the work

- [National dashboard](site/dashboard.html). The dashboard tests exclusions. The atlas shows original filings. Profiles, ownership records and Form 990s provide context.
- [Engineering](site/observatory.html). The Medicare warehouse preserves distinct editions. Compare provider identifiers or trace all 119 wage differences to individual lines.
- [Methods](site/guide.html) explains the calculations and limits. [Sources & checks](site/tracker.html) shows where to verify each result.
- [Search the research archive](site/library.html?topic=archive) for earlier leadership studies, experimental analyses and unresolved leads.

## Run locally

Open `START.html` after extracting the complete review ZIP. In a prepared workspace, open `site/explore.html`. Each works offline. Publisher links require internet access. The updated portfolio is verified locally and the hosted edition may differ.

The [project plan](PLAN.md) describes how work is selected. The [runbook](docs/runbook.md) covers source capture, validation and releases. Keep the source bytes and warehouse local. The portable package contains browser extracts, supporting code and evidence.

## Rebuild from pinned inputs

<details>
<summary>Reproduction environment and earlier pipeline commands</summary>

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

</details>

## Reuse and provenance

The project uses content-addressed captures, verified local release selection, an independent count check and edition-level source evidence. The map reuses the simplified 2017 U.S. Census state boundaries from the exploratory prototype, with a [geography lock](config/geography.lock.json) and license in [states.js](site/states.js). The old release, data, credentials and runtime are not dependencies.
