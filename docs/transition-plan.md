# First observed shared CEO disclosure · design record

Written December 20, 2026 UTC before estimating changes. This is an exploratory extension of the 2024 study. Its cross-sectional relationships are already known. This record has no external registration.

## Timing and membership

Backfill all available tax years 2009–2024 in the selected NCCS electronic series. A year labels calendar-year compensation. Retain filing fiscal dates and cost reports separately. Earlier schema limitations are visible in the annual coverage audit. Use only consistently titled Part VII and Schedule J cohorts from 2012 forward for the core comparisons. Account for unresolved versions, missing filings and changing electronic coverage. An unobserved peer is not evidence of independent leadership.

Define a first observed switch at year T when the same EIN moves from a reconciled, positive, single-observation CEO name in T−1 to a matching name, positive pay and five pooled compensation components on a distinct EIN in T. Require consecutive eligible, non-group, full periods and no earlier observed shared role. Do not bridge missing years, recode unmatched roles as unshared or count subsequent switches. Report the same-name and changed-name subsets separately. Repeat the main analysis requiring sharing in T+1, and separately requiring a different name label at T with a sharing peer already observed as a matched filer in T−1. These are reporting transitions. Neither leadership appointments nor their dates can be inferred from them.

## Outcomes

- Keep the calendar year T out of primary comparisons. For an annual filer, choose the last full fiscal year ending before January 1 of T and the first full year beginning after December 31 of T. Limit the time from each boundary to the selected reporting window to less than one year. Preserve fiscal date adjacency. Use consistent EIN, one listed facility and the same CMS reporting site for hospital estimates. Do not cross a known ownership event or stitch different provider numbers.
- Primary endpoints are the change in CMS patient-service operating margin, reported Schedule H net community benefit as a share of expenses, and published risk-standardized 30-day heart failure readmission and mortality rates. Express changes in percentage points. Use the same schedule reconciliation rules as the local 2024 comparison for both benefit observations. Financial results use one hospital or one filing at a time. Show a separate expanded benefit comparison at EIN scope, independent of a hospital link, to illustrate how linkage selects observations.
- Use the nearest numeric, unflagged CMS clinical periods fully before and fully after the switch calendar year, with no more than 24 months between each boundary and T. Match CCN, state and measure population. Exclude provider transactions across the span. Keep period dates and pandemic limitations visible. Do not substitute an overlapping window or a different endpoint if no qualifying pair exists.
- Display observed paired means before and after and the mean change. Count eligible events separately for every measure. The linked hospital cohort uses a stable site across T−1 and T. For clinical endpoints require the same site in the relevant full financial observations on both sides when available, never transfer results between different CCNs. Keep the expanded benefit sample separate from provider results.

## Comparison and uncertainty

For each linked switch, compare changes against up to three hospitals with a name seen once in both T−1 and T, no prior shared observation or observed sharing during the outcome horizon, the same event year, provider type and rural status, positive baseline beds within a factor of two, and the same endpoint dates. Prefer closest log bed count, break ties by provider number, and exclude the same EIN, CCN or known 2023 system. Match with replacement. Average controls within event, then weight events equally. Keep raw paired results separate from the subset with peers.

Group matched contrasts connected by reused hospitals, executive labels or known systems. Require at least ten connected groups and at least ten matched events before reporting a cluster-robust t interval or p-value. Use the mean matched difference in changes, an intercept-only cluster sandwich with finite group correction and G−1 degrees of freedom. Use two-sided Holm correction across the four planned hospital endpoints at 0.05. Count untestable endpoints as p=1 for adjustment. Avoid claims of significance from descriptive or sensitivity views. Small samples, changed reporting coverage, possible spillovers, hospital mix and absent appointment dates preclude causal attribution. The design does not establish parallel trends.

## Evidence and release

Keep original source editions, role decision reasons, fiscal locators, eligibility and event status, and date-specific exclusions. Retain selected report, return and clinical record locators in local exports. Annual coverage and drill-down views must withhold unobserved results. Keep the earlier cross-sectional release available separately.
