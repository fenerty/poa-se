# Can I check a published hospital number without downloading the whole warehouse?

Austin P. Fenerty · Present on Admission: Standard Error

Open the [DuckDB workspace](https://apf.fyi/poa-se/site/catalog.html?mode=warehouse). This query follows the $1.18 billion on the Maine slide back to two numeric records in a single worksheet edition.

```sql
-- The original line codes have leading zeros. Read the two values separately.
SELECT line, amount, member, source_row
FROM warehouse.financial_cells
WHERE edition = 'hcris-2022' AND report = '800403'
  AND worksheet = 'G2' AND col = '001' AND line IN ('01800', '02702')
ORDER BY source_row
```

Both records, 7,399,690 and 7,399,694, show $1,179,340,387. Adding a subtotal to its component can double-count revenue. The [Maine comparison](https://github.com/fenerty/poa-se/blob/main/docs/research-trace.md) distinguishes the state accounts, the published figures, and the effect of counting the amount once.

## What is public?

Anyone can download these files. The [field list](https://github.com/fenerty/poa-se/blob/main/pipeline/public_warehouse.py) names 695 of 700 fields across all 44 physical tables in the three selected releases. The [manifest](https://apf.fyi/poa-se/site/warehouse/manifest.json) records each public table’s columns, types, sample rows, dependencies, source edition, and file hashes. Counts describe storage. A stay can contribute to a provider total, a diagnosis group, and a study result.

| Source release | Tables | Fields | Rows | Parquet files | Parquet bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Financial](https://github.com/fenerty/poa-se/blob/main/docs/financial.md) · `594e952b3ec457b4` | 13 | 201 | 3,203,250 | 26 | 34,667,994 |
| [Medicare](https://github.com/fenerty/poa-se/blob/main/docs/claims.md) · `ea7a36c7fa228737` | 20 | 327 | 3,214,070 | 20 | 31,711,182 |
| [Inpatient history](https://github.com/fenerty/poa-se/blob/main/docs/inpatient-history.md) · `fe51b73094277b21` | 11 | 167 | 3,492,446 | 28 | 84,669,053 |
| **Total** | **44** | **695** | **9,909,766** | **74** | **151,048,229** |

The largest file is 12,046,256 bytes. Three tables use one file per edition or year. Use `financial_cells.edition` for 2011–2024 worksheet editions, `inpatient_service.year` for 2013–2024 calendar years, and `claims_legacy_service.fiscal_year` for federal fiscal years 2011–2017. The two inpatient series overlap. Federal FY2011–2013 include just the 100 most common groups. Compare reporting dates before combining sources.

### Five fields stay local

| Table | Withheld fields | What remains available |
| --- | --- | --- |
| `financial_cells`, `financial_history` | `text_value` in each | All worksheet coordinates, numeric amounts, archive member names, and source rows. Free-form filing labels stay local. The 445,985 text-only cells in the current editions retain null amounts. |
| `claims_service`, `claims_legacy_service` | `street` in each | Facility names, cities, states, standardized ZIP codes, and CMS Certification Numbers (CCNs). Street addresses add little to the reviewed joins. |
| `claims_legacy_service` | `raw_zip` | The five-character hospital ZIP. The warehouse pads earlier four-digit values. The original CCN remains available to trace provider identity. |

The export excludes source archives, unselected editions, internal helper views, and local file paths. It contains public institutional records and statistical summaries. There are no individual patient records, private claims, or patient identifiers.

## How to interpret the fields

- **Cost reports.** File year, report ID, provider, and actual fiscal dates determine scope. Keep the 24,609 exclusions with their reasons. Summing only eligible rows gives 61,603 reports. The US dashboard records already include the states. Utilization fields such as `title_xviii` come from public institutional filings and can contain small totals.
- **Medicare.** The [CMS inpatient files](https://data.cms.gov/provider-summary-by-type-of-service/medicare-inpatient-hospitals/medicare-inpatient-hospitals-by-provider-and-service) describe aggregate stays. Provider totals preserve all 102,841,783 discharges, 20 missing beneficiary counts, and 20 missing Medicare payment amounts. Exclude unpriced stays from the payment denominator only. Disclosed calendar diagnosis groups account for 76,776,238 stays. Coverage differs, and the net gap cannot establish how many stays CMS suppressed.
- **Residence and geography.** The [2024 Hospital Service Area data](https://data.cms.gov/provider-summary-by-type-of-service/medicare-inpatient-hospitals/hospital-service-area) use residence ZIPs and include applicable Medicare Advantage activity. Of 1,156,701 provider-ZIP records, 146,995 show at least 11 cases. The other 1,009,706 carry the source suppression flag and null cases, days, and charges. All 1,369,864 corresponding county allocation records retain null case estimates. Do not infer a small count, assign a diagnosis to a ZIP, or treat a missing ZIP as zero. [Geographic weights](https://github.com/fenerty/poa-se/blob/main/docs/origins.md) describe areas. They use U.S. Census Bureau geographies, population, poverty, and insurance estimates, plus U.S. Bureau of Labor Statistics unemployment estimates.
- **Independent comparisons.** The public [Definitive Healthcare ranking](https://www.definitivehc.com/resources/healthcare-insights/top-hospitals-maine-net-patient-revenue) supplies the institution references in `publisher_id`. Keep those distinct from CCNs. The ten ranked amounts also match public CMS records. Only the two leaders have independent [Maine state observations](https://mhdo.maine.gov/_pdf/Report_A_FY25_Select_Financial_Hosp_261023.pdf#page=39) here. The [published study](https://doi.org/10.1377/hlthaff.2015.1193) contributes selected numerical observations and citation coordinates. The project keeps the publications themselves outside the export.

This is an independent analysis. See [CMS reuse guidance](https://data.cms.gov/about), the [inpatient distribution record](https://catalog.data.gov/dataset/medicare-inpatient-hospitals-by-provider-and-service-2024-01-01), [Census source guidance](https://www.census.gov/about/policies/citation.html), and [BLS attribution guidance](https://www.bls.gov/opub/copyright-information.htm). Follow source-specific terms when reusing materials. The government agencies and publishers have not endorsed this analysis.

## How to verify a release

From the full build environment with the selected releases and DuckDB 1.5.6, run `python -B -m pipeline.public_warehouse` to create the reviewed export and `python -B -m pipeline.public_warehouse --verify` to replay it. The public checkout alone lacks the parent archives. Run `python -B -m unittest tests.test_public_warehouse` for the [field, suppression, and reconciliation checks](https://github.com/fenerty/poa-se/blob/main/tests/test_public_warehouse.py).

The builder validates the three releases, requires a decision on each input field, checks suppressed values and their allocations, and writes fresh Parquet from named columns. It compares every typed row with the selected projection in source order, verifies row counts across partitions, and derives sample rows from those new files. The release step checks a separately pinned manifest digest and every listed file hash. Unlisted files never enter the selection. Review each new source edition, its terms, field inventory, suppression, totals, and generated hashes before changing the pins.
