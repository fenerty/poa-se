# Shared leadership reporting over time

[Open the investigation](../site/transitions.html) · [Annual disclosures](../site/transitions.html#filers) · [Design record](transition-plan.md) · [Verification](../tests/audit_transitions.py)

**A typical hospital in this small sample showed little change in patient-service margin.** Ten margins rose and ten fell. The median movement was −0.12 percentage points. The mean rose 2.48 points, but it fell 1.96 points when we omitted a single unusual report. We found no statistically reliable margin difference from peers. The benefit and clinical samples were too small for the planned tests.

## What changed

An observation enters at the first recorded change from one qualifying CEO name in a year to the same positive five-component compensation package and name reported by at least two distinct employers in the following year. We compare the filings within each employer. The role in the second year can be filled by a different person. Missing roles do not count as independent leadership. We require consecutive complete reporting periods, a resolved return for each EIN and year, and no earlier accepted shared observation.

We found **67 first reporting changes** from 2013 through 2024. For 50 of those, even the normalized CEO name was unchanged. Thirty-three had a repeated package again the following year, two had a name seen once, and 32 lacked a classifiable next-year observation. A new filing, reporting change or affiliation can create a first appearance. [The review of 40 original XML returns](transition-reviews.md) found no precise local appointment dates for the 20 hospitals in the primary margin sample. Results describe reporting patterns. They cannot isolate the effects of installing shared leadership.

## What we can measure

The [NCCS catalog](https://nccs.urban.org/nccs/catalogs/catalog-efile-v3_1.html) supports 16 tax years of Part VII, Schedule J and Schedule H data. The [pay audit](pay_history.md) covers 37,283 filings from 3,187 EINs. Of 35,416 eligible filings, 12,888 reconcile across the two compensation forms. Another 2,893 have usable Part VII-only amounts. They stay out of the comparisons. Each row represents a filing, never a unique person or a national payroll total.

- **2009–2011** · The early Schedule J lacks job titles. Use a unique normalized name, explicit officer status and the dollar checks for historical display. In 2009 just 183 returns passed. Exclude this period from the core switch definition. In 2009 Part V also listed broader healthcare facilities.
- **2012–2024** · Both forms have titles. Require an exact role and name tie with a unique current CEO, reconcile the amounts by payer and preserve ambiguous cases. The 10,800 matched roles in these years support the first possible consecutive comparison in 2013.
- **Different scope from the first study** · Candidate peers come from all eligible hospital filings before applying community benefit eligibility. A clear Part VII peer can block a singleton classification without qualifying for a shared match. The original study screened benefits first. The 2024 backfill therefore has 874 reconciled observations across 2,173 eligible returns. The earlier 909 figure included cases before excluding group, duplicate and partial returns. The 563 count described the benefit comparison subset.
- **Provider evidence** · [Annual linking](../pipeline/panel_links.py) requires a single hospital listing and identical fiscal dates. Direct earlier links use the normalized name, numbered street, city and state. A previously verified alias must match the same EIN, full normalized listing, CMS name and site, and a unique uninterrupted reporting sequence. This retrospective procedure can use later identity evidence. The original 2024 decisions remain pinned. Exclude known ownership events during the report and reuse of a report across eligible single-hospital returns. The panel has 11,712 such linked filing-years. This is a narrower population than the full Atlas or the initial Form 990 explorer.
- **Timing** · Set aside the entire switch calendar year. The pre-period ends before January 1 and the post-period begins after December 31. For a June fiscal year end, the selected pre-period can be labeled two tax years before the reporting change. On both sides require fiscal adjacency, the same EIN and an uninterrupted site sequence. Never allocate benefits to a campus.

## What we observed

| Measure | Pairs | Before | After | Mean change, points | Median change, points |
| --- | ---: | ---: | ---: | ---: | ---: |
| Patient-service operating margin | 20 | −0.38% | 2.11% | +2.48 | −0.12 |
| Net community benefit / expenses | 13 | 8.60% | 9.53% | +0.93 | −0.47 |
| Heart failure readmission | 5 | 22.72% | 21.78% | −0.94 | −0.50 |
| Heart failure mortality | 9 | 12.86% | 12.72% | −0.13 | −0.90 |
| Benefit / expenses across comparable filers, including those without unique links | 35 | 8.24% | 8.49% | +0.25 | −0.29 |

Each sample is different. Rates are averaged with equal hospital or filer weights. Changes use unrounded values. Clinical rates are risk-standardized and observed over multi-year windows. Percentages are not raw patient counts. The last row is an additional filing-level comparison.

**A consequential report.** [Loma Linda University Medical Center](../site/history.html?ccn=050327) reported −6.13% in [FY 2012](../site/index.html?year=2012&state=CA&type=STH&q=050327#hospitals) and +80.77% in [FY 2014](../site/index.html?year=2014&state=CA&type=STH&q=050327#hospitals). Reports 748204 and 742827 show net patient revenue increasing from $1.052 billion to $6.414 billion, while reported beds dropped from 793 to 323. FY 2015 net patient revenue was $846 million. The financial arithmetic ties. The reason for the abrupt change in scope or amounts is unresolved. Keep it in the original result, show the median and test omissions explicitly. The 19 observations without this extreme case are different from the 19 with matched controls.

For 11 hospitals whose shared reporting persisted the next year, the mean margin change was −2.54 points. Only three paired hospitals also had a different name label and a peer with a previously classifiable role. The separate [Schedule H reconciliation check](benefit_history.md) expands benefit pairs from 13 to 16 when reported category totals explain discrepancies after applying a zero floor. The mean change becomes +0.71 points. These are sensitivity checks.

## Matched changes

| Outcome | Cases with peers | Distinct peers | Connected groups | Case change | Peer change | Difference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Margin | 19 | 55 | 11 | +2.60 | −1.20 | +3.80 |
| Benefit share | 12 | 29 | 6 | +1.05 | −0.76 | +1.81 |
| Readmission | 5 | 15 | 4 | −0.94 | +0.31 | −1.25 |
| Mortality | 9 | 27 | 6 | −0.13 | −0.61 | +0.48 |

We matched up to three comparison hospitals per case on the same calendar and outcome windows, facility type and rural status. Baseline bed count had to be positive and within a factor of two. Prefer the closest size. Exclude the same EIN, provider and known system. Require a name seen once in both years and no observed prior or subsequent sharing within the measurement horizon. Unknown later disclosures can mask exposure. Missing 2023 system IDs and the use of a single historical system snapshot can miss relationships or misstate earlier ones.

Subtract the average change among each case’s peers and weight each case equally. Connect repeated hospitals, employers, executive names and system identifiers for uncertainty estimates. The only comparison with at least ten matched cases and ten groups was margin. Its 95% t interval was **−4.63 to +12.23 points** with p = 0.339, Holm-adjusted p = 1.000 across four planned outcomes. Eleven groups give imprecise uncertainty. Other tests were withheld. An inconclusive result cannot establish equivalence. Hospital selection, contemporaneous changes, reporting practices and untested parallel trends prevent causal interpretation.

The [clinical history](clinical_history.md) includes 144,638 hospital-measure observations, including unavailable rates, in 15 periods per endpoint. Require the same CCN, state and measure population, no quality footnotes or known transaction, no intervening site discontinuity in available reports, and non-overlapping windows outside the switch year. Four of five readmission pairs and eight of nine mortality pairs have a shortened or pandemic-affected window. Early periods come from a preserved research archive. The latest readmission denominator also includes Medicare Advantage, so it cannot be compared with a fee-for-service-only period.

## Further work

Prioritize independently dated leadership appointments, eligibility shifts, and review of reporting scope at large margin jumps. A valid event study needs evidence of exposure timing and enough untreated comparison histories to assess earlier trends. See the [design record](transition-plan.md), the [panel pipeline](../pipeline/panel.py), and [multiple-period comparison considerations](https://arxiv.org/abs/1803.09015). This project uses descriptive matched changes, with no claim to estimate a causal treatment effect.
