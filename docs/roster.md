# Does adding low-volume hospitals bring us closer to CMS’s published intervals?

Austin P. Fenerty · Present on Admission: Standard Error

**Closer on average, with fewer exact matches.** Adding 12,636 low-volume entries in public provider order cut average endpoint error by 15.7% in August. Both ends matched on 729 of 28,514 intervals (2.56%), down from 851 (2.98%). A smaller typical miss can coexist with fewer hits at the exact published tenth. For example, moving two misses from 0 and 0.5 points to 0.1 and 0.2 reduces the total error while losing the exact hit.

[Try the 1–24 slider](../site/paired.html?demo=roster&v=rosters2) · [Original join experiment](interval-join.md) · [R simulation](../pipeline/roster.R) · [Reviewed aggregates](../site/roster-data.js)

[Why did mortality and readmissions split?](interval-width.md) The follow-up traces the 25-case rule in both CMS packages and compares simulated and published widths on the same 28,514 August intervals.

## Which part of the idea worked?

For **hip and knee complications**, adding 1,331 entries improved the average miss from 0.2752 to 0.1515 percentage points. Exact matches rose from 30 to 117 of 1,706. For **hip and knee readmissions**, adding 1,336 entries raised the miss from 0.1391 to 0.2738. Exact matches fell from 96 to 18 of 1,695. Those opposite directions held at every fixed count from 1 through 24. The two measures have different populations.

The table compares the earlier assignment by score rank on the same published intervals. Each endpoint gets equal weight. Error is mean absolute distance in percentage points after rounding. Both ends must agree to the published tenth for a pair to match. Fixed ranges span 24 runs, each giving the same case count to every added entry. The mixed run gives every integer from 1 to 24 equal probability for each added entry.

| August measure | Scored | Added | Matches before → mix | Error before → mix | Fixed error range | Shuffles closer than mix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `COMP_HIP_KNEE` | 1,706 | 1,331 | 30 → 117 | 0.2752 → 0.1515 | 0.1467–0.1677 | 7/12 |
| `MORT_30_AMI` | 1,935 | 1,732 | 22 → 54 | 0.4331 → 0.2362 | 0.2293–0.2597 | 0/12 |
| `MORT_30_CABG` | 861 | 204 | 67 → 95 | 0.1637 → 0.1210 | 0.1206–0.1369 | 1/12 |
| `MORT_30_COPD` | 2,623 | 1,642 | 34 → 80 | 0.3713 → 0.2213 | 0.2222–0.2984 | 2/12 |
| `MORT_30_HF` | 3,049 | 1,233 | 22 → 66 | 0.5743 → 0.2636 | 0.2760–0.4190 | 0/12 |
| `MORT_30_PN` | 3,639 | 694 | 35 → 38 | 0.5299 → 0.4009 | 0.4147–0.5621 | 10/12 |
| `READM_30_AMI` | 1,971 | 1,531 | 122 → 19 | 0.1399 → 0.2737 | 0.2693–0.2867 | 0/12 |
| `READM_30_CABG` | 938 | 145 | 2 → 9 | 0.4179 → 0.3233 | 0.3179–0.3399 | 0/12 |
| `READM_30_COPD` | 3,086 | 1,193 | 123 → 57 | 0.1797 → 0.2661 | 0.2535–0.2906 | 9/12 |
| `READM_30_HF` | 3,253 | 1,020 | 123 → 83 | 0.1906 → 0.2352 | 0.2329–0.2529 | 0/12 |
| `READM_30_HIP_KNEE` | 1,695 | 1,336 | 96 → 18 | 0.1391 → 0.2738 | 0.2499–0.3096 | 0/12 |
| `READM_30_PN` | 3,758 | 575 | 175 → 93 | 0.1650 → 0.2298 | 0.2243–0.2366 | 11/12 |

The mixed run improved seven of 12 measures, including all five mortality measures. Five of six readmission measures worsened. Pooling all 12, every fixed count except one case per entry improved average error. The lowest error occurred at 16 cases (0.2646). The most exact pairs occurred at 13 cases (765). The fewest occurred at 22 (632). Choosing either peak after seeing August would overstate what we learned. The peaks cannot identify anyone’s real case counts.

## How much does location matter?

I kept the same added entries, random adjustments, and sampled frequencies. I moved the added positions at random 12 times, keeping the original relative order within each group. The published hospitals retain their order in every run. The shuffled averages were 0.2629–0.2646, with 658–763 exact matches. Recorded positions gave 0.2602. Relative to the average shuffle (0.2636), the recorded gaps improve the miss by only about 0.0034 points out of the overall 0.0484 improvement. For joint complications, seven shuffles actually fit better than the recorded positions.

Most of the gain survives moving the gaps. Expanding the donor population changes which widths can get assigned and how often. This check asks whether the *specific locations* of low-volume hospitals add information. It leaves the order of the visible hospitals intact. It cannot resolve whether a provider-order error occurred. The 12 shuffles are a sensitivity check, with shared hospitals and random draws. They do not establish statistical significance.

