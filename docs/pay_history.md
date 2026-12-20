# Historical CEO compensation and repeated disclosures

A row represents one IRS return. Of 35,416 eligible hospital returns, **12,888** yielded a single explicit CEO role with compensation that reconciled between Form 990 Part VII and Schedule J. For **2,816** of those returns, a different employer identification number (EIN) reported the same normalized name and the same five pay components in the same calendar year, with a positive total. These are counts of filings. A shared disclosure can describe a system officer whose compensation appears on several returns. Summing those amounts across employers could count the same pay multiple times.

## Annual coverage

The [NCCS e-file catalog](https://nccs.urban.org/nccs/catalogs/catalog-efile-v3_1.html) starts this series in tax year 2009. The [source lock](../config/pay_history.lock.json) records all 32 Parquet files in the October 9, 2026 edition through 2024, including the two already held for 2024. They contain 59,997,785 Part VII rows and 3,461,751 Schedule J rows across all filers, taking 1,349,536,591 bytes. Electronic coverage and the mix of eligible filings change over time. The latest filings can still arrive or change.

| Year | Part I | Eligible | VII name | Both forms | Positive | Shared | Seen once | Unresolved repeat | Same split | VII only |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2009 | 1,593 | 1,469 | 821 | 183 | 183 | 20 | 162 | 1 | 18 | 574 |
| 2010 | 2,469 | 2,373 | 1,343 | 950 | 950 | 110 | 828 | 12 | 74 | 234 |
| 2011 | 2,472 | 2,379 | 1,326 | 955 | 953 | 93 | 839 | 21 | 63 | 231 |
| 2012 | 2,454 | 2,353 | 1,323 | 940 | 938 | 140 | 789 | 9 | 93 | 206 |
| 2013 | 2,439 | 2,347 | 1,293 | 919 | 917 | 159 | 755 | 3 | 113 | 194 |
| 2014 | 2,420 | 2,323 | 1,173 | 850 | 849 | 134 | 705 | 10 | 94 | 187 |
| 2015 | 2,397 | 2,305 | 1,135 | 837 | 835 | 162 | 666 | 7 | 110 | 165 |
| 2016 | 2,330 | 2,248 | 1,143 | 838 | 838 | 166 | 668 | 4 | 109 | 173 |
| 2017 | 2,415 | 2,136 | 1,066 | 792 | 790 | 164 | 619 | 7 | 106 | 149 |
| 2018 | 2,331 | 2,222 | 1,033 | 776 | 775 | 171 | 591 | 13 | 121 | 139 |
| 2019 | 2,306 | 2,189 | 1,073 | 801 | 799 | 223 | 566 | 10 | 172 | 133 |
| 2020 | 2,351 | 2,226 | 1,116 | 841 | 840 | 235 | 591 | 14 | 192 | 142 |
| 2021 | 2,327 | 2,216 | 1,019 | 794 | 793 | 242 | 545 | 6 | 192 | 95 |
| 2022 | 2,360 | 2,230 | 940 | 718 | 717 | 208 | 498 | 11 | 167 | 85 |
| 2023 | 2,341 | 2,227 | 1,039 | 820 | 819 | 275 | 532 | 12 | 233 | 96 |
| 2024 | 2,278 | 2,173 | 1,103 | 874 | 872 | 314 | 544 | 14 | 266 | 90 |
| **Total** | **37,283** | **35,416** | **17,946** | **12,888** | **12,868** | **2,816** | **9,898** | **154** | **2,123** | **2,893** |

Shared, seen once and unresolved repeat partition the positive totals. Same split is a subset of shared. VII only is a separate descriptive amount for returns outside the two-form matches. The [2024 cross-section](pay.md) required fully comparable benefit amounts and found 563 matches. Removing that benefit screen gives 874 among the 2,173 eligible 2024 returns. The other 2024 eligibility and pay decisions agree with the original source-level check.

## Selection and timing

1. Start from each [Schedule H Part I filing](../config/benefit_history.lock.json). Select one version per EIN and exact period, accepting a sole amendment when versions compete. Preserve every source filing ID. Exclusions include 652 group returns, 573 superseded originals, 220 unresolved revisions, 337 partial or short periods and 85 missing facility listings. A qualifying return covers 365 or 366 days, lists at least one Part V facility and includes December 31 of the indicated year. There is at most one eligible row per EIN-year. Eligibility is independent of benefit amounts and CMS linkage.
2. Filter the annual Part VII and Schedule J extracts by exact filing ID using a DuckDB semi join. Check EIN, dates, tax year, return type, partial, group and amendment flags. Reject duplicate row identifiers within a form and filing. Keep IDs as text. The compensation year is the calendar year ending within the tax period, so it can differ from the fiscal end year. See the [historical](https://www.irs.gov/pub/irs-prior/i990sj--2010.pdf) and [current IRS instructions](https://www.irs.gov/instructions/i990sj).
3. Require exactly one plausible CEO row in Part VII, a current officer flag, a clear CEO or chief executive officer title and a unique human name field. Exclude former, acting, co-CEO, date-qualified and other ambiguous titles. Normalize names and titles using Unicode NFKC, case folding and whitespace cleanup. Preserve spelling and punctuation. Do not substitute an organization field for a missing person.
4. Require the same unique name in Schedule J. From [2012](https://www.irs.gov/pub/irs-prior/f990sj--2012.pdf#page=2) require precisely one CEO row there too, with the same normalized title. The [2009](https://www.irs.gov/pub/irs-prior/f990sj--2009.pdf#page=2), [2010](https://www.irs.gov/pub/irs-prior/f990sj--2010.pdf#page=2) and [2011](https://www.irs.gov/pub/irs-prior/f990sj--2011.pdf#page=2) Schedule J forms asked only for a name in Part II column A. The earlier match therefore uses the Part VII title alone and sets `j_title_schema=0`. In 2009 just 8,391 of 15,740 hospital Schedule J records have a usable nonempty person field. The [transition design](transition-plan.md) uses consistently titled years from 2012 for both sides of a switch.
5. Reconcile every reported dollar using the [Part VII and Schedule J definitions](pay.md#reading-the-amounts). Each payer's base, bonus and other reportable pay sum to its Part VII D or E. Deferred compensation and nontaxable benefits across both payers sum to Part VII F. Each payer's five components must equal its own Schedule J total. Require all values, keeping explicit zeroes and signed adjustments. Twenty two-form matches have zero totals. These stay in the record and receive no sharing flag.

## Reading the role evidence

The [pipeline](../pipeline/pay_history.py) writes `data/raw/pay_history/roles.csv` in calendar-year and filing-ID order. The local raw extracts contain names. The derived file omits names, titles and name hashes. Opaque labels are assigned by first appearance within this pinned history. Rebuilding with a different history may change them. Public filing IDs and table locators can still identify underlying records.

- `oid` is the filing ID. `part_vii_id` and `schedule_j_id` locate the selected rows within their respective tables. `role_status` records reconciliation before filing exclusions. `status` gives precedence to filing exclusions.
- `pay` is the sum of `org`, `related` and `other`, in nominal dollars. It equals `j_org` plus `j_related`. Only reconciled roles receive this amount. `vii_only_pay` preserves positive Part VII D + E + F separately when an otherwise usable role lacks Schedule J rows, a matching early name, a CEO title there or complete pay detail. It cannot establish sharing.
- `name_person` links equal normalized names for all eligible single Part VII officers across years, including those without reconciled compensation. `person` retains that label only after reconciliation. `name_other_eins` counts distinct other eligible EINs reporting that Part VII name in the same year. `repeat` marks a positive count.
- `group_id` groups strictly positive two-form matches by calendar year, normalized name and **each** of the five pay components pooled across the two payer lines. `other_eins` counts distinct other EINs in that group. `shared=1` requires at least one. `shared=0` requires a positive reconciled total and no other observed Part VII name match. A repeat without an exact five-component peer stays blank, as do missing and nonpositive cases.
- `same_split=1` requires a peer with all ten amounts equal before pooling. The 693 shared filings with no exact payer split remain blank on this stricter flag. Only the same 9,898 observations seen once receive zero.

Name reuse can represent different people. Spelling changes and incomplete filings can hide repeats. An isolated observation cannot establish independent leadership. Neither a new label nor its first appearance across employers establishes an appointment, ownership change or exact start date.

## Reproduce

With Python and the project's DuckDB dependency, restore the pinned Schedule H history first. The pay command reuses the existing 2024 Parquet files where present.

```sh
python pipeline/nonprofit.py
python pipeline/pay.py --fetch
python pipeline/benefit_history.py --fetch
python pipeline/pay_history.py --fetch
python pipeline/pay_history.py --verify
python -m unittest discover -s tests -p test_pay_history.py
```

Verification recomputes the panel offline and checks source checksums, counts by year and reason, and exact output bytes against the lock. The original 2024 compensation summary enables the additional baseline regression test.
