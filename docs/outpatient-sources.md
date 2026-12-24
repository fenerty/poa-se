# Did the missing inpatient joint replacements move outpatient?

**Hospital outpatient volume is large enough to matter.** From 2017 to 2024, the national Medicare count for inpatient group 470 fell by 450,436 discharges. In 2024, hospitals reported 317,419 outpatient hip and knee replacement services, equivalent to 70.5% of that decline. We can compare the scale of the two changes. Nobody in these public summaries can be followed from one setting to another.

## Which records answer which question?

The facility comparison uses 32 calendar-year files. The [CMS data catalog](https://data.cms.gov/data.json) identifies each CSV by series, year, and distribution. Keep the fiscal archive in the [original study replay](claims-research.md) separate.

| Warehouse table | CMS source and years | One row measures |
| --- | --- | --- |
| `warehouse.inpatient_geo` | [Inpatient hospitals by geography and service](https://data.cms.gov/provider-summary-by-type-of-service/medicare-inpatient-hospitals/medicare-inpatient-hospitals-by-geography-and-service), 2013–24 | Original Medicare Part A discharges by geography and MS-DRG |
| `warehouse.outpatient_geo` | [Outpatient hospitals by geography and service](https://data.cms.gov/provider-summary-by-type-of-service/medicare-outpatient-hospitals/medicare-outpatient-hospitals-by-geography-and-service), 2015–24 | Part B hospital outpatient services by geography and comprehensive ambulatory payment classification (C-APC), with a separate breakdown by primary HCPCS code |
| `warehouse.outpatient_provider` | [Outpatient hospitals by provider and service](https://data.cms.gov/provider-summary-by-type-of-service/medicare-outpatient-hospitals/medicare-outpatient-hospitals-by-provider-and-service), 2015–24 | A hospital's CMS Certification Number (CCN) and C-APC |

Choose national or state rows, then choose one service level. Adding levels counts the same activity twice. Use service counts for outpatient volume and discharges for inpatient volume. These units differ from unique beneficiaries, completed episodes, and paid dollars. Both series cover fee-for-service Medicare. Freestanding surgery centers and Medicare Advantage fall outside this hospital outpatient series.

## How do the numbers reconcile?

Select national rows for DRG 470 and, separately, C-APC 5115 with primary code 27130 (hip) or 27447 (knee). Dashes indicate no corresponding row for that definition. [Medicare allowed outpatient payment](https://www.cms.gov/priorities/innovation/media/document/cjr-model-faqs-py6-8#page=19) for total knees in 2018 and total hips in 2020.

| Calendar year | National 470 | Disclosed hospital 470 | Outpatient hips | Outpatient knees | National 522 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017 | 514,855 | 513,699 | — | — | — |
| 2018 | 444,483 | 443,252 | — | 61,039 | — |
| 2019 | 415,280 | 413,876 | — | 89,650 | — |
| 2020 | 205,802 | 203,480 | 60,669 | 115,927 | 11,675 |
| 2021 | 115,538 | 110,827 | 89,686 | 158,104 | 44,495 |
| 2022 | 89,181 | 84,253 | 105,904 | 193,431 | 42,854 |
| 2023 | 77,083 | 71,939 | 110,807 | 207,818 | 42,555 |
| 2024 | 64,419 | 59,121 | 112,568 | 204,851 | 42,552 |

**Suppression matters.** CMS builds [inpatient totals](https://data.cms.gov/sites/default/files/2024-06/MUP_INP_RY24_20240523_Methodology_508.pdf#page=4) before suppressing hospital groups with ten or fewer discharges. The difference grew from 1,156 to 5,298. The 2019 outpatient file contains a suppressed hip row under 5881, a [special inpatient-only billing exception](https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/clm104c04.pdf#page=159). Leave its count unknown and outside 5115.

**Geography matters.** Hospital outpatient payment rules exclude Maryland. Removing Maryland's 11,224 and 987 inpatient discharges from the respective endpoints leaves a decline of 440,199. Across the same 49 states and D.C., 317,284 outpatient services equal 72.1% of that decline. The outpatient national total exceeds those state rows by 135 services, including 47 hips and 88 knees. All 100 state-code cells have counts. The residual remains unexplained.

**Coding matters.** In October 2020, [CMS separated certain hip fracture replacements](https://www.cms.gov/files/document/covid-vax-ifc-4.pdf#page=110). Adding 522 to 470 as a sensitivity gives 106,971 inpatient discharges in 2024. This broader definition still cannot identify equivalent elective procedures. Group 470 also includes other procedures, and the outpatient codes lack its exclusion for major complications or comorbidities.

## Did payments rise?

Nationally, Medicare paid an average **$11,780.05** per group 470 discharge in 2017 and **$14,321.65** in 2024. The two outpatient procedures averaged **$10,784.32** in 2024. Weighting each code's unrounded mean by its volume gives **$11,381.09** across 381,838 inpatient discharges and outpatient services, below the 2017 figure. Including group 522 raises the blend to **$11,829.67** across 424,390 units, just above it. These nominal facility averages depend on the billing categories included. They cannot measure episode costs or savings from moving surgery.

## Can we repeat the hospital payment study?

Only the inpatient data support the original procedure-group comparison at a 100-stay hospital cutoff. The 2024 national total for 5115 includes 364,964 services. Assigning the entire group to joint replacement would add 47,545 other services. [CMS explains](https://data.cms.gov/sites/default/files/2026-06/1a3abf36-bf10-46ae-a26a-d536d145ffbc/MUP_OUT_RY25_20260624_Methodology-508.pdf#page=5) why it withholds the hospital-by-procedure breakdown and how it revised 2020 and 2021 payment fields. Preserve the file edition. A combined comparison would need hospital-level procedure counts and comparable facility payments across settings.

## What about surgery centers?

The [professional billing check](psps.md) uses 16 separate [Physician/Supplier Procedure Summary](https://data.cms.gov/summary-statistics-on-use-and-payments/physiciansupplier-procedure-summary) extracts from 2017–24. The table `warehouse.claims_psps` compares orthopedic surgeons' disclosed submissions across inpatient hospitals, hospital outpatient departments, and ambulatory surgery centers. A professional and a facility can bill for the same operation. Never add those submissions to the hospital counts.

## Which public sources could test the next assumptions?

**First, put the right population under the counts.** A smaller Original Medicare population could reduce volume even if the rate of surgery per enrollee stayed constant. Next, test whether differences in reimbursement reflect location or utilization. Finally, check whether a quality comparison survives changes in its published benchmark. These are proposed investigations.

* [Monthly enrollment](https://data.cms.gov/summary-statistics-on-beneficiary-enrollment/medicare-and-medicaid-reports/medicare-monthly-enrollment) could test whether falling fee-for-service enrollment changes national trends per beneficiary. Align Part A and Part B coverage before comparing rates.
* [Geographic variation](https://data.cms.gov/summary-statistics-on-use-and-payments/medicare-geographic-comparisons/medicare-geographic-variation-by-national-state-county) could test how state spending rankings change after price standardization. Keep beneficiary residence separate from hospital location.
* [Care Compare hospital measures](https://data.cms.gov/provider-data/topics/hospitals/measures-and-current-data-collection-periods) could test the stability of published quality comparisons. CMS flagged inaccurate national comparison values and confidence intervals for COMP-HIP-KNEE and announced it would withhold those values until its July 2027 release. Preserve each edition and reporting window, distinguish the affected benchmarks from hospital estimates, and check the [eligible population](https://data.cms.gov/provider-data/topics/hospitals/complications-deaths) before comparing it with fee-for-service volume.

**What would settle the volume study?** The [Original Medicare outpatient research file](https://resdac.org/cms-data/files/op-ffs) includes procedure codes and facility identifiers. A future approved analysis would need corresponding inpatient detail, consistent surgical eligibility, and a rule for counting episodes and related payments once. Keep restricted records outside this public warehouse.
