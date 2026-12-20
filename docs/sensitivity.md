# How much do flagged reports affect the findings?

This diagnostic replays published comparisons using two sets of CMS report numbers. A flag prompts review. Removing a row changes the sample and can favor hospitals with steadier finances, especially when a large margin change triggers a flag.

## Two ways to exclude an observation

**Financial inputs only** (`dependent`) removes flagged numbers from analyses that use them. A questionable margin affects models where margin is the outcome or a predictor. The same report’s provider link, bed count and geography remain available. Benefit and compensation come from tax filings. Heart failure rates come from CMS quality releases. The county models use survey and geographic measures alongside filing and hospital characteristics. None of those values is derived from a patient revenue entry.

**Whole observation** (`complete`) additionally drops linked observations even where their measured outcome comes from another source. This tests sensitivity to sample composition. Neither approach changes a filed amount, replaces a report with another year or redefines an executive’s reporting status.

## What changes in the national screen?

The broad screen includes all flagged eligible reports. The narrow screen retains only those meeting a focus rule. The figures below use the selected 2011–2024 financial release. Each analysis has its own denominator. Differences and regression slopes are in percentage points.

| Analysis | Original | Narrow, financial inputs only | Broad, financial inputs only | Broad, whole observation |
| --- | ---: | ---: | ---: | ---: |
| 2024 margin per doubling of pay | 3.828 | 3.828 | 3.757 | 3.540 |
| 2024 margin difference for shared reporting | 10.362 | 10.362 | 10.129 | 9.592 |
| Benefit share per five points of margin | −0.324 | −0.324 | −0.349 | −0.322 |
| Mean margin change around shared reporting | 2.485 | −1.958 | −1.958 | −1.958 |
| Change relative to matched peers | 3.800 | −0.598 | −0.598 | −0.535 |

The peer comparison changes direction when Loma Linda’s 2014 endpoint leaves the sample. Its original 95% interval spans −4.63 to 12.23. With either financial exclusion it spans −4.52 to 3.33. Both include zero. No clinical rate or Schedule H amount was recomputed from financial data.

## How the samples are rebuilt

- **2024 study.** Five of 478 eligible observations have a broad current flag and eight have a flagged prior report. One has both. Whole-observation exclusion retains 466. The narrow screen touches one prior report only. The six follow-up models always share the same sample because their final step uses prior margin. The main models, planned checks and Holm families follow the [study plan](study-plan.md). Linkage, the shared-pay definition and study clusters remain fixed.
- **County.** Five of 451 matched observations have current flags. The broad whole-observation check leaves 446 and rebuilds connected groups from county, system and study group. No preceding margin enters these models.
- **Mission.** Both loss groupings depend on the selected financial report. Excluding five of 480 pairs leaves 475, including 127 overall losses and 277 patient-service losses. Each group reports median benefit relative to expenses and median assistance and Medicaid shares of net benefits. Separate direct-link and confirmed-link subsets use the same rules. The 1,333 comparable tax filings and 563 matched pay disclosures do not depend on these groupings.
- **Historical study.** Check the selected before and after report numbers on both sides of each match. Both screens directly affect one of 20 margin changes and zero peer endpoints. The wider linkage check includes the same filer’s linked annual reports in either anchor year or overlapping the interval from the first outcome window through the last, including the intervening period. It also catches one peer’s report 833121. Whole-observation checks apply this same linkage window to the filing and clinical comparisons.

Keep the original matches. A flagged peer drops its entire matched set for that analysis. The focal observation remains eligible for the unpaired summary unless independently excluded. Rebuild the connected groups and uncertainty from surviving sets using the [historical design](transition-plan.md). Small samples can retain descriptive estimates while inference is withheld. Recalculate Holm adjustments within each family, so an unchanged coefficient may have a different adjusted probability.

## Replay

From the project root run `python -B -m unittest discover -s tests -p test_sensitivity.py -v`. The tests reproduce the published baselines, exercise known reports and check contamination of a peer set. The [module](../pipeline/sensitivity.py) accepts `run(broad, narrow)` with sets of report ID strings. Each release is checked against its manifest. The operation is offline and returns JSON-compatible results without modifying any source or previous analysis.
