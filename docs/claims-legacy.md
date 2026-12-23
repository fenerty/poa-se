# What did Medicare pay for a typical joint replacement stay?

Austin P. Fenerty · Present on Admission: Standard Error

In FY2014, CMS reported **$12,218.59 per discharge** nationally for MS-DRG 470, a group covering major lower-extremity joint replacement or reattachment without a major complication or comorbidity. Giving every reporting provider the same weight produces **$12,672.66**. That answers a different question about the average provider.

The [hospital file](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2014_csv.zip) discloses 458,259 stays across 2,702 providers. Weight each hospital’s average Medicare payment by its discharges and the estimate falls to **$12,211.63**. The [national summary](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_summary_2014_csv.zip) includes another 1,251 stays. Use its own published average for the national figure. Neither file identifies an individual claim.

## Where coverage changes

The [CMS methodology, pages 3–6](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_methodology.pdf#page=3) covers Original Medicare Part A fee-for-service discharges at short-term hospitals under inpatient prospective payment. Fiscal years run October 1 through September 30. The [calendar-year series](claims.md) overlaps these years. Do not combine their counts.

CMS limited FY2011–2013 to the 100 most frequently billed diagnosis groups. Starting in FY2014, all groups were eligible. Provider rows with ten or fewer stays remain undisclosed. A missing provider and group combination has unknown volume. The national file aggregates independently, so some groups appear only there.

| Fiscal year | Providers | Provider rows | Disclosed stays | National groups | National stays in published groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2011 | 3,337 | 163,065 | 6,975,318 | 100 | 7,553,111 |
| 2012 | 3,317 | 157,747 | 6,662,965 | 100 | 7,243,227 |
| 2013 | 3,289 | 153,600 | 6,517,112 | 100 | 7,096,745 |
| 2014 | 3,276 | 202,656 | 7,297,885 | 742 | 9,658,498 |
| 2015 | 3,231 | 201,876 | 7,433,268 | 743 | 9,743,275 |
| 2016 | 3,208 | 197,283 | 7,284,061 | 749 | 9,626,238 |
| 2017 | 3,182 | 196,325 | 7,382,688 | 748 | 9,669,964 |

The change in scope rules out interpreting the FY2013–2014 jump as growth in utilization. CMS documents a later FY2018 edition. The verified historical ZIPs here end with FY2017.

## Reproduce the comparison

The [source inventory](../config/claims-legacy.lock.json) records the original CMS URLs, capture times, byte counts, SHA-256 digests, selected CSV members, row locators, and independent totals. Only the national member of each summary ZIP enters the model. The [loader](../pipeline/claims_legacy.py) counts the header as row 1 and accounts for 4,147 entirely empty trailing records in the FY2013 hospital file. It preserves the original provider and ZIP strings alongside padded codes.

In a full workspace with the locked originals, call `pipeline.claims_legacy.build(db)` on a fresh DuckDB connection. The [SQL](../warehouse/claims_legacy.sql) keys hospital rows by fiscal year, CMS Certification Number, and MS-DRG. Aggregate hospital rows before joining national rows on fiscal year and MS-DRG.

```sql
WITH providers AS (
    SELECT fiscal_year, drg, count(*) AS providers, sum(discharges) AS disclosed,
           avg(avg_medicare) AS provider_mean,
           sum(discharges * avg_medicare) / sum(discharges) AS disclosed_mean
    FROM claims_legacy_service
    WHERE fiscal_year = 2014 AND drg = '470'
    GROUP BY fiscal_year, drg
)
SELECT p.providers, p.disclosed, n.discharges AS national_stays,
       round(p.provider_mean, 2), round(p.disclosed_mean, 2),
       round(n.avg_medicare, 2), n.member, n.source_row
FROM providers p JOIN claims_legacy_national n USING (fiscal_year, drg)
```

The [independent recount](../tests/test_claims_legacy.py) checks every selected CSV’s volume and three discharge-weighted amounts. Products of published means retain the source’s rounding. Total payments include beneficiary and third-party amounts. Covered charges are the amounts billed. Keep these measures separate from Medicare’s share.
