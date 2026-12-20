# County context for hospital reports

A county estimate describes the area where a hospital reports its location. It cannot identify the people who received care, define a hospital's service area or separate effects of local conditions from hospital decisions. Multiple hospitals can share one county estimate.

## What the files measure

[The lock](../config/community.lock.json) pins 29 original files captured December 20, 2026 UTC, totaling 192,841,864 bytes. It records source URLs, retrieval timestamps, versions, sizes, counts and SHA-256 hashes. For Census files the dated evidence is the HTTP Last-Modified date, which can reflect a later file revision. For USDA it is the published update date. These are retrospective data. An estimate for a particular year may have been released or revised well after that year.

| Field | Source and population | Extraction |
| --- | --- | --- |
| `uninsured_pct` | [Census SAHIE](https://www.census.gov/data/datasets/time-series/demo/sahie/estimates-acs.html) estimates the share uninsured among people under 65 in the program's poverty universe, all income levels, races and sexes. [Coverage definition](https://www.census.gov/programs-surveys/sahie/about/faq.html) | Annual model-based county files, 2011–2024. Select `geocat=50`, with `agecat`, `racecat`, `sexcat` and `iprcat` all zero. Take `PCTUI` and its published 90% margin of error, `uninsured_moe`. Use the updated 2013 series. |
| `poverty_pct` | [Census SAIPE](https://www.census.gov/data/datasets/2024/demo/saipe/2024-state-and-county.html) estimates the share below the poverty threshold among people of all ages for whom poverty status is determined. | Annual state and county files, 2011–2024. Retain county codes other than 000. The [fixed-width layout](https://www2.census.gov/programs-surveys/saipe/technical-documentation/file-layouts/state-county/2024-estimate-layout.txt) gives the rate at positions 35–38 and the 90% interval at 40–43 and 45–48, stored as `poverty_lower` and `poverty_upper`. |
| `unemployment_pct` | [BLS LAUS](https://www.bls.gov/lau/lauavail.htm), published via [USDA ERS](https://ers.usda.gov/data-products/county-level-data-sets). Annual unemployment rate among the resident civilian labor force. [ERS source documentation](https://ers.usda.gov/data-products/county-level-data-sets/documentation) | The December 4, 2026 edition covers 2000–2025. Select 2011–2024, county level `050`, variable `UnemploymentRate`, unit `Percent`. The file includes revised historical estimates. |

All rates are percentages on a 0–100 scale. An empty field indicates an unavailable estimate. A published SAHIE margin of error of zero means less than 0.1 percentage point. The intervals apply to individual estimates. They do not test differences between years.

## Join and audit

`data/raw/community/counties.csv` contains one row per calendar year and five-character county FIPS, including county equivalents and DC. Keep leading zeros. Both Census sources have the same 43,999 keys. LAUS joins only on identical year and FIPS with a state check. SAIPE supplies county names. The full SAHIE name restores the truncated 45-character label for Lower Connecticut River Valley Planning Region.

Each `*_record` locator is one-based. Count SAHIE data lines after the archived CSV header identified in the lock, including all state and subgroup rows. Count every physical SAIPE line including national and state totals. Count all ERS CSV data records after the header. For example, the 2024 San Bernardino County row (`06071`) points to SAHIE record 29,659, SAIPE line 229 and ERS record 30,891.

`data/raw/community/providers.csv` retains every row of the active CMS reports release, including reports outside analysis cohorts. Join it on `file_year,report_id`, then use `year,fips` for county data when `status=matched`. A CCN alone can identify multiple reports in one year. The lock pins the sorted CMS input projection and release ID. The crosswalk pairs CMS file year with the same calendar year. Fiscal periods may differ. For example, report 824456 for Loma Linda (CCN 050327) spans July 2024 through June 2025 and links to calendar 2024.

The state and year must agree. County names match a unique full name or the name without an administrative suffix. The comparison ignores case, spacing, periods, apostrophes and hyphens, equates Saint with St., and accepts DC for District of Columbia. Bare Baltimore is ambiguous because Maryland has both a city and a county with that name. Explicit city and county labels stay separate. The pipeline leaves spelling errors, historical name changes and missing labels unresolved. It makes no ZIP, nearest-name, city or cross-year substitutions. A match verifies consistency with the reported county only.

| Report status or reason | 2011–2024 | 2024 |
| --- | ---: | ---: |
| Matched | 78,433 | 5,405 |
| Missing county in a covered state | 4,621 | 518 |
| No exact county | 1,611 | 48 |
| Jurisdiction outside the Census files | 916 | 67 |
| Ambiguous name | 524 | 35 |
| Former Connecticut county | 107 | 36 |
| All reports | 86,212 | 6,109 |

The lock includes yearly counts. In 2024 all three rates are available for 3,143 of 3,144 geographies. Kalawao County, Hawaii, lacks estimates. Across all years, 43,985 county-years have both Census measures and 43,886 have unemployment. A geography match can therefore still lack a rate.

Connecticut switched from eight counties to nine planning regions in these Census files in 2022. [BLS applied the new regions retrospectively](https://www.bls.gov/lau/notices/2024/upcoming-changes-to-metropolitan-statistical-area-delineations.htm). The earlier 88 Connecticut county-years lack a comparable LAUS key. In 2024 one CMS report explicitly names a planning region. The 36 reports still naming former counties stay unlinked. Other gaps involve Wade Hampton, Alaska and Shannon, South Dakota through 2014 and Bedford city, Virginia through 2013. Identical FIPS codes still cannot guarantee constant boundaries over time.

## Reproduce

Build the pinned CMS reports release first with the project DuckDB dependency. No API key is required. From the project directory run the appropriate command.

```sh
python -m pipeline.community --fetch
python -m pipeline.community --verify
python -m unittest discover -s tests -p test_community.py
```

`--fetch` restores missing originals and validates their hashes before writing. The default command rebuilds both CSVs from local originals. `--verify` recomputes the crosswalk and estimates entirely offline and checks both saved CSVs. A changed publisher file, release, source projection or output fails validation. Review changed editions in staging before replacing the lock. Retain a copy of the reviewed originals because public download URLs can change.
