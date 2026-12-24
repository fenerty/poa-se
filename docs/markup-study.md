# Did Medicare pay more at the hospitals with the highest markups?

Austin P. Fenerty · Present on Admission: Standard Error

**The hospitals on the published list billed 72% more per stay. Medicare paid 3% less.** I compared hospitals in the same states, giving each diagnosis group the same weight on both sides. Selecting hospitals from our own cost reports gives almost the same result.

[Try both lists](../site/paired.html?demo=markup&v=rosters2) · [Original Appendix A](https://www.murphy.senate.gov/imo/media/doc/50%20Hospitals%20with%20Highest%20Markups.pdf#page=1) · [Reviewed provider IDs](../config/markup-crosswalk.json) · [Claims SQL](../warehouse/markup_study.sql)

## Does changing the list change the answer?

[Bai and Anderson, *Health Affairs*, June 2015](https://www.healthaffairs.org/doi/abs/10.1377/hlthaff.2014.1414) ranked hospitals on charges divided by Medicare-allowable costs. The top 50 averaged roughly ten times cost. The authors distinguished charges from payments. The Medicare payment comparison here is a separate question.

**48 of the 50 hospitals appear on both lists.** All 50 published names map to distinct CMS provider numbers and cost reports. Only 49 appear in the public FY2012 claims file. Texas General stays on the published list with unknown volume. I used no substitute or imputed payments.

| FY2012, same state and diagnosis mix | Published list | Our list |
| --- | ---: | ---: |
| Hospitals with disclosed stays | 49 of 50 | 50 of 50 |
| Disclosed stays | 125,558 | 127,080 |
| Average charge / peer charge | $70,212.97 / $40,782.50 | $70,736.66 / $41,075.56 |
| Charge difference | +72.16% | +72.21% |
| Average Medicare payment / peer payment | $7,221.27 / $7,446.91 | $7,241.45 / $7,458.67 |
| Medicare difference | −3.03% | −2.91% |
| Average total payment / peer payment | $8,427.64 / $8,681.20 | $8,449.52 / $8,689.74 |
| Total payment difference | −2.92% | −2.76% |

**The choice of comparison matters more than the choice of list.** Using each group’s own mix, Medicare paid 16.05% less at the published hospitals. Matching the state and diagnosis mix reduces that gap to 3.03%. Switching lists after matching moves the gap by just 0.12 percentage points. The data cannot establish what caused the difference, what a private insurer paid, or how much a hospital earned on these stays.

## Where do the lists differ?

| Hospital | CMS ID | Published rank | Our rank | Disclosed stays | Our 2012 report |
| --- | --- | ---: | ---: | ---: | ---: |
| Texas General Hospital, TX | `670083` | 11 | Excluded | Unknown | 587802 |
| Lake Granbury Medical Center, TX | `450596` | 50 | 51 | 608 | 770931 |
| St. Anthony’s Hospital, Houston, TX | `450795` | Outside 50 | 1 | 88 | 654389 |
| Helene Fuld Medical Center, Trenton, NJ | `310092` | Outside 50 | 19 | 2,042 | 784278 |

Texas General reported August 1 through December 31, 2012. Its 10.765 ratio rounds to the published 10.8, but the five-month report fails our duration rule. Lake Granbury’s 9.176 ratio places it just below the cutoff. The change in stays reconciles exactly. Start with 127,080, remove 88 and 2,042, and add 608 to get 125,558 disclosed stays.

**Linkage.** Appendix A gives hospital names, states, and ranks. We assigned CMS identifiers using financial reports and claims, retaining report IDs and source rows in the [crosswalk](../config/markup-crosswalk.json). We used FY2013 names for five aliases, including Bayfront Health Brooksville and Parkway in Decatur. No FY2013 dollars enter the comparison. For Doctors Medical Center in California, [Tenet’s 2013 filing](https://www.sec.gov/Archives/edgar/data/70318/000110465914012768/a13-26042_110k.htm), city, and ownership support Modesto (`050464`). These links identify reporting providers. A provider number can cover multiple campuses.

**What reproduces?** At one decimal place, 45 of 50 Worksheet C ratios agree with the appendix. Differences remain for Bayonne, Paul B. Hall, Oak Hill, Hahnemann, and Southside. The published pool had 4,483 hospitals. Our independent screen retained 3,538. The [source comparison](claims-research.md#2-which-column-goes-on-top) covers the worksheet references, date window, and filing revisions. Recovering the names lets us test payments without assuming we reproduced the authors’ selection process.

## How did we build our own ranking?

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

The financial join matched 3,114 of 3,317 provider IDs. The same 203 providers outside the financial screen remain excluded in both runs. Before filtering, the join preserved 157,747 provider–DRG rows, 6,662,965 stays, and the discharge-weighted totals of all three dollar measures. There were no state conflicts. Each list’s peers exclude its own members.

- **Each group’s mix** gives every disclosed stay equal weight within its group. With the published list, 3,065 peers averaged $36,885.79 in charges, $8,601.96 in Medicare payments, and $9,911.42 in total payments. The corresponding differences were +90.35%, −16.05%, and −14.97%. With our list, 3,064 peers produced differences of +91.87%, −15.82%, and −14.75%.
- **Same mix** takes a peer average within each state and DRG, then weights that average by how many stays the selected hospitals reported there. For the published list, 1,396 peers covered all 961 combinations. For ours, 1,395 covered all 982. Every combination had at least seven peers. No disclosed stay at a selected hospital was dropped for lack of a comparison.

The percentage compares each unrounded mean with its unrounded peer mean. Wages, teaching adjustments, and severity within a diagnosis can still differ. Only eight reports on each list cover the exact claims period.

**What if both sides must have identical dates?** Keeping only aligned filings leaves eight of our independently selected 50 and 19,217 stays. Across 349 state and DRG combinations, matched charges were $65,844.74 versus $34,199.84, while Medicare paid $7,112.37 versus $7,149.36. Three combinations had just one peer. The smaller sample also changes which hospitals contribute. This is a check on sensitivity to dates, with limited coverage.

## How to verify the comparison

Local edition `c26a8bede3aa8c76` uses the [worksheet receipt](../config/worksheet.lock.json), [claims receipt](../config/claims-legacy.lock.json), and pinned public Parquet inputs. The builder checks both lists in SQL against the ranked filings and the reviewed crosswalk. Pass the downloaded original to `python -B -m pipeline.markup_study --appendix PATH` to verify the PDF receipt and every published rank, name, state, and ratio. It also checks the matched results by forming group averages first. The [display file](../site/markup-data.js) and [receipt](../config/markup-study.sha256) travel with both editions.

The hosted editor recalculates the payment comparison from the FY2012 claims partition using the reviewed provider lists. The offline ZIP includes the results and source. Rebuilding the ranking requires the local Worksheet C archive. To check the selected bytes, run `python -B -m pipeline.markup_study --verify`. From a full checkout, use `--replay` for the entire calculation or `--trace 310025` for Bayonne’s record locations. Run `python -B -m unittest tests.test_markup_study` for the control cases.
