# What the CEO compensation figures measure

**563 of 1,333 comparable hospital filings had one explicit CEO role that reconciled across both forms.** Their median total compensation was $1,110,967 for calendar 2024. Among the 563 observations, 199 had a normalized name that also appeared on another selected filing. Removing every observation with a recurring name lowers the median to $791,213.50. This sensitivity check illustrates how related organizations can affect a filing-level statistic.

The unit is a **filing with a matched role**. A title can describe leadership of a parent, system or region. The result cannot tell us how much an individual hospital paid its own CEO. People can hold more than one role, and the same person can appear on several returns. The study makes no estimate of the number of unique executives or total industry payroll.

## Coverage and results

| Scope | Candidate filings | Matched observations | 25th percentile | Median | 75th percentile |
| --- | ---: | ---: | ---: | ---: | ---: |
| Comparable filings | 1,333 | 563 | $521,787 | $1,110,967 | $2,566,012 |
| Comparable filings listing one hospital | 1,102 | 468 | $468,978 | $995,986.50 | $2,226,391 |
| Drop all repeated names from the first matched sample | 563 | 364 | $419,287 | $791,213.50 | $1,403,205 |

The median averages the two middle values when needed. Quartiles use the nearest rank, rounding the observation count times the requested fraction up to a whole rank. All dollars are nominal. An exact shared name can represent different people, while spelling variants can hide the same person. The third row tests that uncertainty. It does not identify people across filings.

Among 563 matched observations, 273 report positive compensation from related organizations in Part VII column E. Of 249 observations with zero in column D, 247 report a positive amount in E. Two have explicit zero totals on both forms. Both remain in the distribution. A field left blank would fail the comparison instead.

## Evidence and selection

