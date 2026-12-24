# Why do hospital return days need a separate test?

Austin P. Fenerty · Present on Admission: Standard Error

A hospital can report **−20 days**. That means patients spent 20 fewer days in acute care per 100 discharges than expected for a comparable case mix. Emergency visits, observation stays, and unplanned readmissions can all count during the following 30 days. The comparison point is zero. The model for a positive complication rate cannot take the logarithm of a negative endpoint.

The [CMS data dictionary, p. 14](https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/hospital/HOSPITAL_Data_Dictionary.pdf#page=14), [EDAC fact sheet](https://qualitynet.cms.gov/files/69fa380acc117044f742a7c5?filename=2026-EDAC-Meas-FS.pdf), and [methods report, pp. 17–18 and 65](https://qualitynet.cms.gov/files/6826495a662c6b68b52c49ba?filename=2025_EDAC_AUS_Report_.pdf#page=17) explain the measure. CMS classifies a hospital as having fewer days when the entire 95% interval is below zero, more days when it is above zero, and average days when it includes zero. The publication thresholds are 50 qualifying discharges for heart attack and 25 for heart failure and pneumonia.

## What would change if uncertainty still looked like May?

The May 2026 model changes **3,143 of 8,292 August comparisons** across **2,050 of 3,677 distinct CMS facility IDs**. A facility can contribute to all three measures. The count of IDs cannot be added to the hospital counts for other measures.

| 30-day return days after | August labels | Average to fewer | Average to more | Back to average | Total changes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Heart attack | 1,532 | 253 | 458 | 0 | 711 |
| Heart failure | 3,108 | 534 | 677 | 25 | 1,236 |
| Pneumonia | 3,652 | 355 | 776 | 65 | 1,196 |
| **All three** | **8,292** | **1,142** | **1,911** | **90** | **3,143** |

No modeled label moves from fewer directly to more or vice versa. These are hypothetical changes from the withdrawn file. The [CMS notice](https://www.qualityreportingcenter.com/globalassets/listserves/2026/iqr/2026-89-ip-508.pdf) explains the withdrawal and says hospital rates were unaffected. An official rerun for the same dates would establish the actual count.

### How the replay works

1. Use the [locked CMS hospital files](../config/benchmark.lock.json), filtered to `EDAC_30_AMI`, `EDAC_30_HF`, and `EDAC_30_PN`. For August 13, 2026, 14,370 facility and measure pairs have 8,292 public scores with intervals. The other 6,078 have no public score. The separate national file counts 8,473 classifications. We cannot identify or model the 181 additional comparisons from national totals.
2. Keep each reported label. Of 11 August intervals with one printed endpoint at zero, six have a published label of fewer or more. Rounding could hide where the endpoint fell. The replay never overwrites those six with its own interpretation.
3. Fit each condition separately. Regress the log distance from score to lower endpoint on log discharges and signed score. Repeat for the distance to the upper endpoint. Every training observation has positive distances, including those with a negative score. One row contributes one observation to each fit. This allows the two sides to have different lengths.
4. Keep the August score and discharges. Exponentiate each fitted log distance, subtract the lower distance from the score, and add the upper distance. Round each endpoint to one decimal day per 100 discharges, then compare with zero. Comparing before rounding changes 3,151 labels instead. Eight observations fall outside the May range on volume or score for their condition. Only one of those changes in the rounded scenario.

### Can an earlier file predict the next one?

The three-year periods run July 2020 through June 2023 for April 2025, July 2021 through June 2024 for May 2026, and July 2022 through June 2025 for August 2026. Adjacent periods overlap by two years. The three EDAC measures still use fee-for-service data for August. CMS updated diagnosis inputs and code mappings and removed COVID-19 adjustments. See the [2026 FAQ, pp. 4 and 8](https://qualitynet.cms.gov/files/69c59e5d4110de9e75d8df9e?filename=2026_CBM_FAQ.pdf#page=4).

**The model changed between the first two files.** For 2025 public reporting, CMS replaced its hurdle model and Markov chain Monte Carlo intervals with a binomial model and bootstrap intervals. See the [2025 update, pp. 23–24](https://qualitynet.cms.gov/files/6826495a662c6b68b52c49ba?filename=2025_EDAC_AUS_Report_.pdf#page=23). The April archive still covers the older period. Transferring its widths to May misses 1,359 flags and adds six, for 1,365 disagreements among 8,335 labels. Using April to model August gives 1,903 changes. That is a stress test across a known change in methodology.

**The same method travels better across states within May.** I held out each state or territory in turn, fit the model on the others, and predicted the omitted comparisons. Each comparison was held out once. The model added 95 flags and missed 71, disagreeing on 166 of 8,335 comparisons. This checks geography within one reporting period. It cannot establish accuracy in August.

## Did these measures use the same code?

The [mortality and complication](https://qualitynet.cms.gov/files/6a836358019f38352002faf9?filename=2026-Mortality-Complication-IQR.zip), [readmission](https://qualitynet.cms.gov/files/6aa1756b8f3395fafef8bd80?filename=2026-Readmission-RPack.zip), and [EDAC](https://qualitynet.cms.gov/files/6a835e21019f38352002f5bf?filename=2026-EDAC-RPack.zip) R packages published by CMS contain **the same modeling notebook, byte for byte**. This is a shared piece of code. Its appearance in three downloads does not provide three independent confirmations of what ran in production.

Open each inner `R_codes_*.zip`, then inspect these files as text.

- In `3-modeling_bootstrapping/bootstrap_v2026_ template.r`, the readmission example invokes the logistic bootstrap at line 59. The EDAC example invokes the binomial bootstrap at line 61.
- In `0-overall_setup_varAssign_func/4_modeling_v2026_final.r`, lines 13–16 describe the undated change to the hospital ID conversion. Both functions now read the label as text before converting it to an integer, at lines 454 and 525. Lines 158–169 show a commented check against zero for EDAC.
- In the binomial function, lines 481–535 resample hospitals, fit the model, draw an adjustment scaled by each fitted effect’s uncertainty, join on the sample ID, and calculate predicted minus expected days. The [hospital ID failure mode](benchmark.md#could-one-hospital-inherit-another-hospitals-uncertainty) could therefore affect both methods. CMS has not attributed the withdrawal to this edit in the cited notice.

The review inspected these public files without executing the publisher’s code. Only the hospital archives feed the [replay SQL](../warehouse/withdrawal_replay.sql).

| Inspected source | SHA-256 |
| --- | --- |
| `2026-EDAC-RPack.zip` | `ea496e585c37d70eba83a0a6067a42aec1f498ef0655566c0737c6d4ddc484f3` |
| `2026-Readmission-RPack.zip` | `f52f17c7883b4de4ca0d161ac1e58dfe59de5fe5004c8429c50e310c70cba19e` |
| `2026-Mortality-Complication-IQR.zip` | `cab84cc09f7dd182e43e565cc57c45699ae7d0f65a8531af4a19fcd588dd9e36` |
| Shared `4_modeling_v2026_final.r` | `ae3e498bf4469fbcbcbdb685a8382208d65ee93af8af105b09903da1377c9f88` |

After restoring the [hospital archives](benchmark.md#how-can-i-reproduce-the-check), run `python -B -m unittest tests.test_withdrawal_days`. The [independent Python checks](../tests/test_withdrawal_days.py) read the original CSVs, fit the model by residual regression, compare each classification with DuckDB, and repeat the geographic check. Facility identifiers stay local.
