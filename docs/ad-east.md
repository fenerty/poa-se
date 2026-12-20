# AD Hospital East and the Dallas comparison

**The $691,636,153 appears on both sides of AD Hospital East’s 2023 accounts.** In Medicare report 820416 (CCN 670102), worksheet G-2 line 27 records a reconciling item equal to 97.04% of the $712,766,399 gross patient total. Reported net patient revenue also equals that total. The contractual allowance cell is blank. Other expenses contain the same $691,636,153.

That explains how a 91.52% patient-service margin can coexist with a loss. Service income of $652,297,309 plus $155,481 of other income and less $691,636,153 of other expenses yields **−$39,183,363**. Subtracting the item from revenue alone would count the offset twice in bottom-line income. These entries show the amount and presentation. The underlying adjustment remains unexplained.

## Why compare Dallas?

The [Texas payment schedule for fiscal 2025](https://pfd.hhs.texas.gov/sites/default/files/documents/hospital-svcs/2025/2025-fy-hosp-urban-sda.pdf#page=1) connects Houston’s CCN 670102 with NPI 1669732178 and Advanced Dallas Hospital & Clinics’ CCN 670321 with NPI 1235711748. The [health system’s directory](https://www.adhealthcare.com/hospitals-clinics/) lists the Houston and Dallas facilities at their respective addresses. The [November 2026 inpatient rate table](https://pfd.hhs.texas.gov/sites/default/files/documents/hospital-svcs/2026/2026-11-inp-rcc.pdf#page=1) lists five addresses for Houston’s NPI. One of them, 7502 Greenville Avenue, also appears under Dallas’s own NPI.

Dallas’s rate effective date, July 18, 2023, matches the first day of Medicare report 828782. That report ends December 31, a span of 167 days. G-2 line 27 carries the same label and $164,896,228 of $166,089,130 gross patient revenue. Dallas falls outside the full-year screen. The common label and network make this a relevant check on reporting practices. The rate table cannot date a campus transfer or establish that any revenue was counted in both reports.

## What Texas reports separately

The [2023 financial workbook](https://www.dshs.texas.gov/sites/default/files/chs/hosp/Charity-Care-2023.xlsx) and [utilization workbook](https://www.dshs.texas.gov/sites/default/files/chs/hosp/2023UtilizationReport.xlsx) provide a separate reporting channel. The state survey requests financial and utilization values for the same period. It gives preference to the hospital’s completed fiscal year. The published extracts omit exact period boundaries. The [survey instructions](https://www.dshs.texas.gov/sites/default/files/chs/hosp/Forms/AHA23.pdf#page=3) define the hospital by state licensure or registration, gross amounts by established charges and net revenue by expected realizable amounts.

| Texas survey row | Gross inpatient | Gross outpatient | Total gross | Net patient revenue | Days open | Staffed beds | Admissions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AD Hospital East · Houston | $197,237,981 | $326,212,977 | $523,450,958 | $123,899,416 | 365 | 34 | 1,899 |
| Advanced Dallas · Dallas | $41,629,184 | $58,580,887 | $100,210,071 | $21,776,580 | 365 | 28 | 787 |

Both survey rows show substantial outpatient charges and a difference between gross and net revenue. The rows lack CCNs. We linked them manually by name and city using the state payment schedule and hospital directory. The Dallas survey spans far more days than its Medicare filing. A precise reconciliation would require the reporting entities, dates and an explanation of the ledger adjustments. Keep the reports separate and preserve the published CMS numbers.

## Offline evidence

Run `python -B pipeline/texas_survey.py` from the project root. The [source register](../config/ad-east.json) records SHA-256, byte counts, retrieval timestamps and cell locations for both workbooks. The checker verifies identities, literal values and gross sums. To restore missing files use the [state’s index](https://www.dshs.texas.gov/center-health-statistics/center-health-statistics-hospital-data-collection-reporting/texas-hospital-reports-online) or the registered URLs and verify the hashes before accepting a copy.

Financial rows 372 and 192 correspond to utilization rows 374 and 194. In these utilization records the city sits in C despite a City header in D. The Dallas ownership fields conflict across extracts, with NP in financial C192 and FORPROFIT in utilization E194. The checker preserves the discrepancy and returns no ownership classification. No automated join, period substitution or adjustment to the Medicare atlas follows from this comparison.
