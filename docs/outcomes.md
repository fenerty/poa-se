# Heart failure outcomes · CMS Care Compare

Each observation (full project, `data/raw/outcomes/measures.csv`) represents one hospital reporting number (CCN), one measure and its published collection window. A CCN may cover multiple locations. Both windows include calendar 2024, but they span different periods and patient populations. A tax year or executive compensation year cannot be assumed to precede either outcome.

## What CMS measures

| Measure | Collection period | Hospital CSV release | Numeric scores | No score |
| --- | --- | --- | ---: | ---: |
| [MORT_30_HF](https://data.cms.gov/provider-data/dataset/ynj2-r877) | July 1, 2022 – June 30, 2025 | December 7, 2026 | 3,040 | 1,747 |
| [READM_30_HF](https://data.cms.gov/provider-data/dataset/632h-zaca) | July 1, 2023 – June 30, 2025 | November 12, 2026 | 3,243 | 1,544 |

**Mortality** measures death from any cause within 30 days of admission for heart failure, including deaths after discharge. [CMS describes](https://data.cms.gov/provider-data/topics/hospitals/complications-deaths) eligible Original Medicare beneficiaries aged 65 or older with 12 months of prior enrollment.

**Readmission** measures an unplanned inpatient return for any cause within 30 days of discharge after a heart failure stay. The return may be to another hospital. [CMS includes](https://data.cms.gov/provider-data/topics/hospitals/unplanned-hospital-visits) qualifying Original Medicare and Medicare Advantage beneficiaries aged 65 or older, with enrollment requirements before admission and through follow-up. Patients who die during the initial stay or leave against medical advice are excluded.

Both measures also incorporate Veterans Health Administration data. CMS adjusts for differences in patient risk, including age, medical history and conditions present at admission. These are hospital-level risk-standardized percentages. For example, a score of 10.4 means 10.4%. The denominator reflects eligible cases. Multiplying a model-based percentage by that count cannot recover the observed number of events.

## Which values can be used

[CMS flags inaccuracies in national comparison values and confidence intervals](https://data.cms.gov/provider-data/topics/hospitals/measures-and-current-data-collection-periods) for both measure families and says these fields will be unavailable until the July 2027 release. Every selected row has unavailable comparison and interval fields. The notice does not withdraw the numeric point estimates. The pipeline verifies the reported values against the locked files without independently validating the CMS models. Avoid claims about significance relative to the national rate. Do not construct substitute CMS intervals from the case count.

[CMS footnotes](https://data.cms.gov/provider-data/topics/hospitals/about-data) distinguish a missing result from a reported score with a caution.

| Code | Meaning | Mortality | Readmission |
| --- | --- | ---: | ---: |
| Blank | Numeric score with no footnote | 2,981 | 3,184 |
| 29 | Numeric score for a shortened period under an approved exception | 59 | 58 |
| 23 | Numeric score with a facility-reported discrepancy in claims or encounters | 0 | 1 |
| 1 | Too few cases for reporting | 1,224 | 1,013 |
| 5 | Result unavailable this period | 328 | 353 |
| 7 | No qualifying cases | 23 | 6 |
| 19 | Quality reporting program participation restriction | 172 | 172 |

The `status` field distinguishes `reported` from `unavailable`. Preserve footnotes when filtering. A blank numeric field is missing. An explicit zero remains zero. The dates on code 29 rows describe the nominal CMS window, which can exceed the facility’s actual contribution.

## Verification and recovery

The [lock](../config/outcomes.lock.json) preserves both versions of the publisher metadata, separate release and capture dates, and exact CSV hashes. The loader retains the 9,574 relevant records from 95,740 mortality/complication rows and 67,018 unplanned-visit rows. Each `source_record` points to the original CSV data row, counting from one after its header. The `source` identifies the CMS dataset. Preserve leading zeros in CCNs.

Run offline from the project root with Python 3.12.

```sh
python pipeline/outcomes.py --verify
python -m unittest discover -s tests -p test_outcomes.py -v
```

Run `python pipeline/outcomes.py` to regenerate a missing extract from retained inputs. Use `--fetch` to restore missing publisher CSVs from their exact URLs. Both URLs returned identical hashes on a second download. An inaccessible or changed file requires a retained copy or a separately reviewed edition. Recheck dates, eligibility, footnotes and the CMS interval notice before adopting future releases.
