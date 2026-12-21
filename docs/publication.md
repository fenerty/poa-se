# Did an Arizona hospital lose 84% of its patient revenue?

[Present on Admission: Standard Error](../site/arizona.html) · Austin P. Fenerty · Local edition 58b185d3a41fecc5 · December 20, 2026

**The tax returns show growth.** Hospital Finance Atlas reports an 83.6% decline at City of Hope Phoenix. The starting Medicare report appears to include the hospital’s total charges twice. Setting aside one $804,839,000 entry reverses the direction. The hospital’s two Form 990 returns independently support growth of about the same magnitude.

| Net patient revenue | Oct 2022–Sep 2023 | Oct 2023–Sep 2024 | Change |
|---|---:|---:|---:|
| Medicare as filed | $951,165,684 | $155,764,152 | −83.6% |
| Medicare excluding one 2023 entry | $146,326,684 | $155,764,152 | +6.4% |
| Form 990 Part VIII | $148,509,683 | $158,386,722 | +6.7% |

Changes use unrounded dollars. The middle row tests an explanation. There is no amended filing in this comparison. The tax series corroborates direction and scale. Reporting boundaries can still explain smaller differences.

## Identify the hospital before comparing the numbers

- [Hospital Finance Atlas 2026Q4](https://hospitalfinanceatlas.com/hospitals/az/city-of-hope-cancer-center-phoenix-030138/) identifies provider 030138, Western Regional Medical Center, at 14200 West Celebrate Life Way, Goodyear, Arizona 85338. The Key figures section gives the percentage and the Five-year trend gives both fiscal dates and amounts rounded to $0.1 million. It identifies its Medicare source and warns that the results are unaudited and may change. The percentage reproduces from the unrounded CMS data.
- Both [2023](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202422269349302102_public.xml) and [2024](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202502309349300965_public.xml) returns for Western Regional Medical Center Inc., EIN 32-0197974, list one Schedule H hospital at that street, city, state and ZIP, license SH4529. Compare facility addresses, since the filer’s mailing address is in California. The [NCCS facility indexes](../config/benefit_history.lock.json) for tax years 2022 and 2023 locate the returns at CSV rows 749 and 770. Both cover October 1 through September 30. No patient data enter the analysis.
- Read the Part VIII group with description `Net Patient Revenue`, element `TotalRevenueColumnAmt`, at XML lines 461 and 587. The financial totals for the whole filer differ from that line. Part I revenue less expenses in 2023 is $14,566,487. [ProPublica](https://projects.propublica.org/nonprofits/organizations/320197974) reports that same filing. The index, XML and ProPublica are one source family.

## Trace the apparent duplication

Use [2023 CMS summary](https://data.cms.gov/sites/default/files/2026-10/e48e1326-aeeb-4ad4-acf6-a506871b6d20/CostReport_2023_Final.csv) row 2086 and [2024 summary](https://data.cms.gov/sites/default/files/2026-10/46b1f5a0-a9dd-4431-beee-2ee7194b4135/CostReport_2024_Final.csv) row 196, counting the header. Check against [2023 HCRIS](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2023.ZIP) report 818621, RPT row 1747, and [2024 HCRIS](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2024.ZIP) report 798767, RPT row 117. The RPT and NMRC files start with record one. The [worksheet layout](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/Downloads/R10P240F.pdf#page=107) shows how line 17 enters line 28.

| 2023 worksheet | NMRC rows | Check |
|---|---:|---|
| C 200 columns 6–8 | 3,745,987–989 | $54,989,043 inpatient + $749,849,640 outpatient = $804,838,683 |
| G-2 lines 1, 10 and 17, column 1 | 3,746,403, 405, 407 | $804,839,000 carries through the routine inpatient subtotals. Count it once. |
| G-2 lines 18 and 19 | 3,746,409–413 | $54,989,044 inpatient + $739,933,197 and $9,916,443 outpatient = $804,838,684 |
| G-2 line 28 and G-3 lines 1–3 | 3,746,414–416 and 419–421 | $1,609,677,684 gross less $658,512,000 allowances = $951,165,684 net |
| G-3 lines 4, 25 and 29 | 3,746,422, 425, 427 | Subtract $137,364,298 expenses and add $2,751,000 other income to get $816,552,386 |

The outpatient split agrees exactly. Line 18 alone matches total inpatient charges to $1. Line 17 equals total hospital charges rounded to the nearest thousand. The ordinary rollup through lines 1 and 10 does not itself double count. The concern is that a whole-hospital amount sits alongside components already covering the whole. Excluding that amount once gives $11,713,386 in net income. The patient revenue and income tests each carry the same change through the statement once. They cannot determine how to allocate routine and ancillary services. In 2024, C and G-2 differ by $401 with all lines included (NMRC rows 333,969–971 and 334,457–459).

## What reached a publication?

The [NASHP and Rice University workbook](https://tool.nashp.org/downloads/NASHP%202011-2024%20HCT%20Data%202025%20Dec.xlsx), dated December 30, 2025, preserves this 2023 net income in Downloadable U2384. R2384 explicitly marks patient revenue invalid. Expenses and charges agree with Medicare. For 2024, row 2385 agrees on all four fields. This is evidence of a published amount. The impact on any particular study, dashboard aggregate or policy conclusion remains unverified. Both [NASHP](https://tool.nashp.org/) and the profile draw on cost reports. Neither independently confirms the tax figures.

## What the reusable check does

1. Start with [86,216 projected reports](national.md). Require worksheet C charges of at least $1 million and positive gross revenue. Exclude 3,662 outside that scope and 1,003 with fewer than two reported G-2 components. Require column 3 of lines 17–27, including sublines, to sum exactly to line 28 and agree with G-3 line 1. Do not add columns 1 and 2 to column 3.
2. Test whether any one component and the sum of all other components each equal C within $500, allowing for rounding to thousands. Only 818621 matches among 81,551 testable reports. This exploratory rule was developed after inspecting the pattern. It supplements the frozen [national screen](../site/national.html) which had no signal for this filing. A flag initiates review. No source value changes.
3. Read 64,375 workbook rows as typed literals, preserving explicit zero, invalid `NA` and missing `.`. Keep the multiple-report flag. Require unique CCN and date pairs on each side. The [SQL](../warehouse/publication.sql) joins on CCN and both dates across file years and checks the state. Compare annual row counts, numeric counts and dollar totals for each field before and after. The 1,765 unlinked rows stay in the output, including 1,737 in 2011. Of 62,610 links, 60,623 agree on all four numbers. Revenue agrees on 61,124 and income on 61,043. Differing editions can explain mismatches.
4. [Follow the 16 records](retained.md) through independent filings and published tables. The full workbook has 16 rows with invalid revenue and numeric income. Fifteen match the CMS income exactly. That pattern is a review queue. It cannot invalidate the other rows on its own. Inspect names, sources, dates, scope and revisions before drawing a conclusion.

## Reproduce locally

Use the project's audit environment in the full workspace. [New captures](../config/publication.lock.json), [workbook](../config/investigations.lock.json), [CMS summaries](../config/cms.lock.json), [worksheets](../config/worksheet.lock.json) and the NCCS indexes are pinned. [Build code](../pipeline/publication.py) and [tests](../tests/test_publication.py) are included in the compact edition. Original files and the two local tables remain outside the browser download.

```sh
python -B -m pipeline.publication --build
python -B -m pipeline.publication --verify
python -B -m unittest discover -s tests -p test_publication.py
```

The [selected data](../site/publication-data.js) include annual reconciliations, case cells and hashes. Verification recreates both tables, compares row multisets in both directions and checks the selected bytes. Use DuckDB 1.5.6 for byte replay. The first query retrieves the screened filings. The second starts with published rows and preserves the distinction between agreement and accuracy.

```sql
SELECT ccn, report, components, gross, charges, previous_signals
FROM 'data/publication/58b185d3a41fecc5/screened.parquet'
WHERE screen_status='review';

SELECT sheet_row, ccn, period_start, period_end, report, income, income_check
FROM 'data/publication/58b185d3a41fecc5/publication.parquet'
WHERE revenue_marker='invalid' AND income IS NOT NULL
ORDER BY abs(income) DESC;
```
