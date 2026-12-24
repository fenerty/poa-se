# Could fewer Original Medicare enrollees explain the missing inpatient stays?

Austin P. Fenerty · Present on Admission: Standard Error

**The decline holds up.** From 2017 to 2024, the population covered by Original Medicare Part A shrank 12.4%. Inpatient group 470 discharges fell 87.5%. Even after adjusting for enrollment, the rate fell **85.7%**, from 1,343 to 192 discharges per 100,000 person-years.

[Change the reference rate in the dashboard](../site/paired.html?demo=enrollment&v=withdraw1) or run the query below. Both use national counts. The [hospital comparison](outpatient-sources.md) explains the coding and site-of-care changes that complicate this trend.

## Which population belongs under each count?

Someone enrolled from July through December contributes six months, or half a person-year. Following the [CMS methodology](https://data.cms.gov/sites/default/files/2024-06/b7a86e30-1e72-49aa-bf0f-68d6f1206467/MME_RY24_Methodology_20240627_508.pdf), divide the year's beneficiary-months by 12. Keep all 12 months in the calculation, even when a new enrollment edition includes part of the following year.

* For [inpatient discharges](https://data.cms.gov/sites/default/files/2024-06/MUP_INP_RY24_20240523_Methodology_508.pdf#page=4), use Original Medicare Part A enrollment. The 2017 and 2024 national totals were 460,163,803 and 403,262,596 beneficiary-months.
* For [hospital outpatient services](https://data.cms.gov/sites/default/files/2026-06/1a3abf36-bf10-46ae-a26a-d536d145ffbc/MUP_OUT_RY25_20260624_Methodology-508.pdf#page=4), use Original Medicare Part B enrollment. The corresponding totals were 402,742,138 and 335,785,706 beneficiary-months.
* Keep both rates separate. Many people have both benefits. Adding the denominators would double-count their months. Restricting to people with both benefits would require a matching restriction on the claims.

Across all Medicare plans, Part A enrollment **grew** from 58.1 million to 67.7 million person-years. The share in Medicare Advantage **and other health plans** rose from 34.0% to 50.3%. Using total Medicare enrollment would include a growing population whose claims are outside this comparison. These aggregate changes cannot show which individuals switched plans.

## How much difference does enrollment make?

At the 2017 discharge rate, the 2024 population would imply **451,191** discharges. Compare that with 514,855 actually reported in 2017. The change in enrollment at a fixed rate represents 63,664 of the 450,436 fewer discharges. That leaves a difference of 386,772 between the fixed-rate estimate and the observed 64,419 in 2024.

The reference rate matters because both the population and the discharge rate changed. Multiply the loss of 4,741,767.25 Part A person-years by each reference rate, using unrounded rates per person-year.

| Rate held fixed | Fewer discharges at that rate | Share of observed decline |
| --- | ---: | ---: |
| 2017 rate | 63,664 | 14.1% |
| Mean of the two endpoint rates | 36,377 | 8.1% |
| 2024 rate | 9,090 | 2.0% |

The first row asks what would have happened if only the population size changed from 2017. The last reverses the order, applying the lower 2024 rate to the same change in population. The middle row splits their interaction equally. **None of these shares identifies a cause.** The [70.5% outpatient comparison](outpatient-sources.md) measures the scale of a different series. The percentages overlap and cannot be added.

## Can I reproduce the rates?

Aggregate each source to one row per calendar year before joining. Otherwise, every annual claim count can be repeated across 12 monthly observations. The table displays rounded person-years, and the calculations use full precision.

| Year | Part A person-years | DRG 470 discharges | Per 100k Part A | Part B person-years | Outpatient services | Per 100k Part B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2017 | 38,346,984 | 514,855 | 1,342.6 | 33,561,845 | — | — |
| 2018 | 38,350,981 | 444,483 | 1,159.0 | 33,365,535 | 61,039 | 182.9 |
| 2019 | 38,257,689 | 415,280 | 1,085.5 | 33,076,778 | 89,650 | 271.0 |
| 2020 | 37,463,950 | 205,802 | 549.3 | 32,244,894 | 176,596 | 547.7 |
| 2021 | 36,050,567 | 115,538 | 320.5 | 30,841,830 | 247,790 | 803.4 |
| 2022 | 34,960,748 | 89,181 | 255.1 | 29,655,517 | 299,335 | 1,009.4 |
| 2023 | 34,059,184 | 77,083 | 226.3 | 28,623,931 | 318,625 | 1,113.1 |
| 2024 | 33,605,216 | 64,419 | 191.7 | 27,982,142 | 317,419 | 1,134.4 |

The outpatient series counts knee replacements under HCPCS 27447 starting in 2018 and adds hips under 27130 in 2020, each within payment group 5115. A dash indicates no corresponding row. DRG 470 covers a broader inpatient group, and some fracture cases moved to 522 in October 2020. Payment eligibility, coding, patient mix, and utilization all affect these rates.

Enrollment geography follows beneficiary residence. Facility geography follows the provider. In particular, the outpatient payment system excludes Maryland while the national Part B denominator includes Maryland residents. Treat these figures as national volume per unit of Medicare coverage. Exact utilization among eligible residents would require claims linked to their enrollment history.

```sql
WITH exposure AS (
  SELECT year, avg(original_a) AS part_a, avg(original_b) AS part_b
  FROM warehouse.medicare_enrollment
  WHERE geo_level = 'National'
  GROUP BY year
  HAVING count(DISTINCT month) = 12
     AND count(original_a) = 12 AND count(original_b) = 12
), activity AS (
  SELECT year,
         sum(units) FILTER (WHERE setting = 'IP' AND code = '470') AS ip,
         sum(units) FILTER (WHERE setting = 'OP' AND code IN ('27130', '27447')) AS op
  FROM warehouse.joint_activity
  WHERE geo_level = 'National' AND year BETWEEN 2017 AND 2024
  GROUP BY year
)
SELECT year, part_a, ip, 100000 * ip / part_a AS ip_rate,
       part_b, op, 100000 * op / part_b AS op_rate
FROM exposure JOIN activity USING (year)
ORDER BY year
```

## Where did the denominator come from?

**Bronze.** The [CMS Medicare Monthly Enrollment release](https://data.cms.gov/summary-statistics-on-beneficiary-enrollment/medicare-and-medicaid-reports/medicare-monthly-enrollment) for August 2026 contains the entire history from January 2013. The [source lock](../config/enrollment.lock.json) records the November 24, 2026 modification date, download, retrieval time, byte count, and SHA-256. Appending another cumulative edition would duplicate earlier months.

**Silver.** The [loader](../pipeline/enrollment.py) reads 590,454 data rows, skips 580,011 county rows, and sets aside 767 annual summaries. The remaining **9,676** rows in `warehouse.medicare_enrollment` cover 164 months. Each month has one national row and 58 state-level categories covering 50 states, D.C., five territories, unknown residence (`UK`), and foreign or other outlying areas (`FO`). Never sum the national row with its components. The key is `year, month, state`. The `fips` field preserves leading zeroes and is blank for national and foreign records. The `source_row` locator counts the CSV header as row 1.

The [CMS data dictionary](https://data.cms.gov/sites/default/files/2025-12/Medicare%20Monthly%20Enrollment%20Data%20Dictionary.pdf#page=3) separates plan type from benefit coverage. Each family contains `total`, `original`, and `ma_other` counts with the suffix shown below.

| Coverage | CMS field for Original Medicare | Warehouse column |
| --- | --- | --- |
| Part A or Part B, including both | `ORGNL_MDCR_BENES` | `original` |
| Part A, including those with Part B | `A_ORGNL_MDCR_BENES` | `original_a` |
| Part B, including those with Part A | `B_ORGNL_MDCR_BENES` | `original_b` |
| Both parts | `A_B_ORGNL_MDCR_BENES` | `original_ab` |

CMS masks small counts and additional cells that could reveal them. The loader keeps all 2,456 masked fields as SQL `NULL` across 225 rows. It reconciles each disclosed plan total and verifies that Part A plus Part B minus the overlap equals the total. The rounded monthly averages match all 12 national fields on the CMS annual records for 2013–25. See rows 173,422 and 476,998 for the 2017 and 2024 controls, and rows 176,757 and 480,335 for the corresponding January observations. Only January through August are available for 2026.

**Gold.** The [published joint activity model](../warehouse/joint_activity.sql) supplies the counts. The [Medicare cross-checks](../warehouse/medicare_checks.sql) compare them with the annual exposure. The [tests](../tests/test_enrollment.py) independently parse the CSV in DuckDB and compare every retained row, including its locator and suppressed fields.

To restore a missing local source, run `python -B -m pipeline.enrollment --fetch`. The command only accepts the pinned bytes. Run `python -B -m pipeline.enrollment --verify` and `python -B -m unittest tests.test_enrollment` for offline checks.
