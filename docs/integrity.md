# Financial integrity and the reach of unusual entries

[Open the cases](../site/integrity.html) · [Compare research results](../site/integrity.html#research) · [Original screen](watch.md)

The same dollar amount can have a different meaning depending on where the hospital reports it. These three investigations follow the additional peaks from the national line 27 screen. The original reports remain intact. The tests are illustrative and cannot establish a filing error, intent or the correct accounting treatment.

## A single report at three levels

| Case | Report | Filed service margin | Scenario | Overall net income under scenario |
| --- | --- | ---: | ---: | ---: |
| [Kauai Veterans Memorial](kauai.md) | 627251 | 41.72% | −39.71% | $1,117,188 |
| [Muscogee Creek Nation](muscogee.md) | 664093 | 41.46% | −94.42% | $19,682,500 |
| [AD Hospital East](ad-east.md) | 820416 | 91.52% | −186.17% | −$39,183,363 |

For Hawaii remove the single revenue entry that equals all operating expenses. Keep the expense. For Oklahoma move the transfer from patient revenue to other income. For Texas treat the offsetting expense as a patient revenue deduction, reducing revenue and other expenses by equal amounts. In both reclassifications overall income stays fixed. Operating expenses stay fixed in all three. Service margin is service income divided by net patient revenue. The ratio can fall below −100% when expenses exceed twice the remaining revenue.

In Hawaii the state financial report uses the year ending June 2016, which CMS places in the 2015 file. The operator’s hospital-level net patient revenue differs by $43,388,586 from the filed number and by $436,693 under the illustration. The expense and revenue bases differ. Neither the Texas survey nor the federal funding records in Oklahoma support a direct substitution. The 167-day Dallas filing is a comparator only.

## The atlas and the pooled margin

Each state and US comparison uses exactly the atlas file year, hospital type and inclusion rules. A hospital with service income below zero counts as one loss. Omission removes one report from the denominator. The scenario retains the denominator. The additional pooled margin is the ratio of aggregate dollars and is sensitive to the size of the entry.

| File year and type | State losses as filed | Omit report | Test scenario | State pooled margin filed → test | US loss rate filed → test |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hawaii 2015 critical access | 8/9 | 8/8 | 9/9 | +4.18% → −30.06% | 68.45% → 68.53% |
| Oklahoma 2016 short-term | 35/75 | 35/74 | 36/75 | +3.46% → +3.12% | 50.81% → 50.85% |
| Texas 2023 short-term | 103/267 | 103/266 | 104/267 | +1.52% → +0.75% | 55.61% → 55.64% |

The Hawaii pooled margin is −26.74% with Kauai omitted. The other eight hospitals all reported service losses, regardless of any accounting assumption. All three scenarios preserve the signs of the individual overall net income amounts. The counts of overall losses stay the same under the scenarios.

## Alerts and comparisons

Every reviewed peak enters two eligible year-over-year comparisons. In the original 50,741 pairs, 1,619 have an absolute margin change of at least 30 points and 186 meet the revenue test. Omission removes six pairs, leaving 1,613 and 181 alerts respectively. No gap is bridged. Applying all three scenarios keeps all pairs and gives 1,614 and 182 alerts. Five of the six margin alerts fall below the threshold. The 2023–24 AD Hospital East change remains large and reverses direction. The first Muscogee movement is 29.968 points under the illustration. Tests use full precision.

The report numbers were checked against all annual links. The Muscogee provider number appears on two earlier Okmulgee Memorial filings in 2011 and 2012, across a break in continuity. None of the three peak reports enters the reporting study. None of the three providers appears among the selected hospitals or matched peers for margin, community benefit, heart failure mortality or readmission. Their exclusion leaves the estimates unchanged. They are also absent from the 478 eligible 2024 pairs, their prior-year financial links and the 451 linked county observations. We verified non-overlap directly instead of treating missing observations as zero.

| Shared CEO pay reporting | Unmatched mean change | Matched cases | Difference beyond peers | Nominal 95% interval | Raw p |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original and excluding the three | +2.48 pp (20) | 19 | +3.80 pp | −4.63 to +12.23 | .339 |
| Also exclude Loma Linda | −1.96 pp (19) | 18 | −0.60 pp | −4.52 to +3.33 | .743 |

For this separate sensitivity, remove only the treated margin pair with post-report 742827 and its own comparison set. Keep the published peers for every other treated case. Reconstruct clusters from overlapping employers, providers, historical systems and executives. Removing a connection can split a cluster. The number of groups goes from 11 to 12 and distinct peers from 55 to 53. Both intervals span zero. This exploratory analysis does not change the original multiplicity adjustment or infer an effect of leadership. The other outcome definitions stay unchanged.

## Reproduction

The [source ledger](../site/tracker.html#integrity) links to 20 external source notes and two NBER archive editions. [Seven annual CMS archives](../config/worksheet.lock.json) already used by the national screen supply the current records. Eleven RPT records match summary numbers, CCNs and exact dates. The [cell trace](../data/raw/cases/trace.json) preserves 494 selected ALPHA and NMRC values, including descriptions, physical record numbers, G-1, G-2, G-3, A, C and S-series fields. Historical [NBER snapshots](../config/case-archives.lock.json) reproduce all 93 selected values for the same Hawaii and Oklahoma reports. They are the same report IDs, so they provide no evidence about an earlier amendment. No comparable 2023 NBER snapshot was available in this archive.

The [model](../pipeline/integrity.py) verifies the source hashes and reproduces both state and national atlas baselines before applying alternatives. External evidence stays separate from numeric replacements. Independent tests rebuild counts from browser shards and peer uncertainty using a separate graph traversal. Use the [runbook](runbook.md) to reproduce the release.
