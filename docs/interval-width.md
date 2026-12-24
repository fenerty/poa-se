# Why did all five mortality measures improve while five readmission measures got worse?

Austin P. Fenerty · Present on Admission: Standard Error

**The mixed simulation widened every measure’s average interval.** That helped where the simulation had started too narrow. Four readmission measures were already too wide, and a fifth overshot. I found no evidence of different 25-case sampling rules in the two published CMS packages.

[Compare the six pairs](../site/paired.html?demo=widths&v=rosters2) · [Try the original slider](roster.md) · [R diagnostic](../pipeline/interval_width.R) · [Aggregate results](../site/interval-width-data.js)

## Did the two CMS programs apply 25 differently?

The [CMS reporting guide, PDF pages 13, 18, and 19](https://hqr.qualityreportingcenter.com/globalassets/2026/11/iqr/pr_january-2027-combined-public-reporting-preview-help-guide_vfinal_508.pdf#page=13) says that providers below 25 cases contribute to the calculation for mortality, joint complications, and readmission. CMS withholds their individual results on Compare. The guide describes reporting policy. To check the sampling logic, I read the [2026 mortality and complication IQR package](https://qualitynet.cms.gov/files/6a836358019f38352002faf9?filename=2026-Mortality-Complication-IQR.zip) and [2026 readmission package](https://qualitynet.cms.gov/files/6aa1756b8f3395fafef8bd80?filename=2026-Readmission-RPack.zip) as text.

Each archive has a nested R code ZIP. Under its top-level folder, both copies of `0-overall_setup_varAssign_func/4_modeling_v2026_final.r` have the same SHA-256, `ae3e498bf4469fbcbcbdb685a8382208d65ee93af8af105b09903da1377c9f88`. The [Python verifier](../pipeline/interval_width.py) checks the two parent hashes and the shared notebook. Here is the audit path, with line numbers in the exported text.

| Where to look | What I found |
| --- | --- |
| `3-modeling_bootstrapping/bootstrap_v2026_ template.r`, line 59 in both packages and line 105 for IQR complications | The examples call the same logistic bootstrap function. |
| Shared notebook, lines 73–109 | The code picks measurement years and risk variables, reads each analysis file, groups by provider, and counts cases. All providers present in that input are eligible for sampling. |
| Lines 410–422 | Each draw samples hospitals with replacement, sorts by provider ID, assigns a new ID to each appearance, and joins patients back to those appearances. I found no 25-case filter here. |
| Lines 425–468 | The program refits the patient model, perturbs the hospital effect, and recalculates expected risk and the national rate. The released code uses the revised ID conversion at line 454. |
| Lines 143–145, 171–181, and 186–196 | A quality-check example marked `%skip` computes percentiles before assigning the low-volume category. The two volume tests at lines 181 and 192 belong to that skipped example. Neither controls which hospitals enter a draw. |

The timing matters. If the recipient ID conversion were wrong, an unpublished hospital could still affect a published hospital’s interval. The public packages do not establish which revision, exact ordered population, or random draws CMS used in August. See the [earlier code investigation](interval-join.md#what-code-survived).

## Why a longer list helps some measures and hurts others

In the [independent replay](roster.md#how-the-simulated-entries-work), a smaller synthetic count gives an added hospital more uncertainty. Under the earlier conversion, hospitals receive adjustments in score order. Adding these hospitals changes the set of possible adjustments and their assignments. I measured the net result by comparing the two simulations against exactly the same 28,514 published intervals.

- **Mortality.** For the five measures combined, the average simulated width went from 7.630 to 8.588 percentage points. CMS averaged 8.434. Mean absolute endpoint error dropped from 0.465 to 0.281.
- **Readmissions.** Heart attack, COPD, joint replacement, and pneumonia started too wide. Heart failure started slightly narrow and overshot. Across those five, average width went from 6.146 to 6.517, against 6.075 at CMS. Error rose from 0.168 to 0.251.
- **Bypass readmission.** This exception began 0.826 points too narrow. Widening moved it closer. Hip and knee complications also began too narrow and improved.

A closer average can hide misses in both directions. I checked absolute width error on each published row as well. For all 12 measures, the direction of change in that error agrees with the direction of change in endpoint error. Agreement is an empirical result. Width and endpoint error measure different things.

## Were the same hospitals still reporting?

A second check uses only public bounds. The simulation estimates uncertainty from the May release on a logit scale. I compared mean published spans on that scale in May and August, then repeated the comparison for the **26,533 hospital-measure pairs** with intervals in both files. For each measure, I joined only identical facility IDs and retained one observation per edition. With or without that restriction, the same seven measures widened and the same five narrowed on this scale. For heart failure readmission, the matched change was particularly small. The analysis is descriptive and was chosen after seeing the split.

The first three width columns are August means in percentage points, from each upper endpoint minus its lower endpoint. Before and mixed use the earlier ID conversion with the original visible list and with the simulated 1–24 case mix, respectively. Endpoint error averages absolute differences in percentage points across both ends and every visible hospital. The final column uses only matched IDs and reports logit spans, computed as logit(upper probability) minus logit(lower probability).

| Measure | August rows | CMS | Before | Mixed | Endpoint error before → mixed | Matched | Mean logit span May → August |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `COMP_HIP_KNEE` | 1,706 | 5.359 | 4.821 | 5.180 | 0.275 → 0.151 | 1,426 | 1.1387 → 1.2854 |
| `MORT_30_AMI` | 1,935 | 7.035 | 6.217 | 6.773 | 0.433 → 0.236 | 1,906 | 0.5866 → 0.6730 |
| `MORT_30_CABG` | 861 | 4.252 | 3.991 | 4.170 | 0.164 → 0.121 | 852 | 1.5174 → 1.6434 |
| `MORT_30_COPD` | 2,623 | 8.133 | 7.476 | 8.243 | 0.371 → 0.221 | 2,539 | 0.9183 → 1.0198 |
| `MORT_30_HF` | 3,049 | 8.693 | 7.618 | 8.915 | 0.574 → 0.264 | 3,001 | 0.7022 → 0.8756 |
| `MORT_30_PN` | 3,639 | 10.167 | 9.364 | 10.571 | 0.530 → 0.401 | 3,559 | 0.6575 → 0.7820 |
| `READM_30_AMI` | 1,971 | 5.540 | 5.604 | 6.065 | 0.140 → 0.274 | 1,786 | 0.4712 → 0.4500 |
| `READM_30_CABG` | 938 | 7.351 | 6.525 | 6.719 | 0.418 → 0.323 | 857 | 0.6768 → 0.7440 |
| `READM_30_COPD` | 3,086 | 6.730 | 6.852 | 7.186 | 0.180 → 0.266 | 2,627 | 0.4505 → 0.4207 |
| `READM_30_HF` | 3,253 | 6.676 | 6.540 | 7.053 | 0.191 → 0.235 | 3,043 | 0.3987 → 0.3973 |
| `READM_30_HIP_KNEE` | 1,695 | 5.079 | 5.273 | 5.617 | 0.139 → 0.274 | 1,415 | 0.9279 → 0.9096 |
| `READM_30_PN` | 3,758 | 5.748 | 5.904 | 6.146 | 0.165 → 0.230 | 3,522 | 0.4282 → 0.4004 |

## What changed upstream?

In both code archives, `R_packs_v2026_cbm_readMe.r` lines 66, 68, and 74 document different cohorts. The five mortality measures cover July 2022 through June 2025. Their index cohorts exclude Medicare Advantage. The six readmission measures cover July 2023 through June 2025, and IQR joint complications cover April 2023 through March 2025. Both groups include Medicare Advantage and use ICD-10 risk variables, an insurance indicator, and a frailty index. For a concrete check, see `1-main_programs_data_processing/mortality_ami_v2026_final.r` line 77 and `readmission_ami_v2026_final.r` lines 77 and 616–651, alongside shared model lines 84–94. The [CMS FAQ, pages 4–6 and 39](https://qualitynet.cms.gov/files/69c59e5d4110de9e75d8df9e?filename=2026_CBM_FAQ.pdf) explains the changes.

Matching IDs cannot hold patients, case counts, or risk factors constant. The two-year measures include both exceptions, so cohort design alone also fails to separate the improvements from the misses. We still lack the full ordered roster, suppressed inputs, and dated production build. The most informative next check would be a rerun of both ID conversions on one frozen cohort with the same draws. No hospital classifications are revised here.

## Verification

Local edition `6f3c490246e236f7` runs the original 4,500-draw R experiments and adds width summaries. All 24 rows must reproduce the original counts, both marginal matches, exact pairs, total endpoint error, and width correlation. I also checked the published widths from the original CMS hospital members. The [tests](../tests/test_interval_width.py) reject duplicate IDs, changed results, and invalid totals. Pages and the ZIP include the aggregate data, reconstruction code, and tests. The CMS archives and facility IDs stay local.

Run these from the full project. The two code ZIP paths can be replaced with local copies of the linked originals. The check reads them as data only.

```text
python -B -m pipeline.interval_width --check-code 2026-Mortality-Complication-IQR.zip 2026-Readmission-RPack.zip
python -B -m pipeline.interval_width --verify
python -B -m unittest tests.test_interval_width
python -B -m pipeline.interval_width --run
```

The last command requires the [pinned public data](../config/benchmark.lock.json) and Rscript. For a separate R runtime, export the original inputs with `python -B -m pipeline.roster --export DIR`. Load the project’s `pipeline/interval_join.R`, `pipeline/roster.R`, and `pipeline/interval_width.R` in that order. Run `write_widths("DIR", measure)` for each ID in `pipeline.interval_join.MEASURES`, then `python -B -m pipeline.interval_width --collect DIR`. The selected rerun used R 4.4.1 via WebR. The [verified receipt](../config/interval-width.sha256) identifies the release.
