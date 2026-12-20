# Shared leadership, margins and the mission of care

[Open the Research Lab](../site/study.html) · [Provider history](../site/history.html) · [Design record](study-plan.md) · [Source ledger](../site/tracker.html#study)

**The cross-sectional margin difference is substantial. The evidence that shared leadership explains it is weak.** Among 208 hospitals with a classifiable role, the 78 sharing a compensation record with a second employer reported an average patient-service margin of 1.17%, compared with −9.66% for the other 130. Matching on observed hospital characteristics through regression gave a 10.36 percentage point difference. These are equally weighted hospital observations.

A separate, post hoc calculation asked how much difference remains when two hospitals start with similar margins. In the same 197 hospitals with usable prior reports, the gap was already 8.95 points in the prior year and 10.34 points in the current year before adjustment. Common leadership could have existed in both years. We cannot date a leadership change or assign an effect to one.

## Why historical identity matters

The [hospital transaction file](ownership.md) contains 779 self-reported records. A buyer and seller shared the exact provider number in 650 records. For example, [Kootenai Health](../site/history.html?ccn=130049) kept CCN 130049 and the same NPI despite a change in Medicare enrollment on January 1, 2024. An unchanged CCN cannot establish continuity of ownership. Conversely, a different buyer CCN on a merger record does not prove a new name for the same campus.

The [history model](../pipeline/history.py) orders 86,212 reports by actual start and end dates for 7,130 CCNs. It preserves every source edition and record number. A transaction maps once per involved CCN and source row, including when the same CCN appears on both sides. The seller’s report covering the day before an event and the buyer’s report covering its effective date were both present for 454 records. These are date locators. Six of 1,392 matched listings span a reported event, including one of 480 financial pairs. The filing page flags each collision. One report may span the event. An absent report can reflect limited observation years.

Of the observations, 66,093 had a preceding adjacent full report with the same normalized name and site, the same type and no recorded event across the pair. Another 2,104 had a different normalized name at a consistent site. Both are site sequences, with only the first category eligible for the prior-margin check. A different street or city, uncertain address, gap, irregular period, overlap, provider type change or transaction breaks the sequence. Physical sites and legal owners are distinct. Missing transactions, especially before 2016, cannot prove stability. [All 16 earlier QIES exceptions](identity-reviews.md) have supporting evidence at provider scope. These manual notes leave the automatic test and original matches unchanged.

## Analytic population

- Start with [480 unique filing and report pairs](mission.md). Exclude Kootenai for its opening-day event and Assumption Community Hospital for missing beds. Of the remaining 478, 215 have positive reconciled [CEO compensation](pay.md). The financial model without a pay exposure uses all 478.
- Identify [recurring roles](leadership.md) among 563 qualifying returns before selecting hospital pairs. Require distinct EINs and identical normalized name, positive combined amount and five pooled pay components. This yields 189 returns in 51 groups. For the hospital comparison, seven of 215 positive-pay roles are ambiguous repeats and are excluded. A name seen once can still represent a shared executive. No disclosure proves who manages a campus. Different payer splits can reflect the filer’s perspective on one compensation package.
- Measure operating performance as patient-service income divided by positive net patient revenue. The [financial model](../warehouse/reports.sql) requires the numerator to equal net patient revenue less total operating expense. Other income is excluded. This is a narrower measure than an operating margin based on all operating revenue. Use the reported [Schedule H](https://www.irs.gov/pub/irs-prior/i990sh--2024.pdf) Part I line 7k percentage of expenses for net community benefit. Financial assistance mix is the assistance amount divided by net benefit. Payroll is calendar 2024 and annual reports can end in 2025.
- The [CMS heart failure measures](outcomes.md) use overlapping, multi-year observation windows. Require state and CCN agreement and no recorded event in the outcome window. Remove missing and footnoted scores. Among 478 financial observations, 363 have an eligible readmission rate and 347 have an eligible mortality rate. CMS flagged its own national comparisons and confidence intervals as inaccurate. Neither enters the model. We use reported point estimates and compute separate uncertainty for regression coefficients. The measures cover different populations and some care occurred before the compensation year.

## Seven primary comparisons

Each estimate is a percentage point difference in the outcome, adjusted for log bed count, rural status, critical access status and broad US region. For pay, each step doubles total compensation. For margin, each step adds five percentage points. Leadership compares recurring component matches against names observed once.

| Exposure → outcome | Hospitals | Connected groups | Estimate | 95% interval | Holm p |
| --- | ---: | ---: | ---: | --- | ---: |
| Pay → margin | 215 | 145 | +3.83 | +2.08 to +5.57 | 0.00016 |
| Pay → benefit share | 215 | 145 | −0.38 | −1.44 to +0.69 | 1.000 |
| Margin → benefit share | 478 | 257 | −0.32 | −0.49 to −0.16 | 0.00065 |
| Shared role → margin | 208 | 142 | +10.36 | +5.88 to +14.84 | 0.00007 |
| Shared role → benefit share | 208 | 142 | −1.34 | −3.03 to +0.35 | 0.478 |
| Shared role → 30-day readmission | 166 | 116 | +0.09 | −0.47 to +0.66 | 1.000 |
| Shared role → 30-day mortality | 157 | 111 | −0.25 | −0.89 to +0.38 | 1.000 |

Three associations met the prespecified 0.05 threshold after correction. The margin and community benefit association is an accounting comparison. Operating costs, payer mix, Medicaid shortfalls and local needs can influence both quantities. A lower share does not establish fewer dollars or less community impact. The clinical results do not rule out differences of practical importance.

## Follow-up after seeing the primary results

Keep the same 197 hospitals and 139 connected groups in each row. The 70 shared-role observations and 127 with a name seen once all had an eligible preceding report. The additional system variable measures whether a 2023 system ID was observed in the pinned extract. It cannot recover missing affiliations or the true ownership structure.

| Controls used for the patient-service margin outcome | Shared role, points (95% interval) | Per doubling of pay, points (95% interval) |
| --- | --- | --- |
| Hospital characteristics, separate models | +10.19 (+5.34 to +15.04) | +4.15 (+2.00 to +6.30) |
| Both exposures together plus a recorded system indicator | +5.31 (−0.37 to +10.98) | +1.37 (−0.87 to +3.61) |
| Also include preceding patient-service margin | +0.01 (−3.55 to +3.57) | +0.95 (−0.29 to +2.20) |

Prior margin may already reflect earlier leadership. Adding it changes the comparison to hospitals with similar starting performance. These exploratory intervals are pointwise. They are not a test of whether the coefficients changed significantly between models.

## Checks and limits

The [calculation](../pipeline/regression.py) uses ordinary least squares with cluster-robust CR1 standard errors. The [cohort code](../pipeline/cohort.py) connects all comparable returns through any observed common 2023 system or recurring normalized name, including transitive connections. Unlinked returns stand alone. One cluster can contain hospitals on both sides of a comparison. Use a t reference with cluster count less one degree of freedom and separate Holm correction for the seven primary and six secondary tests. See the [design](study-plan.md) for sample minimums, units, timing and the pre-existing descriptive comparisons.

The shared-role margin estimate was +10.63 points when requiring QIES confirmation, +10.27 with identical payer details and +9.34 after limiting extremes. Leaving out one connected group at a time gave +9.35 to +10.96 points. These checks assess sensitivity to coding and large observations. They cannot correct for reverse causation, systematic differences in who files, or unmeasured confounding.

Of six additional exploratory comparisons, only positive related-organization pay versus none and margin met that family’s threshold (+9.68 points, 95% interval +4.53 to +14.82, adjusted p = 0.00171, 215 hospitals). That flag overlaps the shared role proxy. The other five tests covered related pay and benefit share, pay and each clinical outcome, and pay or shared roles and the assistance mix. The [results](../site/study.html?family=secondary#results) expose all estimates and uncertainty.

## Reproduce and extend

See the [runbook](runbook.md) for the pinned environment and study rebuild. The [independent audit](../tests/audit_study.py) reconstructs the analytic cohort and cluster membership and uses statsmodels to check all 13 regressions, Holm values, 44 sensitivity results, one-group deletions and all six additional estimates. The [manifest](../data/studies/3ef3f3ddf1a2c047/manifest.json) identifies the selected study data, ancestors, model files and five Parquet exports. The record identifier for the pay evidence is a filing object ID. In the role export, use `components` for the main proxy and `shared` for the broader name-plus-total rule. In the analysis rows, `shared` is the final binary component-based exposure with ambiguous observations left null.

A next test would establish start dates using repeated filings and compare within-hospital changes against similar hospitals with no observed change. Use outcomes from later non-overlapping windows, check pre-trends and separate mergers from leadership changes. One year of role evidence cannot support that design.
