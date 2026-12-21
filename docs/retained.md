# Did Hendrick Medical Center lose half a billion dollars?

Austin P. Fenerty · December 20, 2026 · Local edition `dec7ea74c08dbab5` of Present on Admission: Standard Error

[Compare the accounts](../site/retained.html) · [Source register](../site/tracker.html#retained) · [All values, locations and hashes](../site/retained-data.js)

The public table shows $504,338,158 in losses across two years. The hospital’s two returns show $120,380,275 more revenue than expenses. A discrepancy within the Medicare filings explains why the apparent losses deserve scrutiny. The 2018 explanation is particularly strong.

## How the 16 were selected

The [2011–24 Hospital Cost Tool download](https://tool.nashp.org/downloads/NASHP%202011-2024%20HCT%20Data%202025%20Dec.xlsx) from NASHP and Rice marks patient revenue invalid on 595 rows. Sixteen have numeric net income. Each flag starts a review. A flag by itself cannot establish a reporting error. The pattern merits review because income normally depends on revenue.

Start from the [full 64,375-row publication join](publication.md) for edition `58b185d3a41fecc5`. Filter Downloadable column R to the literal marker `NA`, distinct from the missing marker `.`, and require a number in U. Use the six-character provider number, both fiscal dates, report ID and source file location. Keep 16 periods at 15 providers. Recheck the sums of U, S and X before and after the join. Charges agree on all 16. Expenses and net income agree on 15. Keep Advanced Dallas with its observed differences. The 16 unedited amounts remain visible alongside the evidence.

## Seven figures with strong contrary evidence

The table uses fiscal end years. “Repeated” means the same signed U amount appears in the matching fiscal row of a public YieldGuard table that cites the December 30, 2025 NASHP edition and leaves patient revenue blank. It demonstrates distribution. It cannot validate the number. Links in the first column lead to those tables where available.

| Hospital and year | U row | Medicare report | Retained income | Independent comparison | Repeated |
|---|---:|---:|---:|---|---|
| [Hendrick 2018](https://yieldguard.health/hospital-price-transparency/hendrick-medical-center-abilene-tx/) | 54301 | 765141 | −$219,482,353 | [Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/201911939349300921_public.xml) +$53,181,021. Texas corroborates the revenue test. | Yes |
| [Hendrick 2019](https://yieldguard.health/hospital-price-transparency/hendrick-medical-center-abilene-tx/) | 54302 | 763441 | −$284,855,805 | [Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202001969349301590_public.xml) +$67,199,254. The precise missing components remain uncertain. | Yes |
| [Holy Family Memorial 2024](https://yieldguard.health/hospital-price-transparency/holy-family-memorial-manitowoc-wi/) | 62105 | 839482 | +$2,224,170,590 | [WHA survey p. 4](https://www.whainfocenter.com/getmedia/68d268b9-e32d-4c01-82f9-6f8c9bf314f3/178_gms_2024.pdf#page=4) −$23,276,000. Removing one zero gives −$23,309,410. | Yes |
| [Froedtert Neighborhood 2022](https://yieldguard.health/hospital-price-transparency/froedtert-community-hospital-new-berlin-wi/) | 62387 | 754674 | +$517,226,704 | [Schedule R, Part I](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202331319349303188_public.xml) $19,793,273 **before expenses**. Test implies a $1,107,686 loss. | Yes |
| UPMC Pinnacle Lancaster 2019 | 48149 | 736975 | +$184,113,937 | [Pennsylvania pp. 17–18, 28](https://www.phc4.org/wp-content/uploads/historical-report-assets/fin/19/docs/fin2019report_volumeone.pdf#page=17) −34.75% total margin. [Longer tax year](https://projects.propublica.org/nonprofits/organizations/820896436) −$19,872,671. | Unverified |
| [Western Regional / City of Hope Phoenix 2023](https://yieldguard.health/hospital-price-transparency/western-regional-medical-center-goodyear-az/) | 2384 | 818621 | +$816,552,386 | [Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202422269349302102_public.xml) +$14,566,487. Removing the likely duplicate gives +$11,713,386. | Yes |
| Larkin Community 2017 | 11328 | 815450 | +$286,007,899 | [Third-party tabulation of Florida AHCA data p. 11](https://59c0ddf5-9c1d-4137-988d-a812f5b610b8.filesusr.com/ugd/a811f1_ea52df8810384902ba4c3d11a16c5975.pdf#page=11) +$2,354,564. The retained figure is 121 times as large. | Unverified |

The independent sources support four opposite signs directly, one further likely reversal at Froedtert Neighborhood, and two much smaller gains. None supplies a replacement Medicare income field to the penny. Comparisons use published accounts at their stated scopes. Tax reporting, financial statements, state surveys and cost reports can differ.

### Why Hendrick is convincing

Both IRS returns name one Schedule H facility at 1900 Pine Street, Abilene, Texas, license 000500, filer EIN 75-0827446. CMS 450229 and the returns cover September 1 through August 31. Form 990 Part I and Schedule D are two checks in the same source. The audited figures below subtract Schedule D Part XII line 1 from Part XI line 1.

| Dollars | 2018 | 2019 |
|---|---:|---:|
| Medicare patient revenue | 78,465,628 | 63,505,002 |
| Form 990 Part VIII net patient revenue | 456,156,774 | 422,561,484 |
| Texas net patient revenue | 377,661,754 | 435,389,493 |
| Medicare patient revenue after the selected charge test | 379,350,665 | 398,776,497 |
| Medicare income after the same test | 81,402,684 | 50,415,690 |
| Audited revenue minus expenses on Schedule D | 75,825,192 | 55,911,714 |

In the [2017 and 2018 CMS file years](../config/worksheet.lock.json), read RPT rows 5,276 and 4,949. In worksheet C part I, sum lines 50–89 including sublines by columns 6, 7 and 8 separately. Compare with G-2 line 18 columns 1, 2 and 3. Read the department names on worksheet A in ALPHA. The [code](../pipeline/hendrick.py) also checks the total charges and gross revenue against their component lines.

* In 2018, C lines 50–52 for operating rooms, recovery rooms and delivery/labor rooms total $199,996,340 + $81,341,317 + $19,547,380 = $300,885,037. Their inpatient portion equals the inpatient shortfall of $143,888,484. Their outpatient portion equals the outpatient shortfall of $156,996,553. The same total accounts for the full difference between C charges and G-3 gross revenue.
* In 2019, lines 50–51 come to $335,271,495 against an ancillary difference of $335,271,496. The inpatient and outpatient residuals are −$58,274,959 and +$58,274,960. The total hospital difference is $341,864,658, leaving $6,593,163 after the two-line test. This materially weakens the proposed explanation for that year.

These are case-specific tests chosen after reviewing the filings. Add each block once to gross revenue, hold contractual allowances and every other item fixed, and recompute net patient revenue and income. Billed charges alone do not establish collections. The state reports offer a separate check. In [2018](https://www.dshs.texas.gov/sites/default/files/legislative/2019-Reports/Attachment1-CharRpt-18.xlsx) see NP18-DSH (I2) N98, in [2019](https://www.dshs.texas.gov/sites/default/files/legislative/2021-Reports/Charity-Care-Report-FY2019.xls) see NP19-DSH (I2) N96. Verify FID 4410020 via REQUIRED rows 102 and 97, hospital name, Abilene, Taylor County and 540 beds. Exclude ContinueCARE. Those tabs establish the reporting year only.

### The other high-confidence discrepancies

* **Froedtert Neighborhood** covers provider 520213, separate from Holy Family. G-2 line 19 column 2, NMRC row 2,282,117, is $575,927,100. Divide by ten. Gross becomes $61,733,260 against $61,848,154 in charges. Subtract $41,940,571 of allowances and add −$585 other income. The result is $19,792,104, just $1,169 below the parent’s Schedule R Part I for entity 84-3381796. Keep expenses of $20,899,790. In the [next filing](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202401289349302165_public.xml) that entity reports $34,085,482, within $1 of Medicare including other income. [PayerPrice](https://payerprice.com/hospitals/froedtert-community-hospital-new-berlin-520213) reproduces the original series. YieldGuard’s separate CMS summary describes 2022–25 revenue falling 92%. Holding 2025 at $43,989,604, the tested 2022 baseline of $19,792,689 gives 122% growth. The precise correction and resulting loss are estimates.
* **Lancaster** closed February 28, 2019. [Hospital Finance Atlas](https://hospitalfinanceatlas.com/hospitals/pa/upmc-pinnacle-lancaster-390061/) labels by start year and displays 135.3% growth to $258.4 million over 243 days. PHC4 shows approximately $57 million versus $110 million before, flags a short year and includes specialty units. [Form 990](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202011979349302711_public.xml) lists one hospital, the former name and closure, $56,563,613 net patient revenue and an end date four months later. Substituting C charges for G-3 gross as a test gives a $16,274,728 loss. A short closing period cannot establish an annual trend.
* **Phoenix** has a [separate worksheet replay](publication.md). The 83.6% revenue decline on two CMS-based profiles contrasts with 6.7% growth in the tax filings.
* **Larkin** is 100181, January–December 2017. The Florida table deducts $322,192,074 from $385,428,925, then adds $36,326,550 in other operating revenue, subtracts $97,413,432 in expenses and adds $204,595 nonoperating income. Medicare reports $384,223,121 gross and net, no allowance. The state compilation supports a major overstatement. The original signed state filing remains outstanding. The PDF reader warns about two unrelated object pointers. The full provider line and arithmetic are checked.

## Nine unresolved records

| Hospital and fiscal end | U row / report | Income | Exact reuse | Why it stays open |
|---|---|---:|---|---|
| Penrose 2022 | 8547 / 823683 | +$51,940,703 | Yes | Negative $760.1 million expense offsets low revenue. The tax filer has nine hospitals. |
| Gateway Regional 2023 | 16008 / 823575 | −$69,582,710 | Yes | Illinois reports a calendar year. Medicare splits January–February (810786) from March–December. The annual gap needs a matching period and scope. |
| Mayo Clinic Austin 2013 | 30099 / 599997 | −$37,941,877 | Unverified | Six months versus a two-facility annual return including Albert Lea. |
| Mercy Oklahoma City 2013 | 45257 / 626806 | +$70,156,971 | Yes | $331.1 million is in other income. Total revenue agrees with the tax return within $609,000 and both show gains. |
| Bristow 2023 | 45521 / 840929 | +$165,927,409 | Unverified | Gross equals net with no allowance, but no independent account for January 1–September 7. |
| Doctors Hospital Tidwell 2019 | 55979 / 710104 | +$61,780,001 | Unverified | Gross matches charges. A separate $68.4 million expense already reduced income. |
| Texas General 2014 | 64078 / 618593 | +$312,038,550 | Unverified | Unusual profit. Gross and charges differ by only $127,128. No matched outside income figure. |
| AD Hospital East 2023 | 64176 / 820416 | −$39,183,363 | Yes | $691.6 million offset. A one-sided correction risks double counting. See [the earlier review](ad-east.md). |
| Advanced Dallas 2023 | 64362 / 828782 | −$20,179,647 | Yes | A separate provider and a 167-day period. Medicare shows −$16,516,251. The $3,663,396 gap matches the expense difference. The original vintage is needed. |

## Did a published conclusion change?

**A published ranking changes.** The [NASHP Wisconsin dashboard](https://public.tableau.com/shared/9PFY2S757?:display_count=n&:origin=viz_share_link&:embed=y&:device=desktop) shows $1,188,645,446 for five Froedtert providers. The [existing replay](investigations.md) matches all 23 system totals. Omitting Holy Family gives −$1,035,525,144, and the one-zero test gives −$1,058,834,554. Both put the group last instead of first. This is a test of a published dashboard.

**A second ranking shares the underlying error.** [Healthcare Almanac, 250 Largest, p. 74](https://halmanac.blob.core.windows.net/reports/SUM_Hospital_Profile_2024_Largest.pdf#page=74) gives Holy Family $2,330,494,373 operating revenue and $2,224,170,590 profit. Exactly 73 providers have higher reported revenue. Read all 255 pages, skip four continuation pages and keep 251 financial profiles for 250 provider IDs. Provider 340091 has two periods. Count that provider once using its higher revenue for ordering. Even the smallest individual comparison period ($433,417,252) exceeds both the state figure and the one-zero test. Holy Family falls below all 249 peers. This does not establish its true national rank or a connection to the NASHP download.

**Other publications require different tests.** [Chartis’s Wisconsin table, p. 3](https://info.chartis.com/hubfs/CCRH/Policy%20Institute%202026/Wisconsin%20Provider%20Level%20Super%20Table%202026.pdf#page=3) prints Holy Family’s 95.3% margin. The [previous check](investigations.md) found evidence consistent with exclusion from its national aggregate. A [disclosed automated brief](../site/holy-family.html#recovery) on six hospitals changes direction when Holy Family is omitted. That test uses patient-service income, a different field and group from the five-provider NASHP total.

**No demonstrated reversal in a study or signed article.** The [Employers’ Forum report](https://employersforumindiana.org/media/resources/EFI_Response_IHA_KH_Report_Full.pdf#page=2) and [Indiana Capital Chronicle coverage](https://indianacapitalchronicle.com/2026/02/03/analysis-of-hospital-associations-woes-finds-no-uniform-narrative-of-financial-distress/) compare Indiana with a national margin. Excluding Holy Family moves 43% to about 45% above the national rate in one reconstruction. The comparison survives. The rounded national figure cannot prove inclusion there or in NASHP’s $120 billion estimate.

**A study that names Hendrick used a different measure.** [Kane and colleagues, Journal of Health Care Finance](https://healthfinancejournal.com/-junland/index_php/johcf/article/view/265) include Hendrick Health System. In the [full text, Figure 4 and its notes](https://www.researchgate.net/publication/354322227_Summer_2021_Journal_of_Health_Care_Finance), HCRIS supplies gross revenue information for payer mix. The authors base financial performance on audited statements. Neither the hospital’s inclusion nor the payer-mix calculation shows that the researchers used either retained loss. The payer-mix denominator and data vintage would need separate verification.

The search through December 20, 2026 used hospital names and aliases, provider numbers, exact dollars, rounded amounts, margins, NASHP citations and hospital comparison reports. A [Texas presentation p. 11](https://tahp.org/wp-content/uploads/2023/03/NASHP-TXCCRI-March-2023_Hospital-Financial-Overview.pdf#page=11) names Hendrick but compares RAND prices with a later breakeven measure. It cannot establish use of the two losses. Searchable pages cannot rule out unindexed work, private inputs or older editions. No outreach was undertaken.

## Replay

Run the [Phase 2 checks](runbook.md#patient-origins-and-downstream-use) in a full checkout. Verify the publication and investigations parents first, then run `python -B -m pipeline.retained --verify`. The [builder](../pipeline/retained.py) checks [24 additional captures](../config/retained.lock.json), the earlier locks, local Parquet hashes, [Hendrick source cells](../pipeline/hendrick.py) and [regression tests](../tests/test_retained.py). Use [the record selector](../site/retained.html#records) for individual profile links. The compact copy includes checked extracts and source locators. Originals remain local. No source amount was overwritten.