| Assignment with mixed counts | August matches | August error | May matches | May error |
| --- | ---: | ---: | ---: | ---: |
| Earlier join in public order | 729 | 0.2602 | 403 | 0.6702 |
| Revised join, own uncertainty | 395 | 0.6361 | 1,440 | 0.2034 |
| Randomize all donors per draw | 614 | 0.3420 | 416 | 0.6476 |

May is a historical comparison. The earlier join had a 0.5877 miss before the additions and worsened in May. The revised assignment fit May much better. May uses an April 2025 reference, with overlapping periods, and August uses May 2026. Measure definitions and populations can change. Selection of the original 12 already used August widths. Stroke and the hybrid measures remain outside this experiment. No classification totals change here.

## Which positions can we observe?

I used the [pinned hospital and national files](../config/benchmark.lock.json) for complications, deaths, and unplanned visits. The [CMS preview guide, pages 13, 18, and 19](https://hqr.qualityreportingcenter.com/globalassets/2026/11/iqr/pr_january-2027-combined-public-reporting-preview-help-guide_vfinal_508.pdf#page=13) describes the reporting threshold and the role of low-volume hospitals. The precise bootstrap population and its internal order remain unknown.

| Edition | Published intervals | Flagged low volume | Other rows excluded | Extra scored in national totals | Extra low volume in national totals |
| --- | ---: | ---: | ---: | ---: | ---: |
| May 13, 2026 | 27,695 | 13,653 | 16,156 | 601 | 1,320 |
| August 13, 2026 | 28,514 | 12,636 | 16,330 | 469 | 1,055 |

Each entry is one facility ID on one measure. A hospital can contribute to several measures. The [driver](../pipeline/roster.py) checks the source hashes, period, increasing facility IDs, reporting category, empty suppressed fields, and total rows. It accepts “Number of Cases Too Small” even with multiple footnotes. There is no reliable position for the gaps between national and hospital totals. I omitted those and all other unavailable rows. The August simulation includes 41,150 positions across 12 lists. Only the same 28,514 disclosed comparisons are scored throughout.

## How the simulated entries work

1. Preserve the [visible-only model](interval-join.md#what-can-we-estimate-with-public-data). R receives a binary mask in public order, the national rate, and the original disclosed numeric inputs. It never receives provider IDs. Target endpoints enter only at evaluation.
2. Set the mixed count once per added position using seed 71231. Reuse the same standard normal draws for all 24 fixed settings. The synthetic values stay fixed across the 4,500 resamples in each setting. One mix cannot describe the full uncertainty about the counts.
3. Unknown scores matter as much as unknown counts. Fit precision a + b × n × p × (1 − p) on the prior edition. For an added entry use the national rate p, as a probability. Let V be the reciprocal of that precision. The simulated logit score for sorting is logit(p) + Z × √(1/a − V), with Z a standard normal. The perturbation has standard deviation √V. This heuristic treats the zero-case intercept as prior precision. Low counts pull the simulated score toward the national rate and leave more uncertainty. Both the intercept interpretation and the extrapolation below 25 are assumptions.
4. Sample hospitals with equal probability, irrespective of case count. Use seeds 123456 + draw, keep the duplicate-selection key with its perturbation, and score only visible recipients. The [R test](../tests/roster.R) checks that repeated recipients after relocation agree with independent, literal selection. Within an expanded list, draws are paired across count settings. The original shorter list uses the same seed schedule but different draws.
5. Relocate only the mixed run’s gaps with seeds 38221–38232 in August. Keep the sorted donor stream fixed within each draw. Pool absolute distances before dividing by twice the number of published intervals. The browser switches between reviewed aggregates. R runs at build time.

This is a sensitivity analysis of the [documented code change](interval-join.md#what-code-survived). Actual patient risks, original model estimates, the full ordered cohort, and the dated production code are missing. The next decisive check is a [same-cohort rerun](interval-join.md#how-to-request-the-original) using both conversions. A close fit cannot certify an individual interval or a coding error.

## Reproduce the result

Local edition `09157748b5872d1e` uses base R 4.4.1 via WebR 0.4.2. Pages and the offline ZIP carry the same compact results. The original CMS ZIPs stay local. With the [benchmark archives](benchmark.md) present and Rscript on PATH, run from the repository root.

```text
python -B -m pipeline.roster --run
python -B -m pipeline.roster --verify
Rscript --vanilla tests/roster.R
python -B -m unittest tests.test_roster tests.test_interval_join
```

For a separate R runtime, export to a new directory with `python -B -m pipeline.roster --export DIR`. Load `pipeline/interval_join.R` and `pipeline/roster.R`, then run `write_roster("DIR", measure)` for every ID in `pipeline.interval_join.MEASURES`. Use `python -B -m pipeline.roster --collect DIR` to compare the exported inputs with the original archives and check every block. The first gap shuffle must reproduce the independent control. The Python verifier rejects changes to the reviewed aggregate or its pinned inputs. Review any failed comparison before updating a release.
