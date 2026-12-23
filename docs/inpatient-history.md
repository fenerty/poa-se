# How much of a Medicare payment comparison survives a different denominator?

Austin P. Fenerty · Present on Admission: Standard Error

[Explore inpatient history](../site/claims.html) · [Recreate the joint replacement study](../site/claims.html#research) · [Inspect the research priorities](claims-research.md)

## Coverage

The history release `fe51b73094277b21` joins the [claims release](claims.md) `ea7a36c7fa228737` to its [financial parent](financial.md) `594e952b3ec457b4`. It adds eleven Parquet tables. There are two overlapping clocks.

- **Calendar 2013–2024.** Each [provider file](https://data.cms.gov/provider-summary-by-type-of-service/medicare-inpatient-hospitals/medicare-inpatient-hospitals-by-provider) contains hospital totals. The [provider and service file](https://data.cms.gov/provider-summary-by-type-of-service/medicare-inpatient-hospitals/medicare-inpatient-hospitals-by-provider-and-service) reports hospital and diagnosis groups with more than ten stays. The 38,594 provider-years cover 102,841,783 reported Original Medicare discharges. The 2,131,132 diagnosis rows overlap those totals. Never add the two counts.
- **Federal fiscal 2011–2017.** The [archive](claims-legacy.md) contains 1,272,552 provider and diagnosis records, plus 3,282 national summaries. The first three years cover only the 100 most common groups. Federal FY2014 runs from October 2013 through September 2014. Calendar 2014 starts in January. These periods overlap for nine months. Never append them as consecutive years or add national rows to provider rows.

The [CMS methodology](https://data.cms.gov/sites/default/files/2024-06/MUP_INP_RY24_20240523_Methodology_508.pdf#page=6) documents the change of calendar. The [calendar receipts](../config/inpatient-history.lock.json), [prior provider](../config/claims-provider.lock.json), [prior service](../config/claims-service.lock.json), and [fiscal receipts](../config/claims-legacy.lock.json) identify the original bytes. The provider and service links below select each edition directly.

### Calendar-year controls

| Year | Provider rows | Service rows | Total stays | Disclosed stays | Exact-date reports | Missing payments |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2013 | [3,381](https://data.cms.gov/sites/default/files/2024-05/26990132-59b8-4de0-ba6e-811a756ff0c3/MUP_INP_RY24_P04_V10_DY13_Prv.CSV) | [207,896](https://data.cms.gov/sites/default/files/2023-05/3748379f-baf7-494d-abb7-653fc85176a3/MUP_IHP_RY23_P03_V10_DY13_PRVSVC.CSV) | 9,880,991 | 7,494,046 | 1,278 | 3 |
| 2014 | [3,359](https://data.cms.gov/sites/default/files/2024-05/9c770459-6517-4763-ad3e-991ddf7c5d9f/MUP_INP_RY24_P04_V10_DY14_Prv.CSV) | [202,683](https://data.cms.gov/sites/default/files/2023-05/dd6961c6-0eed-4a33-8527-8f66638819b8/MUP_IHP_RY23_P03_V10_DY14_PRVSVC.CSV) | 9,688,740 | 7,327,456 | 1,263 | 2 |
| 2015 | [3,316](https://data.cms.gov/sites/default/files/2024-05/1f667627-0c55-4237-b8e1-6545f9d43e75/MUP_INP_RY24_P04_V10_DY15_Prv.CSV) | [199,807](https://data.cms.gov/sites/default/files/2023-05/81895338-4c5c-4ad7-a490-8e5a9a972825/MUP_IHP_RY23_P03_V10_DY15_PRVSVC.CSV) | 9,687,312 | 7,354,629 | 1,236 | 1 |
| 2016 | [3,287](https://data.cms.gov/sites/default/files/2024-05/16a75a1e-060b-42dd-b647-a7536eb0373c/MUP_INP_RY24_P04_V10_DY16_Prv.CSV) | [196,460](https://data.cms.gov/sites/default/files/2023-05/4f20bce0-607a-46c1-bd0d-78021b0624ec/MUP_IHP_RY23_P03_V10_DY16_PRVSVC.CSV) | 9,593,355 | 7,260,982 | 1,235 | 2 |
| 2017 | [3,257](https://data.cms.gov/sites/default/files/2024-05/c016da49-525e-4c64-adc8-4bef70eabf32/MUP_INP_RY24_P04_V10_DY17_Prv.CSV) | [196,086](https://data.cms.gov/sites/default/files/2023-05/ec9287b0-68e6-4818-8c64-3a0c68fcde49/MUP_IHP_RY23_P03_V10_DY17_PRVSVC.CSV) | 9,670,792 | 7,398,125 | 1,230 | 1 |
| 2018 | [3,249](https://data.cms.gov/sites/default/files/2024-05/7bb03a80-a0ed-4fd9-a7c8-c851c70d484b/MUP_INP_RY24_P04_V10_DY18_Prv.CSV) | [192,069](https://data.cms.gov/sites/default/files/2023-05/78d80cf4-fc5b-40db-8e88-ca44bc86102f/MUP_IHP_RY23_P03_V10_DY18_PRVSVC.CSV) | 9,435,835 | 7,193,078 | 1,219 | 3 |
| 2019 | [3,198](https://data.cms.gov/sites/default/files/2024-05/1c1f6004-9fe2-43d0-907c-203322cd40e7/MUP_INP_RY24_P04_V10_DY19_Prv.CSV) | [187,719](https://data.cms.gov/sites/default/files/2023-05/6602e715-b301-4a38-954d-b8d5aec12b87/MUP_IHP_RY23_P03_V10_DY19_PRVSVC.CSV) | 9,155,586 | 6,964,500 | 1,193 | 3 |
| 2020 | [3,156](https://data.cms.gov/sites/default/files/2024-05/c2f4c3df-c7ec-4402-8064-7f7d2586ba56/MUP_INP_RY24_P04_V10_DY20_Prv.CSV) | [158,375](https://data.cms.gov/sites/default/files/2023-05/e57818f2-318c-4979-a612-c91eba44b011/MUP_IHP_RY23_P03_V10_DY20_PRVSVC.CSV) | 7,658,803 | 5,608,636 | 1,217 | 2 |
| 2021 | [3,134](https://data.cms.gov/sites/default/files/2024-05/ef80e842-4949-46e8-ab66-0c4c4310d400/MUP_INP_RY24_P04_V10_DY21_Prv.CSV) | [151,989](https://data.cms.gov/sites/default/files/2023-05/a754bf0b-0c51-4daf-876e-272f90a11c05/MUP_IHP_RY23_P03_V10_DY21_PRVSVC.CSV) | 7,258,136 | 5,252,878 | 1,259 | 1 |
| 2022 | [3,120](https://data.cms.gov/sites/default/files/2024-05/e95428bb-00a6-46e2-9be2-ffd9c6fe5186/MUP_INP_RY24_P04_V10_DY22_Prv.CSV) | [145,742](https://data.cms.gov/sites/default/files/2024-05/7d1f4bcd-7dd9-4fd1-aa7f-91cd69e452d3/MUP_INP_RY24_P03_V10_DY22_PrvSvc.CSV) | 6,982,541 | 5,009,102 | 1,255 | 2 |
| 2023 | [3,093](https://data.cms.gov/sites/default/files/2025-05/10e4b7e9-40c5-437b-b4d6-61801b6681f2/MUP_INP_RY25_P04_V10_DY23_Prv.CSV) | [146,427](https://data.cms.gov/sites/default/files/2025-05/ca1c9013-8c7c-4560-a4a1-28cf7e43ccc8/MUP_INP_RY25_P03_V10_DY23_PrvSvc.CSV) | 6,925,188 | 4,960,325 | 1,233 | 0 |
| 2024 | [3,044](https://data.cms.gov/sites/default/files/2026-04/d9525c59-002b-45b3-af22-c81061a62dcd/mup_inp_ry26_p04_v10_dy24_prv.csv) | [145,879](https://data.cms.gov/sites/default/files/2026-04/828defb5-c9e6-4442-8c1b-f27bc0799daf/MUP_INP_RY26_P03_V10_DY24_PrvSvc.CSV) | 6,904,504 | 4,952,481 | 1,207 | 0 |

### Fiscal-year controls

| Year | Provider group rows | National groups | Disclosed stays | National stays in scope |
| --- | ---: | ---: | ---: | ---: |
| 2011 | [163,065](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2011_csv.zip) | [100](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_summary_2011_csv.zip) | 6,975,318 | 7,553,111 |
| 2012 | [157,747](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2012_csv.zip) | [100](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_summary_2012_csv.zip) | 6,662,965 | 7,243,227 |
| 2013 | [153,600](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2013_csv.zip) | [100](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_summary_2013_csv.zip) | 6,517,112 | 7,096,745 |
| 2014 | [202,656](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2014_csv.zip) | [742](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_summary_2014_csv.zip) | 7,297,885 | 9,658,498 |
| 2015 | [201,876](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2015_csv.zip) | [743](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_summary_2015_csv.zip) | 7,433,268 | 9,743,275 |
| 2016 | [197,283](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2016_csv.zip) | [749](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_summary_2016_csv.zip) | 7,284,061 | 9,626,238 |
| 2017 | [196,325](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2017_csv.zip) | [748](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_summary_2017_csv.zip) | 7,382,688 | 9,669,964 |

### What the checks caught

- **Twenty missing payment records.** Preserve their discharge counts. Exclude those rows from both the numerator and denominator when calculating dollars per stay. Two service rows have a reported zero Medicare average, which remains zero.
- **Four exceptions to the usual suppression pattern.** At CCN 340168 the disclosed groups exceed the hospital total in 2015 (182 versus 181), 2017 (336 versus 334), and 2021 (462 versus 460). At 110209 in 2024 the counts are 540 versus 539. Keep both observations and leave coverage blank. Check a subsequent edition before assigning a cause.
- **Changing source formats.** The provider header grows from 32 fields to 57 in 2017. Read by name and verify every header. Decode the Windows-1252 dash in ten files before using DuckDB. Preserve eight decimal places for service means and keep identifiers as text.
- **What can be joined.** Reduce diagnosis detail before attaching an eligible short-term cost report by provider, state, and file year. Of 38,594 records, 14,825 have identical start and end dates. Withhold the count comparison for other periods and for missing Title XVIII counts. Keep provider-level revenue separate from inpatient payments. A CCN alone does not establish the same physical footprint over time. Recheck diagnosis definitions and provider changes before interpreting trends. Dollars are nominal.

## Does the published estimate hold up?

The [original paper, pages 3–4](https://www.nickfrischmd.com/pdf/improving-value-in-total-hip-and-knee-arthroplasty.pdf#page=3) uses 2,702 hospitals reporting 458,259 discharges for diagnosis group 470. The [replication SQL](../warehouse/inpatient_research.sql) reproduces Table 2. The group with 100 or fewer stays includes eleven hospitals with exactly 100. Giving each hospital equal weight produces a $1,158 rounded payment gap. The authors multiply it by 60,895 lower-volume stays to get $70,516,410.

Applying each hospital’s discharge count as its weight changes that gap to $939. Keeping the same multiplication and rounding gives $57,180,405. The difference of $13,336,005 is a sensitivity to weighting. Neither calculation identifies achievable savings or adjusts for patient mix, teaching status, or regional rates.

The financial extension keeps a unique eligible report at the same provider, state, and exact dates. Just 428 hospitals remain for the fiscal comparison. The margin uses all-payer service income divided by net patient revenue for those hospitals. Selection changes the cohort. This comparison cannot measure profitability for an individual procedure or reproduce the paper’s outcome models.

## Rebuild and query

The full project retains the locked originals. Restore the historical calendar CSVs with `python -B -m pipeline.inpatient_capture` when the matching catalog is present. Use `--candidate` to stage receipts separately. Inspect each new schema and independently count source records before changing a lock. The browser and portable edition run without these archives.

```sh
python -B -m pipeline.financial --verify
python -B -m pipeline.claims --verify
python -B -m pipeline.inpatient --build
python -B -m pipeline.inpatient --verify
python -B -m unittest tests.test_claims_legacy tests.test_inpatient
```

```python
import duckdb
from pipeline import inpatient

with duckdb.connect() as db:
    key, meta = inpatient.attach(db)
    print(key, meta["financial"], meta["claims"])
    print(db.sql("""
        SELECT year, providers, discharges, disclosed, aligned, missing_payments
        FROM inpatient_year ORDER BY year
    """).fetchall())
    print(db.sql("""
        SELECT cohort, weighting, gap, round_first, unrounded
        FROM inpatient_sensitivity
        WHERE period='FY' AND cutoff=100
        ORDER BY cohort, weighting
    """).fetchall())
```

The [builder](../pipeline/inpatient.py) checks sources against CMS catalog entries, reconciles rows and dollars on both sides of the [join](../warehouse/inpatient_history.sql), and compares the exported records in both directions. The selected 2024 result must agree with the existing claims comparison. Each historical hospital roster has a content-addressed filename. A single selector is replaced only after every product passes. A replay recomputes the entire release and compares the analytical and browser bytes.

The historical originals added 594,033,423 bytes. The new local Parquet tables use 84,389,315 bytes. The browser overview uses 76,957 bytes. Eleven historical year files use 10,242,503 bytes combined, loaded individually when someone selects a year. Neither originals nor Parquet files are hosted. [Check the public edition](https://apf.fyi/poa-se/checksums.json) separately.
