# Whose community does a hospital serve?

[Danville and six comparisons](../site/origins.html) · [National estimates](../site/origins.html#model) · [Source ledger](../site/tracker.html#origins)

## The Geisinger example

The 2024 Medicare file lists **593 ZIP rows** for Geisinger Medical Center, CCN 390006. Of those, 143 disclose 14,036 discharges. Another 450 hide the count. The main calculation can map the equivalent of 13,952 of the 14,036 visible discharges to counties with all three measures. That 99.4% coverage is conditional on visibility. Counts are discharges, so repeat visits can enter more than once.

| Area indicator | Montour County | Estimated patient origins | Change in percentage points |
| --- | ---: | ---: | ---: |
| Poverty | 9.80% | 13.24% | +3.44 |
| Uninsured under 65 | 5.70% | 8.33% | +2.63 |
| Unemployment | 3.00% | 4.04% | +1.04 |

Northumberland (32.2%) and Columbia (19.2%) account for over half the mapped discharges. Montour contributes an estimated 6.6%. The indicators describe areas. Applying an area uninsured rate to insured Medicare patients as if it were their personal status would be an ecological error.

Geisinger’s [2024 needs assessment, page 18](https://www.geisinger.org/-/media/onegeisinger/pdfs/ghs/about-geisinger/chna/2024/gmc-gsach-2024-chna---central-region-final-report.pdf?hash=AD2E520EE148FFF1EBDBF15DBDCD57CA&sc_lang=en#page=18) describes a 173-ZIP area using earlier discharge origins across multiple facilities. This is a useful check on the choice of geography. The year, facilities, payer coverage and selection threshold differ. We did not use its counts to calibrate our estimates. The assessment is a manually reviewed reference, checked December 20, 2026.

The 2024 [Schedule H](https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/202543219349319044_public.xml) lists Geisinger Medical Center and Geisinger Encompass Health LLC. Its $131,575,243 of net benefit represents 7.50% of filing expenses. Financial assistance of $10,746,671 is a component. We do not distribute the total to ZIPs, registrations or individual CCNs. The Danville report runs July 2024 through June 2025, the filing January through December 2024. Both scope and dates prevent inclusion as a single-hospital observation. Geisinger St. Luke’s has its own one-to-one match. The seven examples are selected provider records, not a system total.

### Two addresses suggest a gap that nearly disappears

Compare [Danville](../site/origins.html?ccn=390006#geisinger) with [Wyoming Valley](../site/origins.html?ccn=390270#geisinger). The second hospital has 10,627 visible discharges and 313 suppressed ZIP counts. An estimated 84.8% of mapped discharges came from Luzerne County, compared with 6.6% from Montour for Danville. The two hospitals draw on different areas, yet their estimates converge.

| Poverty rate by area | Danville | Wyoming Valley | Absolute gap, pp |
| --- | ---: | ---: | ---: |
| Hospital county | 9.80% | 13.40% | 3.60 |
| Published discharges | 13.24% | 13.23% | 0.01 |
| Inpatient days | 13.24% | 13.23% | 0.02 |
| Dominant county | 13.19% | 13.24% | 0.05 |
| Single-county ZIPs | 13.45% | 13.31% | 0.15 |
| One hypothetical case per suppressed ZIP | 13.20% | 13.20% | <0.01 |
| Ten hypothetical cases per suppressed ZIP | 12.94% | 12.95% | 0.02 |

Compute absolute differences before rounding. The direction changes across methods, so the tiny gap cannot reliably rank these communities. This is a descriptive comparison of two selected providers, with no assumptions about where benefit dollars went.

## Geography and checks

The [lock](../config/origins.lock.json) records each URL, capture date, edition and digest. The 2024 [CMS Hospital Service Area file](https://data.cms.gov/provider-summary-by-type-of-service/medicare-inpatient-hospitals/hospital-service-area) summarizes Medicare inpatient activity. [CMS methodology](https://data.cms.gov/resources/hospital-service-area-methodology) describes fee-for-service and applicable Medicare Advantage data. It does not cover the full patient population. We preserve ZIP and provider identifiers as text. The CSV ends with a DOS end-of-file byte. Remove only that documented byte, enforce all five headers and check suppression across counts, days and charges. Of 1,156,701 provider-ZIP rows, 146,995 have disclosed counts. Hidden rows cannot be counted as zero. The smallest disclosed count is 11.

Use [2020 Census relationships](https://www.census.gov/geographies/reference-files/time-series/geo/relationship-files.2020.html) and [tract populations](https://www2.census.gov/geo/docs/reference/cenpop2020/tract/CenPop2020_Mean_TR.txt). ZIP Code Tabulation Areas (ZCTAs) are Census approximations of postal geography. For each tract, multiply its population by the fraction of tract land inside a ZCTA. Sum by county within the ZCTA, then normalize across counties. This assumes uniform density within each tract. A five-digit match can be imperfect. We exclude unmapped ZIPs, missing populations and shares without matching 2024 county measures. This also avoids forcing incompatible county vintages together. The 2024 [cartographic boundaries](https://www.census.gov/geographies/mapping-files/2024/geo/carto-boundary-file.html) draw the 67 Pennsylvania counties. Mapped residents from other states still count in the denominator.

For each provider, weight each visible ZIP’s discharges by those county shares. Divide each county’s estimated count by the total mapped mass. Average [the prior study’s county indicators](community.md) with those weights. At each join reconcile input counts and ensure no weights exceed the input total. The analysis does not allocate a dollar of benefits using those weights.

**Robustness.** Danville poverty is 13.24% using patient days and 13.19% using the dominant county in each ZIP. Limiting the comparison to ZIPs inside a single county retains only 49.8% of the visible discharges and gives 13.45%. Assigning one or ten hypothetical discharges to each suppressed cell gives 13.20% or 12.94%. These scenarios test omissions. They cannot recover missing volumes or give worst-case bounds. No individual is identified.

## National comparison

Reproduce all three original coefficients and their cluster-robust intervals on 451 of 478 eligible hospitals with matched counties. An origin estimate requires visible discharge counts and at least 90% of that visible mass mapped to counties with complete measurements. This exploratory coverage threshold retains 444 hospitals. One CCN is absent, five have no visible cases, and one is below 90%. Compare the two geographic definitions on exactly those same 444 observations.

| Exposure | Original 451 | County on 444 | Patient origins on 444 | Paired difference and 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Poverty +5 pp | +0.080 | +0.006 | −0.084 | −0.091 [−0.304, +0.123] |
| Uninsured under 65 +5 pp | −0.370 | −0.399 | −0.597 | −0.198 [−0.456, +0.060] |
| Unemployment +1 pp | −0.006 | −0.055 | −0.062 | −0.007 [−0.085, +0.072] |

Outcomes are percentage points of expense share reported as net community benefit. The first change isolates sample selection. The second isolates geographic weighting. Each hospital gets one observation in ordinary least squares. Discharges weight geography within hospitals only. The outcome, rural designation, critical access flag, log base two of beds and region controls stay fixed. Group connected systems, leadership clusters and hospital counties in both models (188 clusters). Use the difference between the two cluster influence vectors for the paired CR1 standard error, with a t reference distribution on clusters minus one degrees of freedom. Intervals condition on the chosen geography. They do not propagate estimation error in ZIP allocation, Census rates or suppressed cells. Overlapping service areas can induce dependence beyond those clusters.

The model selector tests days, dominant/geographically unambiguous ZIPs, two suppression scenarios, state clustering, exact calendar periods and alternative coverage thresholds. One calendar-only contrast for unemployment has a nominal interval excluding zero (difference +0.105 pp, 219 hospitals). Its adjusted p-value of 0.040 across the three calendar-only comparisons becomes 0.403 across all 30 exploratory contrasts. None clears 0.05 in that broader family. This does not establish absence of a relationship.

## Replay

[Builder](../pipeline/origins.py) · [Independent tests](../tests/test_origins.py) · [Runbook](runbook.md)

The public CSV reports one original hospital observation per row. Preserve identifiers as strings. The web release includes county shares for the selected examples and paired estimates. It avoids serving the national ZIP rows. [PHC4](phc4.md) and [340B](340b.md) illustrate additional boundaries. Neither enters the national regression.
