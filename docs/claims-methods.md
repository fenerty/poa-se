# Which Medicare discharges does each measure cover?

Austin P. Fenerty · Present on Admission: Standard Error

The three sources count different populations. Keep the CMS Certification Number (CCN), ZIP, and diagnosis code as text. Count discharges separately from people. The queries below run in DuckDB with the local claims tables attached.

## Inpatient payments in calendar 2024

The [CMS provider file](https://data.cms.gov/provider-summary-by-type-of-service/medicare-inpatient-hospitals/medicare-inpatient-hospitals-by-provider) covers Original Medicare Part A fee-for-service stays at short-term hospitals under the inpatient prospective payment system. `claims_provider` has one row per year and CCN. [Service detail](https://data.cms.gov/sites/default/files/2026-04/828defb5-c9e6-4442-8c1b-f27bc0799daf/MUP_INP_RY26_P03_V10_DY24_PrvSvc.CSV) adds the three-digit Medicare Severity Diagnosis Related Group (MS-DRG). CMS [excludes groups with ten or fewer discharges](https://data.cms.gov/sites/default/files/2024-06/MUP_INP_RY24_20240523_Methodology_508.pdf#page=3) from this breakdown. Both CSV locators count the header as row 1.

Medicare payments include its share of the base amount and adjustments such as teaching, capital and outliers. Total payments also include beneficiary deductibles, copayments and third-party coordination of benefits. Submitted covered charges are billed amounts. The [CMS dictionary](https://data.cms.gov/data-api/v1/dataset/ca9b5ef0-1386-4759-b2b6-5f9b35116786/dictionary) defines all three.

The [service rollup](../warehouse/claims_service.sql) divides the sum of each disclosed mean times its discharges by disclosed discharges. Published precision limits reconstruction. The [provider comparison](../warehouse/claims_bridge.sql) retains providers with no detail. CCN `110209` has 540 detailed discharges against 539 overall. Its coverage stays null pending review.

```sql
-- Compare the full provider denominator with disclosed services.
SELECT ccn, discharges, visible_cases, coverage, detail_status,
       avg_medicare, visible_avg_medicare, fiscal_status, starts, ends
FROM claims_finance
WHERE year = 2024 AND ccn IN ('110209', '200033', '200009')
ORDER BY ccn
```

`claims_mix` first uses each provider's full totals, then disclosed groups, then shared groups with each provider's own weights. The final stage gives both providers the same weight per shared MS-DRG, equal to its combined discharges divided by all combined shared discharges. This standardizes the disclosed mix only.

```sql
-- Each stage is an alternative comparison. The gap is right minus left.
SELECT pair, basis, left_ccn, right_ccn, left_cases, right_cases,
       round(left_payment, 2), round(right_payment, 2), round(gap, 2)
FROM claims_mix WHERE year = 2024
ORDER BY pair, stage
```

## Linking periods and geography

`claims_utilization` retains the [cost-report](../warehouse/reports.sql) file year, report ID, CCN and fiscal dates. `claims_periods` records overlaps without allocating dollars or discharges. For `claims_finance`, the [bridge](../pipeline/claims_bridge.py) requires one eligible 2024 short-term report matching provider and state. Only a unique January 1–December 31 match is aligned. Other overlapping periods supply context. Even aligned Title XVIII counts can differ in scope.

The [Hospital Service Area file](https://data.cms.gov/resources/hospital-service-area-methodology) includes applicable Medicare Advantage activity. Its 2024 rows identify CCN and residence ZIP. Asterisks leave cases, days and charges null. Never cross ZIP detail with DRG detail to infer diagnoses by ZIP.

The [geographic weights](../warehouse/claims_origins.sql) apportion 2020 tract populations by land area within Census ZIP Code Tabulation Areas. For each provider, weight 2024 county rates by mapped disclosed discharges. Unmapped cases stay outside that denominator. The [sensitivity calculation](../pipeline/claims_origins.py) varies each suppressed ZIP from one to ten hypothetical cases, keeping its county split fixed. Bounds describe area estimates under those assumptions. They cannot identify individual circumstances.

## Arizona base-payment sensitivity

The [CMS Impact file](https://www.cms.gov/medicare/medicare-fee-for-service-payment/acuteinpatientpps/downloads/fy2019-cms-1694-fr-impact.zip) supplies FY2017 MedPAR cases as of March 2018. The [FY2019 rate tables](https://www.cms.gov/medicaremedicare-fee-service-paymentacuteinpatientppsacute-inpatient-files-download/files-fy-2019-final-rule-and-correction-notice) distinguish initial and corrected editions by CCN. The [replay](../pipeline/claims_payment.py) retains all 66 Arizona providers. Nine are off the floor and three lack volume.

For 54 modeled providers, [multiply cases by TACMIV36](../warehouse/claims_payment.sql), the transfer-adjusted case mix. Multiply that exposure by `3856.27 × (1.0627 − 1.0528) + 459.41 × (1.0627^0.6848 − 1.0528^0.6848)`. The [audit reconstruction](retirement.md) distinguishes the hypothetical 1.0627 from the corrected 1.0528 and initial 1.0520. Hold other inputs fixed. These estimates model avoided base payments.

```sql
-- Compare grouper versions on the same cases. Round only after aggregation.
SELECT scenario, grouper, hospitals, cases, round(modeled_base) AS modeled_dollars,
       round(st_joseph) AS st_joseph_dollars, round(elsewhere_pct, 1) AS elsewhere_pct
FROM claims_scenarios ORDER BY grouper
```

## What if the volume came from cost reports?

The [OIG methodology](https://oig.hhs.gov/documents/audit/5837/A-01-17-00510-Complete%20Report.pdf#page=23) uses Medicare cost reports starting in federal FY2017, substitutes earlier reports for eleven hospitals and excludes closures. The original report roster and historical availability at the time of the audit remain uncertain. Our [paired sensitivity](../warehouse/claims_bridge.sql) uses the retained summary editions, one filing per modeled provider starting between October 1, 2016 and September 30, 2017. Titles, reporting periods and measures matter even when the CCN matches.

Keep the same 53 providers, v36 transfer weights and corrected rate inputs in both sums. Only six included reports cover the precise MedPAR dates. Exclude the four-month report for 030001 from **both** sums. Do not scale it to a full year. Substituting Title XVIII discharges changes the modeled increase from $11,506,216 to $11,862,325. The $356,109 difference measures sensitivity to the volume source, including its time window.

```sql
-- Keep each provider once. The remaining 54th row preserves the exclusion.
SELECT count(*) AS paired, sum(cases) AS medpar_cases,
       sum(title_xviii) AS report_cases,
       count_if(starts='2016-10-01' AND ends='2017-09-30') AS exact_periods,
       round(sum(report_base - modeled_base)) AS difference
FROM claims_volume_check
WHERE report_base IS NOT NULL
```
