# Present on Admission: Standard Error

The [public dashboard](https://apf.fyi/poa-se/) is the first screen.

## Suggested project card

**Present on Admission: Standard Error**  
*A second opinion on U.S. healthcare data.*

I built a hospital finance dashboard from 14 years of Medicare cost reports. In Maine, 16 of 17 short-term hospitals lost money on patient care, yet their combined margin was positive. I traced the discrepancy to a repeated $1.18 billion entry, then checked the finding against independent hospital financial statements.

**Explore U.S. hospital finances** · [Local overview](../site/explore.html)

The chosen repository slug is `poa-se`. The portfolio address is `apf.fyi/poa-se/`. Keep the full title and Austin Fenerty’s byline together when space allows.

## A short interview path

Open [Geisinger](../site/origins.html). Only an estimated 6.6% of mapped discharges come from the hospital’s own county. Compare Danville with Wyoming Valley. Their hospital counties differ by 3.60 percentage points on poverty. The estimated patient-origin gap is 0.01 points. Show how the ordering changes under alternative assumptions. Keep the tax filer’s dollars intact. Toggle the [national comparison](../site/origins.html#model) to separate the seven dropped records from the change in geographic weights.

Next, [substitute one Maine figure](../site/trace.html#ranking). Show the change in rank and expand the two calendar years. A manager can see why the issue matters. A technical reviewer can trace the calculations to source rows. End on the [agent review](../site/news.html#triage) for a pipeline engineering conversation. Keep the scope to the interviewer’s interests.

## A three-minute walkthrough

1. **Read the result.** Select Maine on the [dashboard](../site/explore.html) for 2022, short-term. Distinguish the share of hospitals losing money from a margin pooled across patient revenue. Show the effect of each filter on both.
2. **Show the engineering.** Open the [worksheet](../site/profile.html?ccn=200033&report=800403). Trace the provider, report number, exact period and source row. Compare [one subtraction with one omission](../site/national.html#maine). A balanced financial statement can still count a subtotal twice.
3. **Try to disprove it.** Inspect [Reeves Memorial](../site/proof.html?report=605672). An audited transfer explains an equal revenue and expense. At [Endless Mountains](../site/reversals.html?case=PA-CAH-2024) exclusion changes the sign in the opposite direction from using the hospital’s audited figures. Both examples show why a rule should initiate review.
4. **Quantify sensitivity.** Reproduce [46 reversals](../site/reversals.html#sensitivity) and change the annual margin threshold. Distinguish changes in membership from a change of edition. Show the [fixed-sample regressions](../site/explore.html#forest) and [leadership study](../site/study.html). A large difference in one model can vanish when prior margin is included. Show the confidence interval and the observational limits.
5. **Make it repeatable.** Open the [tracker](../site/tracker.html#proof), the [method](proof.md) and the [build instructions](runbook.md). The review can travel as a small offline release. Raw records and analytical tables stay in the separate build environment.

## Alternative opening for a data engineering interview

Open the [Wisconsin pair](../site/campus.html?report=830141#register). Show 5,708 versus 1,097 discharges and the same loss. Change the denominator to both hospital types, then critical access alone. Explain why keeping one copy and dropping both providers ask different questions. Open [Parkland](../site/editions.html?report=783847) to show how a settlement can break a match without providing a campus revenue allocation.

Finish with [Geisinger](../site/events.html?event=geisinger-president-2024). Show the difference between an announcement, an acquisition date and later evidence of someone serving in the role. The [newsroom](../site/news.html) demonstrates a bounded ingestion job, duplicate detection, exceptions and the human decision to promote a record.

## Suggested résumé bullet

Built a reproducible hospital finance pipeline in Python and DuckDB, screened 86,216 Medicare cost reports and reconciled flagged entries to audits and tax filings. Traced 46 changes in pooled margin sign to individual reports and tested model sensitivity with clustered regression.

Use these counts with this release. Avoid calling 46 comparisons confirmed errors or counting the $1.18 billion as a financial loss or savings. The public release uses the selected portable assets, with original documents available from their publishers.
