# Heart failure outcomes over time

The historical panel (full project, `data/raw/clinical_history/measures.csv`) preserves **144,638 observations** across 15 collection windows for each of two CMS hospital measures. There are 52,496 published mortality scores and 53,662 readmission scores. Other rows stay visible with missing scores. These are risk-standardized hospital rates in percent. The denominator is the reported eligible case count. It cannot recover a raw event count from a model-based rate.

## Provenance

- For periods ending in 2011–2016, the [research archive](https://sacarny.com/data/) preserves Hospital Compare source CSVs. The pipeline uses the underlying tables. Exact original CMS release dates are unknown, so `released` is blank. The 2011 and 2012 periods come from the accompanying measure-date tables, with source rows recorded in the [lock](../config/clinical_history.lock.json). Later rows carry their own dates. Earlier files without explicit period evidence are excluded.
- Eight [CMS hospital snapshots](https://data.cms.gov/provider-data/archived-data/hospitals) from March 2019 through November 2025 supply eight more windows. Each distinct period appears once even when multiple releases carry the same estimates. The [existing 2026 extracts](outcomes.md) provide the final period. All 9,574 newest rows reproduced the original output fields exactly.
- The lock stores hashes of nine retained ZIPs totaling 173,622,190 bytes, the selected members and the two reused current CSVs. For each observation, `source` identifies the edition and `member` identifies the CSV within its ZIP. Direct CSVs have a blank member. `source_record` starts at one after the header. Keep CCNs as text. A blank state reflects a missing source column.

## Timing and comparability

Use actual collection dates. The earliest window runs July 1, 2008 through June 30, 2011. Adjacent observations usually share two years of patients. For a transition interval, require the entire pre-period to end before it starts and the entire post-period to begin after it ends. Do not count overlapping rolling windows as independent years or infer that a later publication measures a later exposure.

| Flag | Interpretation |
| --- | --- |
| `mirror`, `legacy` | The first identifies third-party preservation. The second identifies the two earliest schemas, where measure names map to standard codes. |
| `readm_before_planned_exclusion` | Treat readmissions ending in June 2011 separately. The [2013 CMS chartbook](https://www.cms.gov/medicare/quality-initiatives-patient-assessment-instruments/hospitalqualityinits/downloads/hospital-chart-book-2013.pdf#page=13) documents exclusion of planned returns for the window ending June 2012. |
| `shortened` | CMS published July 1, 2017 through December 1, 2019. The pipeline keeps this exact end date. |
| `claims_gap`, `phe_overlap` | The windows ending in 2021 and 2022 span the early 2020 claims exclusion. The [CMS technical report](https://www.cms.gov/files/document/2022-condition-specific-mortality-measures-updates-and-specifications-report.pdf#page=19) explains the mortality gap and shortened lookback. Later windows can still overlap the public health emergency. The broad `pandemic` flag covers the shortened window and all following windows. |
| `ma_two_year` | The latest [readmission measure](https://data.cms.gov/provider-data/topics/hospitals/unplanned-hospital-visits) uses a two-year period and includes Medicare Advantage. Keep `FFS_MA` distinct from `FFS`. These labels describe Medicare coverage. Some measures also include veterans’ facilities. |
| `no_intervals` | [CMS withheld comparison values and intervals](https://data.cms.gov/provider-data/topics/hospitals/measures-and-current-data-collection-periods) on the latest releases. Published point estimates remain available. |

Flag values are pipe-separated. For a strict score screen require `status=reported` and a blank footnote. Retain unavailable observations and any case counts shown. Codes and reporting rules can change. Risk adjustment does not establish full comparability across years.

## Reproduce

Run `python pipeline/clinical_history.py --verify` and `python -m unittest discover -s tests -p test_clinical_history.py -v` offline. The default command rebuilds a missing output. Add `--fetch` to restore missing originals at pinned URLs. The archive and its extracted members must match the lock. If a URL changes, recover the retained bytes or review the new edition separately.