The [Urban Institute NCCS e-file catalog](https://nccs.urban.org/nccs/catalogs/catalog-efile-v3_1.html) published this version on October 9, 2026. The [source lock](../config/pay.lock.json) pins release `efile_v3_1`, the two national extracts and hashes of the hospital inputs from the [Schedule H lock](../config/nonprofit.lock.json). The [variable dictionary](https://nonprofit-open-data-collective.github.io/concordance990/articles/data-dictionary-990.html) documents the extract fields.

| Tax year 2024 table | National rows | Rows with a Schedule H Part I filing ID | Distinct hospital filings |
| --- | ---: | ---: | ---: |
| [Form 990 Part VII, section A](https://nccs-efile.s3.us-east-1.amazonaws.com/public/efile_v3_1/F9-P07-T01-COMPENSATION-2024.parquet) | 5,137,965 | 62,382 | 2,278 |
| [Schedule J, part II](https://nccs-efile.s3.us-east-1.amazonaws.com/public/efile_v3_1/SJ-P02-T01-COMPENSATION-DTK-2024.parquet) | 333,382 | 32,610 | 2,239 |

1. Filter both extracts to the 2,278 exact Part I filing IDs (`OBJECTID`). Verify the employer ID, reporting period, return type and flags. Reject duplicate `OBJECTID` and `TABLE_ID` pairs within each extract. A table row number has meaning only in its own table.
2. Require a tax period that covers December 31, 2024. The [IRS Part VII instructions, pages 26–32](https://www.irs.gov/pub/irs-prior/i990--2024.pdf#page=26) use compensation from the calendar year ending in the reporting period. Lancaster General's fiscal year ended June 2025, so the role figures cover calendar 2024.
3. Look for a single explicit CEO or chief executive officer title and a current officer flag in Part VII. Reject multiple potential CEO rows on either form, including simultaneous former and current titles. Reject uncertain titles such as interim, deputy or date-qualified roles. A president title by itself is insufficient. Require the same name and title on Schedule J, after Unicode normalization, case folding and whitespace cleanup. Reject a name appearing more than once on either form in this filing.
4. Require all three Part VII amounts and six Schedule J amounts on **each** of its two payer lines. Preserve missing values as missing. Verify each payer's components and exact integer-dollar arithmetic as described below. The two forms describe the same compensation, so count it once.
5. The two forms reconcile for 909 of the 2,278 source returns before the Schedule H comparison screen. The largest exclusions are 495 without a Part VII CEO title and 481 with multiple possible CEO titles. The [pipeline](../pipeline/pay.py) records one reason per filing. Schedule J covers selected people and uses compensation thresholds and other reporting rules. Missing rows and differing amounts can reflect these rules. The results cannot represent all nonprofit hospital leaders.
6. Apply the [Schedule H comparison rules](../warehouse/mission.sql) independently. Retain one unambiguous version per employer and period, preferring a sole amendment when multiple versions exist. Exclude group and partial returns, nonannual periods, missing facility listings and incomplete or inconsistent benefit amounts. Count the eligible filing once regardless of how many facilities it lists. The single-listing comparison uses the number of Part V listings, irrespective of CMS linkage.

## Reading the amounts

| Summary field | Source | Reconciliation |
| --- | --- | --- |
| `org` | Part VII D, reportable compensation from the filing organization | Schedule J line (i), sum of B(i) through B(iii) |
| `related` | Part VII E, reportable compensation from related organizations | Schedule J line (ii), sum of B(i) through B(iii) |
| `other` | Part VII F, estimated other compensation across both payers | Schedule J columns C and D across both lines |
| `j_org`, `j_related` | Schedule J E, total for each payer | Each line must equal its three B amounts plus C and D |
| `total` | Part VII D + E + F | Equal to the sum of the two Schedule J E amounts |

The [IRS Schedule J instructions for Part II](https://www.irs.gov/instructions/i990sj) distinguish base, bonus and other **reportable** pay in column B from retirement or deferred compensation and nontaxable benefits in C and D. Column F on Schedule J identifies amounts previously reported and is excluded from this computation. Reporting exceptions on Part VII can produce legitimate differences, so a failed arithmetic check means the filing did not enter this narrow comparison. A total can include deferred benefits and should not be read as take-home pay or a base salary.

## Independent XML audit

On December 20, 2026 at 01:30 UTC, an independent XML reader checked ten public returns outside the [Lancaster case](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202601349349309360_public.xml). Selection started from the 563 matched comparable filings and omitted Lancaster. Within each of two groups, sort by total dollars and then filing ID. Take one-based positions `floor((2i + 1) × n / 8) + 1` for i = 0, 1, 2, 3. This selected positions 40, 118, 197 and 275 of the 314 filings with positive D and 31, 93, 154 and 216 of the 246 with zero D and positive E. The two remaining filings with explicit zero totals were both included.

Each link opens the public XML URL recorded in the underlying return extract. The two row numbers count `IRS990/Form990PartVIISectionAGrp` and `IRS990ScheduleJ/RltdOrgOfficerTrstKeyEmplGrp` respectively, starting at one in each list. They also match the final numeric component of each selected NCCS row ID in these examples.

| Filing ID | VII / J row | D | E | F | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| [OID-202523219349301847](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202523219349301847_public.xml) | 16 / 3 | $270,805 | $0 | $28,372 | $299,177 |
| [OID-202513189349302231](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202513189349302231_public.xml) | 3 / 5 | $179,234 | $268,850 | $112,609 | $560,693 |
| [OID-202601359349314960](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202601359349314960_public.xml) | 1 / 1 | $987,544 | $0 | $47,688 | $1,035,232 |
| [OID-202612199349301331](https://nccs-efile.s3.us-east-1.amazonaws.com/xml2/v2_3_patch/202612199349301331_public.xml) | 4 / 1 | $2,042,788 | $0 | $629,079 | $2,671,867 |
| [OID-202622229349300767](https://nccs-efile.s3.us-east-1.amazonaws.com/xml2/v2_3_patch/202622229349300767_public.xml) | 1 / 1 | $0 | $587,929 | $35,888 | $623,817 |
| [OID-202630479349301558](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202630479349301558_public.xml) | 10 / 2 | $0 | $1,353,837 | $132,368 | $1,486,205 |
| [OID-202601359349300000](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202601359349300000_public.xml) | 4 / 1 | $0 | $2,687,401 | $412,706 | $3,100,107 |
| [OID-202641359349308879](https://nccs-efile.s3.us-east-1.amazonaws.com/xml2/v2_3_patch/202641359349308879_public.xml) | 1 / 9 | $0 | $4,958,202 | $111,721 | $5,069,923 |
| [OID-202543179349306479](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202543179349306479_public.xml) | 14 / 5 | $0 | $0 | $0 | $0 |
| [OID-202601339349304690](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202601339349304690_public.xml) | 1 / 1 | $0 | $0 | $0 | $0 |

All ten matched on employer ID, exact fiscal dates, officer name and title across the XML tables, Part VII amounts, both payer lines and the final total. The check independently selected CEO rows in the XML and compared the results with the two extracted row IDs and compensation fields. It did not assess excluded filings, prove legal control of any facility or estimate error rates. The XML was read in memory. The ten files are outside the release inputs and offline tests.

<details>
<summary>Original XML byte counts and SHA-256 digests</summary>

| Filing ID | Bytes | SHA-256 |
| --- | ---: | --- |
| OID-202523219349301847 | 110758 | `f95d4f332293056c96305c30e9a3a0ea51e6ef504cb83df2d6e30ab6acb90069` |
| OID-202513189349302231 | 148242 | `a5f0416d23560d0181732f0a29f8347613028745ea6bc6f8630372d9e03fc7d2` |
| OID-202601359349314960 | 135841 | `ccb0a14438142f1df475c34f5ee371ad82ca8d47bb3c612319504cff640904a7` |
| OID-202612199349301331 | 231114 | `0a79870bef0334c0e343e66771721c3f11e6bedc17a7cb77a5df223d2c6c9c27` |
| OID-202622229349300767 | 157535 | `fe32e7d32cac9659896ca036f958ad0088b404a338bd8bf27feafc1303d7ede0` |
| OID-202630479349301558 | 116507 | `7abccf4a25ca1b438c7e66dfe5a3f97ddb4dcf2b454cc50d11b858eaeadb2767` |
| OID-202601359349300000 | 164965 | `fcacc205c7acba89b2b51dafde81b84a0492d9f307e71ab05dd2ec417944a52c` |
| OID-202641359349308879 | 308777 | `dce3a4676b0ace689d435c4c59bd2b345221c24aa74747a9e28d9a8e2e4dcb5a` |
| OID-202543179349306479 | 151923 | `efd14b0cb6b6ebf10a49070b2862a3d43e8f856287324c72d5e5972c326338dc` |
| OID-202601339349304690 | 140121 | `09a3dcd7731fd67b44819b56383e55661e65aff0bf4bae9a269792b853f11d79` |

</details>

## Reproduce locally

From the project root, with Python 3.12 and the pinned DuckDB dependency, run the following commands.

```sh
python pipeline/nonprofit.py
python pipeline/pay.py --fetch
python pipeline/pay.py --verify
python -m unittest discover -s tests -p test_pay.py
```

The first two commands restore missing sources against their existing locks. With the local originals present, `python pipeline/pay.py` generates the summary offline. Verification recomputes the result, checks SHA-256 and byte counts, and leaves all files untouched. The two Parquet inputs total 121,100,684 bytes. Raw public filings contain personal data and remain under the ignored `data/raw/` directory. The generated `data/raw/pay/summary.json` exposes per-filing status, matched dollar amounts and source row IDs. It excludes individual names, titles and name hashes. A new edition requires fresh source locks and a review of comparability, table definitions and the audit sample.
