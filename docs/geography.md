# Does California still rank first when Medicare standardizes prices?

Austin P. Fenerty · Present on Admission: Standard Error

**Florida takes the lead.** In 2024, Medicare paid $2,064.47 more per eligible beneficiary in California than in Florida. With CMS’s standardized payments, Florida comes out $1,425.74 higher. The people and services are the same in both calculations. The way CMS values those services changes.

| Beneficiary residence | Actual per person | Rank | Standardized per person | Rank | Inpatient stays per 1,000 | CSV record |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| California | $17,054.45 | 1 | $13,253.86 | 8 | 217.31 | 33,837 |
| Florida | $14,989.98 | 5 | $14,679.60 | 1 | 261.72 | 33,990 |
| National | $13,605.51 | — | $12,553.26 | — | 224.84 | 33,631 |

I chose the two 2024 leaders, then checked every year in the same file. **The order reverses every year from 2015 through 2024.** In 2014, Florida was higher on both measures. These are within-year comparisons. CMS standardizes each year separately.

## What changed in the calculation?

[CMS estimates what Medicare would have paid](https://data.cms.gov/tools/geographic-variation-in-standardized-medicare-spending-state) after removing differences such as local wage adjustments and certain hospital payments for teaching and serving low-income patients. It doesn’t rescale the result to total actual spending. The gap between the two amounts cannot establish achievable savings. Health differences among beneficiaries remain.

Look at inpatient care first. California’s actual inpatient payments averaged $4,963.51 per beneficiary, against Florida’s $3,736.09. At standardized prices the order flips to $2,915.21 and $3,168.73. Florida residents had more covered stays per 1,000 people. That’s one observable difference. Service mix, intensity, and other types of care also matter. These totals span all covered services, so they cannot explain a specific hospital’s joint replacement bill.

## Did regional differences disappear?

In 2024, 50 of the 51 jurisdictions changed rank. Yet their relative spread barely moved, from **11.94% to 11.37%**. I measure spread as the population standard deviation divided by the mean, weighting each jurisdiction equally. That answers how different the places are from one another. The national row answers how much Medicare paid per person. In 2015, 2019, and 2020, relative spread actually increased after standardization.

[Gottlieb and colleagues in *Health Affairs* (2010)](https://pubmed.ncbi.nlm.nih.gov/20110290/) found that sizable payment differences remained after adjusting for local prices across 306 hospital referral regions. This is a related check with later years, state boundaries, and CMS’s own standardization. A direct replication would require the paper’s geography, population, period, and payment adjustment. A rank reversal alone gives little evidence about the distribution or the appropriateness of care.

## Run the comparison

Use the [SQL editor](../site/catalog.html?mode=warehouse) to run this query. To explore every state in one year, replace the final filter with `WHERE year = 2024`. The ranking uses the published cents. Michigan and Missouri tie at $10,388.38 in 2020, so both share rank 19.

```sql
WITH ranked AS (
    -- Compare all 50 states and D.C. before picking a pair.
    SELECT year, geography, actual_pc, standardized_pc,
           rank() OVER (PARTITION BY year ORDER BY actual_pc DESC) AS actual_rank,
           rank() OVER (PARTITION BY year ORDER BY standardized_pc DESC) AS standard_rank
    FROM warehouse.medicare_geography
    WHERE geo_level = 'State'
      AND geography NOT IN ('PR', 'VI', 'Territory', 'ZZ')
), spread AS (
    SELECT year, count(*) AS places, count_if(actual_rank <> standard_rank) AS moved,
           round(100 * stddev_pop(actual_pc) / avg(actual_pc), 2) AS actual_cv_pct,
           round(100 * stddev_pop(standardized_pc) / avg(standardized_pc), 2) AS standard_cv_pct
    FROM ranked
    GROUP BY year
)
SELECT *
FROM ranked JOIN spread USING (year)
WHERE geography IN ('CA', 'FL')
ORDER BY year DESC, geography
```

## Who counts?

[CMS’s May 2026 methods, sections 1–3](https://data.cms.gov/sites/default/files/2026-05/Original%20Medicare%20Geographic%20Variation%20Public%20Use%20File%20Methods%20Paper.pdf) define the population and payment rules. Eligible people had Original Medicare Part A and Part B for every month of Medicare entitlement that year. New enrollees and people who died during the year count if they met that condition. Any Medicare Advantage enrollment excludes a person from this comparison. Each eligible person counts once, including people who never used a given service. The 2024 national denominator is **27,732,177 people**. Monthly enrollment totals from [the enrollment file](enrollment.md) measure exposure in person-months and cannot replace it.

The state refers to where the beneficiary lives. The provider tables describe where a hospital bills. Joining those files on a state code would conflate two populations, particularly where patients cross state lines.

## Trace a value

The [CMS dataset](https://data.cms.gov/summary-statistics-on-use-and-payments/medicare-geographic-comparisons/medicare-geographic-variation-by-national-state-county) lists the [2014–2024 CSV](https://data.cms.gov/sites/default/files/2026-04/cc600d1e-d475-4b0e-80dc-1f64c01ca68c/2014-2024%20Original%20Medicare%20Geographic%20Variation%20Public%20Use%20File.csv) under the 2024 edition, modified May 15, 2026. The [receipt](../config/medicare-geography.lock.json) records the URL, capture on December 24, 2026 UTC, size, and SHA-256. Earlier data use a different physician-service classification. This release stays within the 11-year file.

- **Bronze** retains all 36,994 source records in the local archive. The header is record 1 for `source_row`.
- **Silver** keeps 616 records for all ages. It excludes 35,146 county records and 1,232 overlapping age-specific rows. Each year includes the national record and 55 rows labeled State. Puerto Rico and the U.S. Virgin Islands remain queryable. CMS withholds the selected measures for `Territory` and `ZZ`, which stay null. Always use the published national record for national totals.
- **Gold** computes the ranks in [the investigation SQL](../warehouse/medicare_checks.sql). It excludes the national record, Puerto Rico, the U.S. Virgin Islands, and the two suppressed groups from the 51-place ranking.

The [CMS dictionary, pp. 1–4](https://data.cms.gov/sites/default/files/2026-05/267755af-8e26-4bcd-a3ea-fef41c96b7fc/2014-2024%20Original%20Medicare%20Geographic%20Variation%20Data%20Dictionary.pdf) gives the source columns. Dollar amounts exclude beneficiary cost sharing.

| Warehouse field | Original column or rule |
| --- | --- |
| `year`, `geo_level`, `geography`, `fips` | `YEAR`, `BENE_GEO_LVL`, `BENE_GEO_DESC`, and `BENE_GEO_CD`. Keep FIPS codes as text. Require `BENE_AGE_LVL = 'All'`. |
| `beneficiaries` | `BENES_OM_CNT` |
| `actual_total`, `standardized_total` | `TOT_MDCR_PYMT_AMT` and `TOT_MDCR_STDZD_PYMT_AMT`, in whole dollars |
| `actual_pc`, `standardized_pc` | `TOT_MDCR_PYMT_PC` and `TOT_MDCR_STDZD_PYMT_PC`, in dollars per eligible person |
| `ip_`, `op_`, and `asc_` payment fields | Replace `TOT` in those per-person source columns with `IP`, `OP`, or `ASC` for hospital inpatient, hospital outpatient, and ambulatory surgery center payments. |
| `ip_stays_per_1000`, `op_visits_per_1000`, `asc_events_per_1000` | `IP_CVRD_STAYS_PER_1000_BENES`, `OP_VISITS_PER_1000_BENES`, and `ASC_EVNTS_PER_1000_BENES`. Stays, visits, and events are distinct units. |

The [loader](../pipeline/geography.py) checks all eight actual and standardized payment series against the published whole-dollar totals for every disclosed row. The tolerance is half a cent per person plus 50 cents for rounding the total. The [tests](../tests/test_geography.py) independently parse the CSV with DuckDB, compare every projected value and source locator, and verify each year’s ranks.

```sh
python -B -m pipeline.geography --fetch
python -B -m pipeline.geography --verify
python -B -m unittest tests.test_geography
```

The first command downloads the pinned file only if missing. The remaining checks run offline.
