# Why Loma Linda’s reported margin jumped 86.90 points

**The jump is traceable to one unusually large entry in the original cost report.** Loma Linda University Medical Center, Medicare provider 050327, reported a 2012 patient-service margin of −6.13% and a 2014 margin of +80.77%. In 2014, a line labeled `OBSERVATION` added **$5,330,496,894** to gross patient revenue. Its inpatient amount exactly repeats the preceding inpatient subtotal. Its outpatient amount also matches the preceding subtotal if a separate $50 million home-health discrepancy is accounted for.

The pattern strongly suggests a repeated subtotal. The source does not establish how it arose or what the hospital intended to report. The published series retains the reported values. This case warrants review before interpreting the movement as a change in hospital performance.

## Follow the original entries

The [CMS FY2014 download](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2014.ZIP) contains report **742827**, row 5,673 of the headerless RPT file. Its period is January 1 through December 31, 2014. The hospital’s [annual CMS summary](https://data.cms.gov/sites/default/files/2026-09/64bbb8b4-55c1-410f-a676-afff804e571c/CostReport_2014_Final.csv) has the same report at data record 5,692.

The [CMS reporting specification for worksheet G-2](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/Downloads/R3P240s.pdf#page=61) provides a free-text description for line 27, other patient revenue. The label appears on ALPHA line **3,158,025**, worksheet `G200000`, line `02700`, column `00000`. The dollar values follow in the NMRC file. A dash indicates no populated cell. All amounts below are dollars.

| G-2 part I | Inpatient | Outpatient | Total | NMRC physical lines |
| --- | ---: | ---: | ---: | --- |
| 17 · Routine and special care subtotal | 1,595,078,603 | — | 1,595,078,603 | 16,656,450–451 |
| 18 · Ancillary services | 1,973,346,129 | 1,502,391,497 | 3,475,737,626 | 16,656,452–454 |
| 19 · Outpatient services | 109,851,824 | 144,339,692 | 254,191,516 | 16,656,455–457 |
| 22 · Home health | — | 55,489,149 | 55,489,149 | 16,656,458–459 |
| **Sum of populated lines 17–26** | **3,678,276,556** | **1,702,220,338** | **5,380,496,894** | Calculated |
| **27 · OBSERVATION** | **3,678,276,556** | **1,652,220,338** | **5,330,496,894** | 16,656,460–462 |
| 28 · Gross revenue | 7,356,553,112 | 3,354,440,676 | 10,710,993,788 | 16,656,463–465 |

Line 17 already includes the earlier subtotals. Adding each populated line from 17 through 27 once reproduces all three line 28 totals. The raw text includes the full values above the 32-bit integer range. Python integer arithmetic reproduces both the raw and summary figures without overflow. There is one matching RPT row and one instance of each selected cell.

### Where the $50 million comes from

Worksheet C part I line 101 column 7 records **$5,489,149** in outpatient home-health charges, exactly $50 million below G-2 line 22. The same $5,489,149 appears on B-1 line 101 column 16 and `H210002` line 20 column 16. Their respective NMRC lines are 16,654,333, 16,653,584 and 16,656,839. In 2012, 2013 and 2015 the G-2 and C home-health figures agree within each year.

Using the C figure solely to check the arithmetic gives $1,502,391,497 + $144,339,692 + $5,489,149 = **$1,652,220,338**, precisely the outpatient amount reported again on G-2 line 27.

A second comparison checks the scale. Worksheet C line 200 column 8 shows $5,363,559,360 of charges across all services. Line 92 shows $33,055,575 for observation beds. Their difference, $5,330,503,785, is just $6,891 above G-2 line 27. The cost-center labels are in worksheet A. Charges on C and financial revenue on G-2 can differ, so neither comparison establishes a corrected revenue figure.

### The numbers reconcile through G-3

G-3 lines 1 through 5 on NMRC records 16,656,470–474 carry the full G-2 gross revenue, deduct $4,296,715,535 of allowances, and report $6,414,278,253 in net patient revenue. Operating expenses of $1,233,753,680 leave $5,180,524,573 in service income. Dividing that income by net patient revenue gives **80.77%**. The allowances are present. Arithmetic checks alone would admit the observation.

**Sensitivity check only.** Removing the full line 27 amount from gross revenue, net revenue and service income, holding every other entry fixed, yields $1,083,781,359 in net patient revenue and −$149,972,321 in service income. The resulting −13.84% margin would be 7.71 points below 2012. This exercise shows how much one line matters. It leaves the home-health discrepancy in place and could remove valid observation revenue. No replacement value enters the financial series.

## What changed between reports

The [CMS hospital documentation](https://www.cms.gov/files/zip/hospital2010-documentation.zip) explains that the extract retains the highest report status for each period. The [current CMS release](https://www.cms.gov/data-research/statistics-trends-and-reports/cost-reports), dated October 6, 2026 with data through September 30, supplies four fiscal files. The [NBER hospital archive](https://www.nber.org/research/data/hcris-hosp) preserves an earlier CMS extract. Its FY2014 ZIP has a February 24, 2023 modification date and predates the later settlement.

| Source ZIP | Report | RPT row | Status | HCRIS process date | G-2 line 27 | Margin |
| --- | --- | ---: | --- | --- | ---: | ---: |
| [CMS 2012](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2012.ZIP) | 748204 | 3,381 | Reopened | 2023-08-15 | $14,736,773 | −6.13% |
| [CMS 2013](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2013.ZIP) | 799868 | 5,696 | Settled with audit | 2025-03-17 | $29,838,670 | −11.91% |
| [NBER 2014](https://data.nber.org/hcris/2552-10/web_update/HOSP10FY2014.zip) | 621835 | 3,803 | Amended | 2018-03-29 | $5,330,496,894 | +80.77% |
| [CMS 2014](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2014.ZIP) | 742827 | 5,673 | Settled with audit | 2023-05-29 | $5,330,496,894 | +80.77% |
| [CMS 2015](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2015.ZIP) | 755521 | 5,590 | Settled without audit | 2023-11-17 | — | −17.46% |

The two 2014 rows cover the same hospital and dates. **All 27 selected G-2 and G-3 cells agree across versions**, including the unusual line 27. The earlier ALPHA label is on line 1,949,715 and its three values are on NMRC lines 9,789,223–225. The two extracts place the anomaly in the amended report by March 2018. The original as-submitted version remains unobserved. Status “settled with audit” alone cannot establish the accuracy of every worksheet entry. In 2013 line 27 also carries the observation label. In 2012 the label is absent. In 2015 the whole line is absent.

Three of 97 selected worksheet cells differ across the two 2014 versions. C line 200 column 5 decreased by $76,735. Routine adult and pediatric beds on S-3 line 1 fell from 458 to 35 and total hospital beds on line 14 fell from 746 to 323, both changes of 423. Available bed days, inpatient days and discharges remained identical.

| Reporting year and version | Beds at end | Available bed days | Patient days | Discharges | Observation bed days | C observation charges |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2012 | 793 | 289,085 | 190,908 | 31,187 | 3,754 | $14,230,822 |
| 2013 | 793 | 288,317 | 185,978 | 30,855 | 5,657 | $22,889,586 |
| 2014 amended | 746 | 272,374 | 179,568 | 28,607 | 7,320 | $33,055,575 |
| 2014 settled | 323 | 272,374 | 179,568 | 28,607 | 7,320 | $33,055,575 |
| 2015 | 445 | 162,425 | 111,651 | 19,063 | 4,603 | $22,692,282 |

[CMS instructions for S-3](https://www.cms.gov/regulations-and-guidance/guidance/transmittals/downloads/r4p240.pdf#page=23) distinguish beds at period end from bed days available throughout the year. Dividing 272,374 by 365 gives about 746 average available beds. An end-of-period count can change substantially in a year when reporting scope shifts. Line 28 reports observation bed days separately from line 14.

**A separate provider appears late in 2014.** The FY2015 CMS archive includes Loma Linda University Children’s Hospital, CCN 050778, at the same street address with a suite number. Its report 668774 at RPT row 4,248 covers November 21 through December 31, 2014. Report 653660 at row 4,009 covers calendar 2015. Both have 343 beds. The medical center’s own 2014 A-8 line 45 entries also reference children’s hospital cost adjustments. These records make reporting scope a concern. They cannot establish the reason for the 423-bed revision or explain the repeated dollars. The pipeline keeps the providers separate.

## Reproduce the evidence

The [source lock](../config/hcris_trace.lock.json) retains the URLs, dates, checksums and ZIP member inventories. The five original ZIPs total 697,665,825 bytes. The [extractor](../pipeline/hcris_trace.py) streams the members in memory and retains 455 selected worksheet cells from seven reports in `data/raw/hcris_trace/trace.json`. Its six current reports each tie to 14 fields in the [locked annual CMS files](../config/cms.lock.json). The archived amendment remains a distinct version.

```sh
python pipeline/capture.py
python pipeline/hcris_trace.py --fetch
python pipeline/hcris_trace.py --verify
python -m unittest discover -s tests -p test_hcris_trace.py
```

Each worksheet key is the raw worksheet, line and column code. Its record locator counts physical lines from one in the named headerless member. `puf_record` counts data rows after the header in the annual summary. Missing optional entries remain null. The diagnostic is separate from the unaltered annual amounts. Verification checks the locked source bytes and rebuilds the evidence offline. Changed upstream ZIPs require review and a new edition.
