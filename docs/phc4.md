# What can Pennsylvania’s hospital accounts verify?

[Compare reporting periods](../site/origins.html#scope) · [PHC4 evidence](../site/tracker.html#phc4) · [Locked records](../config/phc4.lock.json)

For Endless Mountains Health Systems, **both PHC4 operating margins can be reproduced to two decimal places** with two amounts from the hospital column of its financial statements. The arithmetic uses net patient service revenue and operating expenses. The hospital’s full operating statement also includes contributions and other revenue, which change the result.

## Identify the year first

The Pennsylvania Health Care Cost Containment Council (PHC4) published [FY2024 Volume One](https://www.phc4.org/wp-content/uploads/Financial-Analysis-2024-Volume-One.pdf) on [July 17, 2025](https://www.phc4.org/news-and-press-releases/phc4s-financial-analysis-of-general-acute-care-hospitals-in-pennsylvania-shows-significant-changes-in-margins/) and [FY2025 Volume One](https://www.phc4.org/wp-content/uploads/FinRprt-2025-Vol-One.pdf) on [June 11, 2026](https://www.phc4.org/news-and-press-releases/twenty-six-percent-of-pa-general-acute-care-hospitals-post-negative-total-margins-in-fiscal-year-2025/). Each uses financial statements supplemented by hospital submissions. The two editions and two schedules from the Federal Audit Clearinghouse can draw on common records. Their agreement is a cross-check on the reported numbers.

Most PHC4 hospitals end their reporting year on June 30. Footnote 1 identifies a different year-end and specifies the fiscal year ending before that June 30. PHC4 supplies the convention, while the audit and Form 990 establish the December year-end for this hospital. The comparison uses reviewed facility names and geography. PHC4’s tables do not provide Medicare provider numbers.

| PHC4 volume and PDF pages | Hospital period | CMS report for CCN 391306 | Independent period evidence |
| --- | --- | --- | --- |
| [FY2024, pp. 23–24](https://www.phc4.org/wp-content/uploads/Financial-Analysis-2024-Volume-One.pdf#page=23), notes p. 32 | Jan–Dec 2023 | [817617](../site/profile.html?ccn=391306&report=817617) | [Combining schedule p. 29](https://app.fac.gov/dissemination/report/pdf/2023-12-GSAFAC-0000057915#page=29) · [Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202413209349316056_public.xml) |
| [FY2025, pp. 22–23](https://www.phc4.org/wp-content/uploads/FinRprt-2025-Vol-One.pdf#page=22), notes p. 30 | Jan–Dec 2024 | [837482](../site/profile.html?ccn=391306&report=837482) | [Combining schedule p. 33](https://app.fac.gov/dissemination/report/pdf/2024-12-GSAFAC-0000419694#page=33) · [Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202513219349304991_public.xml) |

Each return names one Montrose hospital in Schedule H. Schedule D confirms its expense to the dollar. Use the first entity column for Endless Mountains Health Systems, Inc. The combined column also includes the medical care foundation.

## Three calculations for the same hospital

| Amount or ratio | Calendar 2023 | Calendar 2024 |
| --- | ---: | ---: |
| CMS net patient revenue | $20,081,179 | $20,081,179 |
| CMS operating expenses | $24,053,530 | $24,987,507 |
| CMS patient-service margin | −19.78% | −24.43% |
| Audit schedule, net patient service revenue | $20,657,451 | $17,731,764 |
| Audit schedule, total operating revenue | $20,917,961 | $18,366,206 |
| Audit schedule, expenses | $24,053,531 | $24,987,508 |
| Patient-only calculation from schedule | −16.43998% | −40.91947% |
| **Published PHC4 operating margin** | **−16.44%** | **−40.92%** |
| Full operating margin from schedule | −14.99% | −36.05% |
| Published PHC4 total margin | −12.82% | −35.59% |
| Total margin from schedule before transfers | −13.56% | −34.27% |

Calculate each margin as 100 × (revenue − expenses) / revenue using the stated revenue base. For the 2024 patient-only calculation, $17,731,764 less $24,987,508 gives a loss of $7,255,744. With $433,415 of contributions and $201,027 of other operating revenue, the schedule instead shows a $6,621,302 operating loss. Adding $243,537 of investment income yields a $6,377,765 loss before transfers.

[PHC4’s definitions, PDF p. 29](https://www.phc4.org/wp-content/uploads/FinRprt-2025-Vol-One.pdf#page=29) distinguish patient revenue after bad debt from total operating revenue. PHC4 defines operating margin using total operating revenue and total margin using all revenue. A two-decimal match with the patient-only calculation cannot establish how the hospital classified other income in its submission. The total margins do not match.

PHC4 displays net patient revenue in whole millions of $20 million and $17 million. The corresponding schedule amounts would round to $21 million and $18 million. The published numbers cannot be used to reconstruct precise dollars or infer a specific rounding policy. The CMS expense is $1 lower than the hospital column each year. CMS revenue repeats while the other records change. These observations support checking the [Pennsylvania group sensitivity](proof.md#reproduce-the-pennsylvania-result) and leave the original figures intact.

## Why eight Geisinger rows stay separate

The [FY2024](https://www.phc4.org/wp-content/uploads/Financial-Analysis-2024-Volume-One.pdf#page=20) and [FY2025](https://www.phc4.org/wp-content/uploads/FinRprt-2025-Vol-One.pdf#page=19) rows for Bloomsburg, Danville and Lewistown have footnote 1. So do Wyoming Valley’s rows on PDF pages 23–24 and 22–23 respectively. Each candidate CMS report ends June 30. In the browser data, dates and IDs in `unmatched` identify the **rejected CMS candidate**. No exact PHC4 period or financial difference is assigned to those rows.

For Danville, FY2025 shows $1,819 million of patient revenue, $1,694 million of operating expense and an 11.72% operating margin. The [Geisinger Medical Center Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202543219349319044_public.xml) covers calendar 2024, a possible reporting period under footnote 1. It lists both Geisinger Medical Center and Geisinger Encompass Health LLC in Schedule H group A. The return includes $1,975,446,934 of program service revenue, including $1,970,379,780 labeled healthcare. PHC4’s hospital-level patient revenue and these filer totals have different definitions and potential scope. The filing cannot determine how much belongs to one provider.

Schedule H Part I reports $374,070,576 of community benefit costs less $242,495,333 of direct offsetting revenue, or **$131,575,243 net, 7.50% of expenses**. The $10,746,671 of financial assistance at cost is included in that total. Retain the amount once for the filing. Neither the two facility listings nor a geographic allocation of patients justifies splitting it.

## Verification

The [builder](../pipeline/phc4.py) checks the locked two state PDFs, the Geisinger XML, two previously retained hospital audit PDFs, two Montrose XML returns and the selected CMS statement projection. State tables were checked visually against their PDF pages. Deep verification re-extracts the money and margin columns, checks fiscal footnotes and definitions, and re-reads the audit schedules. The regular offline check verifies original bytes and recomputes the results using the locked, reviewed cells.

```sh
python -B pipeline/phc4.py --check
python -B -m unittest discover -s tests -p test_phc4.py
python -m pip install pypdf==6.21.4
python -B pipeline/phc4.py --check --deep
```

Use the pinned project DuckDB. The full PDF replay and a new build require pypdf. Run `python -B pipeline/phc4.py` to build or add `--fetch` to restore missing public documents if they match the locked hashes. The raw CMS projection comes from the existing national pipeline. The output is `site/phc4-data.js`. Amounts are dollars except for fields ending in `_m`, which preserve the published millions. Margins and shares are percentages. A changed edition requires reviewing fiscal boundaries, facility names, financial columns and source locators before changing the lock.
