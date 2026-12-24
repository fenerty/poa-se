# Do hospitals with high markups receive more from Medicare?

Austin P. Fenerty · Present on Admission: Standard Error

**The average charge was 72% higher. Medicare paid 3% less.** I compared 127,080 disclosed stays at 50 hospitals with other hospitals in the same states, giving each diagnosis group the same weight on both sides. These are differences in average dollars per stay. The comparison cannot establish what caused them or how much hospitals earned on those stays.

[Try the comparison](../site/paired.html?demo=markup&v=stories1) · [Inspect the claims SQL](../warehouse/markup_study.sql) · [Trace the provider selection](../pipeline/markup_study.py)

## Which hospitals did I compare?

[Bai and Anderson, *Health Affairs*, June 2015](https://www.healthaffairs.org/doi/abs/10.1377/hlthaff.2014.1414) reported that 50 high-markup hospitals charged roughly ten times their Medicare-allowable costs. The authors distinguished posted charges from what insurers actually pay. I asked how payments compared in a separate sample.

**The original ranking remains unresolved.** The published study had 4,483 hospitals. My independent screen retained 3,538. The [source comparison](claims-research.md#2-which-column-goes-on-top) details the worksheet columns, date window, and later filing revisions. Recovering the authors’ historical edition and exclusions would be necessary for a replication.

I used the CMS file labeled 2012, whose hospitals reported different fiscal periods. Of 4,540 included short-term and critical access filings, 998 lacked a usable cost, one further filing lacked a usable charge, and three remaining ratios were at or below 0.2. This sequence counts each excluded report once. Among the filings missing a usable cost were 966 critical access hospitals.

I ranked the remaining provider numbers by unrounded combined inpatient and outpatient charges divided by costs, keeping the highest 50. There was no tie at the boundary. Their mean ratio was 10.219. Each provider contributed once. Only eight of the 50 reports covered precisely the claims period, October 1, 2011, through September 30, 2012.

For example, Bayonne (310025) ranked third in this screen. Its report 784681 covers January through December 2012. [CMS Worksheet C, Part I](https://www.cms.gov/regulations-and-guidance/guidance/transmittals/downloads/r5p240f.pdf#page=61), line 202, gives the following values in [the 2012 archive](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2012.ZIP), member `HOSP10_2012_nmrc.csv`.

| Column | Field | Amount | One-based record |
| --- | --- | ---: | ---: |
| 5 | Costs | $124,977,018 | 15,575,485 |
| 8 | Combined charges | $1,566,019,074 | 15,575,488 |

These amounts give 12.53 times cost. This hospital-wide ratio determines membership. The Medicare inpatient charges and payments below come from a different file.

## What changes when we compare the same mix of stays?

The [FY2012 Medicare claims release](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2012_csv.zip) reports fee-for-service stays in the 100 most frequently billed diagnosis-related groups (DRGs). [CMS suppresses groups with fewer than 11 stays](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_methodology.pdf#page=4). An absent group remains unknown. Total payment includes the Medicare portion and other contributions, such as patient cost sharing.

The financial join matched 3,114 of 3,317 provider numbers, including all 50 leaders. I set aside 203 providers outside the financial screen. Before filtering, the join preserved 157,747 hospital–DRG rows, 6,662,965 stays, and the discharge-weighted sums of all three dollar measures. It introduced no conflicting states.

- **Pooled** gives each disclosed stay equal weight within its own group of hospitals. The 3,064 comparison hospitals keep their own distribution of cases.
- **Same mix** computes the comparison average within each state and DRG, then weights that average by how many stays the 50 hospitals reported there. A total of 1,395 comparison hospitals contributed to the 982 combinations. Every combination had at least seven comparison hospitals. All 127,080 stays at the 50 hospitals remain in both views.

| Average per disclosed stay | Highest 50 | Pooled peers | Same-mix peers | Difference vs. same mix |
| --- | ---: | ---: | ---: | ---: |
| Covered charges | $70,736.66 | $36,867.21 | $41,075.56 | +72.21% |
| Medicare portion | $7,241.45 | $8,601.89 | $7,458.67 | −2.91% |
| Total payment | $8,449.52 | $9,911.33 | $8,689.74 | −2.76% |

The percentage divides the difference by the unrounded peer average. With pooled peers, the Medicare gap is −15.82%. Matching state and DRG narrows it to −2.91%. Severity within a DRG, local wages, teaching adjustments, and other payment factors may still differ.

**What if both sides must have identical dates?** Keeping only aligned filings leaves eight of the selected 50 and 19,217 stays. Across 349 state and DRG combinations, matched charges were $65,844.74 versus $34,199.84, while Medicare paid $7,112.37 versus $7,149.36. Three combinations had just one peer. The smaller sample also changes which hospitals contribute. This is a check on sensitivity to dates, with limited coverage.

## How to verify the comparison

Local edition `cea230be340db822` uses the [worksheet receipt](../config/worksheet.lock.json), [claims receipt](../config/claims-legacy.lock.json), and pinned public Parquet inputs. The builder checks each provider list in the SQL against its own worksheet join. It also checks the matched results by forming group averages first. The [display file](../site/markup-data.js) and [receipt](../config/markup-study.sha256) travel with both editions.

The hosted editor recalculates the payment comparison from the FY2012 claims partition using the reviewed provider lists. The offline ZIP includes the results and source. Rebuilding the ranking requires the local Worksheet C archive. To check the selected bytes, run `python -B -m pipeline.markup_study --verify`. From a full checkout, use `--replay` for the entire calculation or `--trace 310025` for Bayonne’s record locations. Run `python -B -m unittest tests.test_markup_study` for the control cases.
