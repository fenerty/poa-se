# Two providers and a shared financial statement

[Compare providers](../site/campus.html#register) · [Test margins](../site/campus.html#impact) · [Rerun studies](../site/campus.html#models) · [Evidence](../site/tracker.html#campus)

Which financial dollars can we add? A CMS Certification Number (CCN) identifies a Medicare provider. Its hospital, campus, tax filer and reporting entity can have different boundaries. We measure repeated values and exposure to alternative aggregation rules. No calculation here establishes improper billing, excess payments or which facility earned each dollar.

## From national screening to actual exposure

Read the 14 [CMS summary files](../config/cms.lock.json) for file years 2011–24. Verify every checksum and record position. Join by report ID, then require the edition, year, CCN and row to agree. Check revenue, expense and net income against the existing financial warehouse. Use the previously unused gross revenue, balance sheet assets, street address, charges and discharges in those same files.

Group distinct CCNs with exactly equal reporting dates and equal gross patient revenue, net patient revenue, total operating expense and overall net income. All but the last must exceed $1 million. Net income may be zero or negative. Every group has one file year. Check each comparison at its actual level of aggregation.

| Population | Reports | Testable | In exact sets | Sets | Copies beyond one | Potentially repeated net revenue |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All types | 86,212 | 82,281 | 115 | 52 | 63 | $20,858,194,189 |
| Both eligible types combined | 61,603 | 61,583 | 38 | 19 | 19 | $5,143,321,342 |
| Same state, type and year | 61,603 | 61,583 | 4 | 2 | 2 | $633,633,228 |

The populations are nested. Dollars are nominal totals over 14 files. The 19 combined sets represent 10 distinct provider numbers. All 47 eligible reports with a match anywhere remain in the atlas, including nine whose matching reports fall outside eligibility. In 17 of the 19 pairs both qualify but one is short-term and one is critical access. Pooling both types is an additional sensitivity test. The dashboard normally separates them.

Of the 52 sets, 50 have identical assets. Among the 49 with discharge counts on every report, 48 have different counts. Matching financials can accompany real differences in utilization. A patient count or provider headcount cannot simply be collapsed on a financial key.

The [national worksheet release](national.md) contains 86,216 reports and 82,283 testable rows. It also flags 115 records under the exact rule. The IDs agree in 113 cases. Two Madonna reports use different IDs across the editions. The summary uses 766922 and 791731, the worksheet uses 840024 and 844662. No cross-edition substitution is made. The [archive comparison](persistence.md) uses separately matched worksheet vintages.

### Sensitivity to a looser match

Allowing up to $10 difference on each field gives 77 sets overall, 32 eligible pairs and five within type. This is an exploratory tolerance. A non-transitive chain fails the build. For approximate comparisons retain the lowest CCN for a reproducible dollar illustration. The $10 and revenue-only diagnostics overlap the strict rule. They do not change the atlas.

Using only exact gross and net revenue gives 70 sets overall and 34 eligible pairs. The browser's case list assigns each report to the first applicable category, exact four, four within $10, gross and net within $10 only, or three close totals with divergent net revenue. The last category catches two three-provider San Francisco groups. The wider screen covers 191 distinct reports. It cannot resolve partial consolidation or tell us whether similar amounts arose from rounding.

## Independent reporting scope

Reviewed [NCCS Schedule H Part V files](../config/benefit_history.lock.json) provide two distinct facility entries on a single Form 990 for **15 of 19** eligible pairs, covering $3,472,771,277 of the repeated net revenue. Require the same object ID, EIN and tax period, distinct facility rows, aligned names, city, state and street evidence. Explicit review tolerates abbreviated directions, street suffixes and a CMS spelling of Creasy Lane as “Creasy Lance.” Janesville’s postal codes differ, so we rely on its street address, city and name. The builder rechecks period, identifiers and selected address tokens against the pinned rows. This is a targeted review of those pairs. It never assigns tax-return dollars to both hospitals.

- Franciscan Alliance’s [2011](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/201223209349305242_public.xml) and [2013](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/201443219349302889_public.xml) returns list both St. Elizabeth locations. The 2013 entries have separate licenses. In 2011 and 2013 both enter Indiana’s short-term results. Keeping one copy moves pooled margin from 5.48% to 5.64% and 2.38% to 2.53%, respectively. No state group changes sign.
- [Shelby in 2013](../site/campus.html?report=780208#register) has a street discrepancy. [The following filing](../site/campus.html?report=624272#register) spans a different period. [Mercy in 2017](../site/campus.html?report=810575#register) and [2018](../site/campus.html?report=832145#register) lack the needed same-period facility entries in our selected extracts. All four remain unresolved.
- The [Mercy 2021 filing](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202331359349317573_public.xml) lists both Janesville and Walworth. Both CMS reports show net patient revenue of $129,903,088, operating expense of $569,530,968 and total assets of $806,295,725. They have 5,708 and 1,097 discharges. That is evidence to question facility attribution. It does not supply an allocation.

## Why the sign can change

Pooled margin is summed service income divided by summed net patient revenue. Deduplicate the exact signature inside each selected population, reducing both totals together. The provider-level loss rate remains the original count. Separately omit all exposed reports, including those with a counterpart outside the population.

| File year 2021 | As filed | Count once within selection | Omit all shared reports |
| --- | ---: | ---: | ---: |
| US, both types | −2.87% | −2.83% | −2.79% |
| Wisconsin, both types | +2.39% | +4.13% | +5.88% |
| Wisconsin, critical access | −8.73% | −8.73% | +5.35% |

No state's type-specific margin reverses under exact deduplication. Excluding all reports with a match anywhere reverses Wisconsin critical access in 2017 and 2021. Those two are among the 46 broader reversals. None of the 46 is explained by removing only redundant copies inside its own group. In 2021 dropping Walworth removes an entire loss even though Janesville was outside that group from the beginning.

## Regression and event studies

The [replay](../pipeline/campus.py) calls the [same model code](../pipeline/sensitivity.py) with explicit report sets. It requires the published baseline to reproduce. The [two exclusion policies](sensitivity.md) distinguish removing questionable financial inputs from removing whole linked observations. The original peer sets, adjustment variables, clustered intervals and multiple-comparison families are preserved.

The 115 strict and 191 expanded reports have zero direct or linked impact on the selected 2024 regressions, 480 one-to-one comparisons, county analysis or historical event samples. This reflects selection. It does not make consolidated financials safe to use in a larger study. The four [direct reconciliations](proof.md) also leave these estimates unchanged. Adding Loma Linda as a separate stress test changes the matched margin estimate from +3.80 to −0.60 percentage points. Both 95% intervals include zero. A focused signal alone does not establish a data error.

The 1,884 broad flags reach five current and eight prior reports. Under financial-only exclusion the adjusted margin gap for shared pay moves from +10.36 to +10.13 points. Whole-observation exclusion gives +9.59. Do not estimate treatment effects from these comparisons. The broad rule selects partly on annual changes in the outcome.

The [independent checks](../tests/test_campus.py) regroup raw CSV rows and recompute every affected subtotal. The full workspace also contains a short executable notebook in notebooks/campus.ipynb. Keep CCNs and report numbers as text when reading the export.
