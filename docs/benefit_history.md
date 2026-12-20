# Hospital nonprofit filing history

The [Urban Institute NCCS v3.1 catalog](https://nccs.urban.org/nccs/catalogs/catalog-efile-v3_1.html) lists both [Schedule H Part I](https://nccs.urban.org/nccs/catalogs/catalog-efile-v3_1.html#sh-p01-t00-fap-community-benefit-policy) and [Part V facility listings](https://nccs.urban.org/nccs/catalogs/catalog-efile-v3_1.html#sh-p05-t01-hospital-facility) from tax year 2009. The local panel covers 2009–2024. The 2025 entries were still sparse at capture. Later filings and revisions can change any edition. Paper returns are outside the electronic filing source.

The [source lock](../config/benefit_history.lock.json) records each table-year URL, retrieval time, size, schema and SHA-256 digest. It reuses the two verified 2024 CSVs from the original nonprofit study. For each filing, `url` preserves the XML location supplied by NCCS. These are references to underlying returns, not a local archive of those XML files.

## Units and coverage

* `filings.csv` holds 37,283 Part I returns across 3,187 employer identification numbers. The object ID identifies the return. Keep money at this level, even for a filing covering several hospitals.
* `listings.csv` holds 63,170 Part V entries. The filing object ID and listing table ID form the key. The 44 rows from 31 objects without a Part I record have `has_filing=0`. A total of 86 Part I returns have no listings, all in tax year 2009.
* `record` is the one-based data row in the indicated annual source, excluding the header. Preserve leading zeros in IDs and ZIP codes. Compare reporting periods by their actual start and end dates.

The [2009 IRS instructions](https://www.irs.gov/pub/irs-prior/i990sh--2009.pdf#page=6) covered licensed healthcare facilities generally. Only 1,896 of 6,650 listings check the licensed hospital box. The [2010 revision](https://www.irs.gov/pub/irs-prior/i990sh--2010.pdf#page=1) introduced the dedicated hospital section. Avoid interpreting the 2009–2010 change in listing count as a change in hospital capacity. `licensed_hospital` records the checkbox, and `licensed_count` sums it per filing. An unchecked box alone does not establish license status. The 2009 file lacks facility numbers, and files through 2012 lack the state license number field.

## Eligibility

Select one return per EIN and exact period. Where versions compete, select only a sole amendment. The 2017 input has 91 unresolved pairs, so all 182 affected rows remain excluded. Require a nongroup Form 990, a nonpartial 365- or 366-day period agreeing with the source duration, and at least one Part V listing. Each flag is 1 for a qualifying return, otherwise 0.

* **Pay peers** (`pay_eligible`) require the calendar year end within that period. No community benefit threshold enters this flag. Actual compensation availability and role checks are separate.
* **Strict** (`eligible`) follows the original benefit screen. Reported net community benefit must be positive and equal gross expense less direct offsets. Financial assistance and Medicaid amounts must both be present, nonnegative and sum to no more than reported net.
* **Totals** (`total_eligible`) requires the same positive net and exact arithmetic plus a reported expense fraction. It omits the two component checks. Eighteen strict returns lack a percentage. This is a separate, overlapping population.
* **Alternate** (`alternate_eligible`) retains all strict returns and adds only the eligible category reconciliations described below.

| Tax year | Part I | Part V | Pay peers | Strict | Totals | Floor ties | Alternate |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2009 | 1,593 | 6,650 | 1,469 | 1,027 | 1,199 | 0 | 1,027 |
| 2010 | 2,469 | 4,423 | 2,373 | 1,693 | 1,979 | 0 | 1,693 |
| 2011 | 2,472 | 3,868 | 2,379 | 1,780 | 2,059 | 0 | 1,780 |
| 2012 | 2,454 | 3,815 | 2,353 | 1,751 | 2,050 | 2 | 1,751 |
| 2013 | 2,439 | 3,706 | 2,347 | 1,751 | 2,057 | 4 | 1,751 |
| 2014 | 2,420 | 3,706 | 2,323 | 1,698 | 2,000 | 9 | 1,698 |
| 2015 | 2,397 | 3,635 | 2,305 | 1,622 | 1,865 | 66 | 1,688 |
| 2016 | 2,330 | 3,594 | 2,248 | 1,609 | 1,788 | 193 | 1,798 |
| 2017 | 2,415 | 3,768 | 2,136 | 1,559 | 1,743 | 179 | 1,738 |
| 2018 | 2,331 | 3,648 | 2,222 | 1,621 | 1,807 | 202 | 1,818 |
| 2019 | 2,306 | 3,636 | 2,189 | 1,556 | 1,736 | 216 | 1,768 |
| 2020 | 2,351 | 3,732 | 2,226 | 1,575 | 1,736 | 245 | 1,815 |
| 2021 | 2,327 | 3,685 | 2,216 | 1,547 | 1,704 | 257 | 1,799 |
| 2022 | 2,360 | 3,738 | 2,230 | 1,540 | 1,708 | 301 | 1,839 |
| 2023 | 2,341 | 3,778 | 2,227 | 1,448 | 1,626 | 421 | 1,864 |
| 2024 | 2,278 | 3,788 | 2,173 | 1,333 | 1,527 | 503 | 1,829 |
| **All** | **37,283** | **63,170** | **35,416** | **25,110** | **28,584** | **2,598** | **27,656** |

Missing amounts remain blank. Across all filings, 4,008 Medicaid amounts, 1,563 assistance amounts and 569 expense fractions are missing. These counts overlap. The 48 reported zero fractions among otherwise eligible totals remain zero. The tables record selection and availability only.

## Category floor sensitivity

The [2012 IRS instructions](https://www.irs.gov/pub/irs-prior/i990sh--2012.pdf#page=4) allowed category net amounts to be negative. The [2015 instructions](https://www.irs.gov/pub/irs-prior/i990sh--2015.pdf#page=4) and [2024 instructions](https://www.irs.gov/pub/irs-prior/i990sh--2024.pdf) direct filers to enter zero for a negative net. The alternate screen starts in 2015. Earlier arithmetic patterns remain diagnostic only.

For example, suppose one service costs $100 with no offset, and another costs $30 with $40 of offsets. Reporting $100 and $0 as the two category nets produces $100 net, even though the aggregate subtraction gives $90. The $10 difference equals the excess offsets on the second line.

The [diagnostic lock](../config/benefit_floors.lock.json) pins a separate `floor.csv` with one row per filing. Its `amount` sums only excess offsets on individual categories with both inputs reported and an explicit zero net. The eight lines are financial assistance, Medicaid, other means-tested programs, community health services, professional education, subsidized services, research and contributions. Subtotals are excluded. A zero diagnostic amount means no qualifying adjustment was observed.

The `floor_tie` flag requires an initial strict exclusion for aggregate arithmetic, a positive difference explained exactly by those adjustments and independent agreement of all three reported category sums with the gross, offset and net totals. Missing fields remain missing. The check sums available values and cannot prove every category was complete. Of 4,563 arithmetic exclusions, 2,598 reconcile this way. Applying the year cutoff and original component tests allows 2,546 additions. No reported amount changes. A strict exclusion alone is insufficient evidence of a reporting error.

## Restore and verify

```sh
python pipeline/benefit_history.py --fetch
python pipeline/benefit_floors.py
python pipeline/benefit_history.py --verify
python pipeline/benefit_floors.py --verify
python -m unittest discover -s tests -p "test_benefit*.py"
```

Fetch restores missing pinned inputs. Verification recomputes counts and hashes from local inputs without writing or using the network. If a publisher changes the bytes, review the affected annual release before updating either lock.
