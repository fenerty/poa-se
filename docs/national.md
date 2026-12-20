# Financial integrity across US hospital reports

[Read the investigation](../site/national.html) · [Choose a provider](../site/profile.html) · [Release ledger](../site/tracker.html#national)

The first question a researcher should ask of a number is what it represents. A check that patient revenue minus expenses equals patient-service income can pass even when a transfer or repeated revenue sits in the numerator. These screens find reports worth reading. They cannot measure a hospital’s clinical quality or assign responsibility for an entry.

## How many more?

Across the FY2011–24 [CMS 2552-10 files](https://www.cms.gov/data-research/statistics-trends-and-reports/cost-reports/hospital-2552-2010-form), 86,216 reports represent 7,131 distinct Medicare provider numbers. CCNs can change hands and can cover several facilities. The [original screening logic](../pipeline/screen.sql) surfaced 1,995 distinct report IDs across its subtotal, expense, concentration and annual-change checks. The current screen flags **2,477 reports across 1,055 CCNs**, including 578 additional reports across 245 CCNs. The union is 2,573. There is no assertion that 2,573 filings are incorrect.

The difference between the earlier and current populations matters. The atlas summarizes 86,212 reports. Matching the same file year, CCN, dates and report number to the current worksheet release gives 82,027 exact links. Among 61,603 atlas-eligible reports, 58,019 link. Those links agree on patient revenue, operating expense, service income and overall income. We never borrow cells from a different revision. The earlier annual-change screen has 1,619 alerts from 50,741 pairs. This release can attach 1,523 of those to current ending reports among 47,488 pairs. The other 96 remain visible in the [original screen](../site/signals.html#search).

The focused checks identify 22 reports across 19 provider numbers. The original exact subtotal and expense checks surfaced six. All six recur, 16 more meet an exact check, and 14 of those 16 were entirely absent from the old list. The four earlier investigations were selected by a separate peak test. Their count is not the baseline for the national expansion.

## How we read the worksheets

The [extraction](../pipeline/statements.py) reads compressed RPT, ALPHA and NMRC records. It preserves the five-digit line code, column and one-based record number. Worksheet codes G200000, G300000 and G100000 appear as G-2, G-3 and G-1 in the profiles. For instance, line 02702 is 27.02. Summing only 02700 misses it. The inpatient and outpatient columns contribute to column 3, so none of the checks adds those three columns together. A blank is preserved separately from zero.

| Check | Reports testable | Reports flagged |
| --- | ---: | ---: |
| Same-side G-2 line 27 repeats subtotal | 40,691 | 3 |
| G-2 revenue component equals operating expense | 81,710 | 2 |
| G-2 revenue component equals other expense | 26,342 | 10 |
| Equal separately reported revenue entries | 40,153 | 7 |
| Material accounting identity difference | 85,094 | 0 |
| Identical totals across CCNs | 82,283 | 115 |
| Gross and net both repeated in the next period | 70,162 | 149 |
| Line 27 including sublines at least 40% of gross | 40,678 | 735 |
| Blank allowances, high margin and gross equal to net | 73,794 | 48 |
| Absolute annual movement of at least 30 points | 47,488 | 1,523 |

The first five are the focused screen. The wider screen includes all ten. Counts overlap. The [rules](../pipeline/national_rules.py) require at least $1 million for exact positive repeats, expense matches and concentrated revenue. The accounting check requires a difference of at least $1 million and 1% of the larger absolute amount. It checks reported inputs only, including whether G-2 revenue and expense totals carry to G-3, whether G-3 gross, deductions, income and expenses reconcile, and whether net income carries to G-1 column 2. At least one complete identity is required. Passing this subset cannot establish completeness or accuracy. Profiles show the first supporting match per rule. A single report can trigger multiple rules.

The remaining flags describe context. Identical gross revenue, net revenue, operating expense and overall income on the same dates across CCNs can indicate shared statements. Consecutive gross and net matches require contiguous, unique full periods. The allowance rule looks for gross equal to net at $10 million or more and a margin of at least 50%. It was prompted by South Nassau and is exploratory. The change rule uses the previously verified historical continuity path and flags the later period. A high margin, missing allowance or large movement can reflect the accounting convention, the denominator or a genuine event.

## Three stories and three different decisions

**Bangor, Maine.** [Eastern Maine Medical Center](eastern-maine.md) repeated $1,179,340,387 in two inpatient cells. Taking one occurrence out gives the exact gross figure from the state report. For Maine’s 17 short-term hospitals in FY2022, reported combined service income of $67,672,867 becomes −$1,111,667,520 under that illustration. The pooled margin goes from +1.00% to −19.83%. Omitting the whole hospital produces −19.40%. The latter two are sensitivity tests. The filed values stay in the atlas.

**Oceanside, New York.** [South Nassau](../site/profile.html?ccn=330198&report=813015) illustrates why we archive vintages. The earlier record 719990 shows no allowance value. The later record 813015 includes $3,028,142,348. Gross revenue and expense are unchanged. Both snapshots describe the same 2021 period. Treating the later figure as a new year would manufacture a trend. [Revision methods](revisions.md) separate the sparse FY2022 snapshot and distinguish changed identifiers from changed financial fields.

**Bernice, Louisiana.** [Reeves Memorial](../site/profile.html?ccn=191326&report=605672) has a positive $28,485,425 intergovernmental transfer entry on G-2 line 27.01 and the same amount on G-3 line 27.03 as an expense. Service income of $27,446,800 plus other income of $1,613,306 less other expenses of $29,352,746 yields an overall loss of $292,640. In 2016 and 2017 the equal pairs are $16,454,575 and $19,056,375. The appropriate question is how to interpret operating performance when a transfer and its offset enter different sections. No alleged misconduct follows from these matches.

## What changes downstream?

The [sensitivity analysis](sensitivity.md) uses 15 focused and 1,884 broadly flagged eligible reports. These sets drive automated replay of published analyses. Excluding focused reports changes the sign of pooled service margin in two of 1,344 nonempty state, hospital type and year combinations, Hawaii critical access in 2015 and Maine short-term in 2022. Wider omission changes the sign in 46 combinations. It also changes the sign for US short-term hospitals in 2011 and 2018, both close to zero initially. Selecting reports for extreme results and omitting them can itself bias a conclusion.

The atlas counts a service loss when service income is negative. The pooled margin divides total service income by total net patient revenue. All omissions remove whole reports from both numerator and denominator. Unlinked reports remain in the baseline and omission calculations. The archive scenario uses the same matched hospital periods on both sides, with comparable margins and reported overall income. Do not compare this smaller paired cohort to a full-year population as though only the dollar values changed.

The site preserves all selected findings and each scenario separately. Work from the [runbook](runbook.md) to verify a local build or inspect a future release. No network call is needed to open the browser edition.
