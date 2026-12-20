# How often do hospital financials change across releases?

Across FY2011–21, **28,260 of 67,210 matched hospital reports changed report ID** between the [February 2023 NBER mirror](https://www.nber.org/research/data/hcris-hosp) and the [October 2026 CMS release](https://www.cms.gov/data-research/statistics-trends-and-reports/cost-reports). Only 418 changed at least one of the eight G-3 fields tracked here. The other 27,842 ID changes left those fields intact. All 38,950 reports with the same ID retained the same eight values. ID turnover alone is a poor way to detect a change in reported finances.

## Coverage first

| Fiscal files | Archived | Current | Exact pairs | Current only | Archive only | Comparable margins | Moved ≥5 points | Changed loss status |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2011–20 | 61,853 | 61,867 | 61,848 | 19 | 5 | 59,240 | 45 | 16 |
| 2021 | 5,366 | 6,058 | 5,362 | 696 | 4 | 5,181 | 40 | 17 |
| **2011–21** | **67,219** | **67,925** | **67,210** | **715** | **9** | **64,421** | **85** | **33** |
| 2022, highly incomplete archive | 57 | 6,069 | 57 | 6,012 | 0 | 49 | 0 | 0 |

These are hospital **reports**, including short periods and all hospital types in the selected CMS-2552-10 extracts. The population differs from the annual clinical and financial study cohorts. Of 64,421 comparable pairs in FY2011–21, 61,179 cover 365 or 366 days. All 85 large margin changes and all 33 changes in loss status are in that full-year subset. Nineteen moved into service losses and fourteen moved out. A separate overall net-income test finds 33 changes in loss status across 66,264 pairs with both values.

The archive was still maturing in FY2021 and contains only three comparable full-year pairs for FY2022. For that reason FY2022 is separate and the earlier years are shown with and without FY2021. A newly present period may represent late filing or changed dates. An absent period does not demonstrate a closure, a withdrawal by a hospital or a mistake.

## What qualifies as a revision?

The [pipeline](../pipeline/revisions.py) matches the six-character Medicare provider number and both exact fiscal dates. It preserves leading zeroes and requires one row per side of that key. Competing rows on either side would stay separate with `match=ambiguous`. None occurred here. The output includes each current report once, plus unmatched archive records with null current ID. The two remaining one-sided categories are `added` and `withdrawn`, relative to these files only. Financial deltas are current minus archived and remain missing when either input is missing.

- **Version and status.** A distinct report ID and a change in RPT status are separate flags. Status changed for 22,413 of the FY2011–21 pairs. The [CMS documentation](https://www.cms.gov/files/zip/hospital2010-documentation.zip) defines 1 as submitted, 2 settled without audit, 3 settled with audit, 4 reopened and 5 amended. Each extract retains the highest available status for a period. It cannot show all intermediate filings.
- **Financial fields.** G-3 lines 1–5, 25, 28 and 29 in column 1 cover gross revenue, allowances, net patient revenue, operating expense, service income, other income, other expense and overall net income. `financial_changed` includes transitions to or from missing values. Of 418 changes, 414 involve at least one pair of differing populated dollar amounts and 39 involve a change in completeness. These categories overlap. Bed counts on S-3 part I line 14 column 2 are separate. For example, [Loma Linda](hcris_trace.md) changed from 746 to 323 beds while all eight G-3 fields stayed unchanged.
- **Dollar screens.** Absolute movements of at least $1 million occur in 142 of 66,326 service-income pairs, 92 of 64,510 net-patient-revenue pairs and 132 of 66,264 overall-income pairs. This threshold and the five-percentage-point screen are descriptive review aids.
- **Margins.** Each side requires positive net patient revenue and exact equality between service income and net patient revenue less operating expense. Compute 100 × service income / net patient revenue separately for each version. A loss is below zero. Zero counts as nonloss for `loss_flip` and is excluded from the stricter `sign_flip`. No missing amount is treated as zero.

## Reproduce and inspect

The [source lock](../config/revisions.lock.json) pins each ZIP, source member inventory, processing-date maximum and compact projection. NBER dates the mirror to February 2023. The source cut-off is unknown, so `as_of` stays null. Archive processing dates and the February 24 HTTP modification dates are separate facts. CMS describes its current release as reflecting September 30, 2026. This comparison is between two observations of each period and makes no finding about the reason for a revision.

The nine new original ZIPs occupy 1,074,963,098 bytes. Reusing the 2014–16 ZIPs in place gives 1,489,155,914 bytes across all twelve originals. The extractor streams the large numeric members. The retained `data/raw/revisions/archive.parquet` stores only report keys, dates, status, selected values and their one-based RPT and NMRC locators. In `comparisons.parquet`, old fields start with `old_`. Use `old_year` and `old_report` to retrieve the original cells, and `year` and `report` for the current national table. Both Parquet products together occupy about 12 MB.

With the current national reports built and the project’s pinned DuckDB installed, run these commands from the project root.

```sh
python pipeline/revisions.py --fetch
python pipeline/revisions.py --verify
python pipeline/revisions.py --verify --deep
python -m unittest discover -s tests -p test_revisions.py
```

The first command restores missing archives and builds the locked products. Offline verification checks original hashes and recomputes the full comparison. Deep verification additionally reprojects each source cell, checks its locator and reproduces both output files byte for byte. Use `python pipeline/revisions.py --against path/to/reports.parquet` to inspect the same fiscal files in a future national snapshot without altering the lock or released outputs.
