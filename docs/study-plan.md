# Hospital leadership and outcomes · analysis plan

Set on December 20, 2026 UTC before fitting these regressions. This is an exploratory analysis of an existing sample. The prior project already displayed pay quartiles and the share of benefits devoted to assistance, and comparisons by loss status. This document is a local design record, with no external registration.

## Sample and timing

Start with release 41ff039c56e6d39d’s 480 distinct one-listing, one-report pairs. Preserve all filing and hospital eligibility checks. Period starts and ends agree. Require positive beds, rural or urban status and a known hospital type. Exclude either side of a dated hospital transaction during the financial period, inclusive of both boundaries. The financial sample includes only short-term and critical access hospitals. Use one equally weighted observation per pair. A filing, hospital and campus can have different scopes even here.

For pay, use one cross-schedule reconciled CEO role and positive combined calendar 2024 compensation. For leadership, use the same normalized name, same positive total and same five compensation component amounts pooled across payers across distinct EINs in the full set of 563 comparable matched filings. Compare against names seen once. Remove ambiguous name repeats lacking that corroboration, zero totals and missing roles. Shared compensation reporting is a proxy for common leadership. It does not establish that one person runs each site, and no observed repeat is not proof of independent leadership.

Use published risk-adjusted 30-day heart failure readmissions and mortality as distinct hospital-level outcomes. Require a numeric score without a footnote, exact CCN, matching state, overlapping hospital period and no recorded buyer or seller event anywhere in that outcome window. Keep the two endpoints’ own dates. The multi-year windows include care predating the pay observation. This design cannot estimate the subsequent effect of an executive on patients.

## Seven primary tests

1. CEO compensation per doubling and patient-service operating margin.
2. CEO compensation per doubling and net community benefit as a share of reported expenses.
3. Operating margin per five percentage points and community benefit share. Include eligible pairs even without a matched CEO.
4. Shared leadership proxy and operating margin.
5. Shared leadership proxy and community benefit share.
6. Shared leadership proxy and heart failure readmission rate.
7. Shared leadership proxy and heart failure mortality rate.

All rate outcomes are in percentage points. Operating margin here is CMS net income from service to patients divided by positive net patient revenue. It excludes other income. Use the reported Schedule H Part I line 7k expense fraction, avoiding a ratio of dollar amounts at different organizational scopes.

## Estimation

Fit separate ordinary least squares models with an intercept, log2 staffed/reported bed count (CMS Number of Beds), rural indicator, critical access indicator and broad US Census region indicators. Drop constant indicators. Coefficients compare hospitals holding these observed characteristics fixed. Region is a coarse adjustment. Case mix, payer mix, local wages, teaching role and selection remain possible explanations.

Construct connected groups using any shared named 2023 system ID or recurring normalized CEO name, including transitive links among qualifying filings. Unlinked units stand alone. Use cluster-robust CR1 covariance with G/(G−1) × (n−1)/(n−k) and t reference with G−1 degrees of freedom. Require at least 30 clusters and, for binary comparisons, at least ten clusters represented on each side. Otherwise show descriptive counts and withhold inference. Use two-sided tests and Holm family-wise adjustment over all seven primary questions, counting unavailable tests as p=1. Use 0.05 for adjusted p. Display 95% pointwise intervals. Include unadjusted slopes for context.

## Sensitivities and secondary analyses

Repeat the models for the separate QIES-confirmed links, a stricter leadership definition matching the two payers separately, and units with a traceable preceding annual report. Also check exposure to extreme values by clipping continuous exposure and outcome values at the first and 99th percentiles. Inspect the range of coefficients after deleting one connected cluster at a time. Do not use sensitivity results to promote a finding. Secondary exploratory tests use their own Holm family. Check pay against both heart failure endpoints, pay and the shared role indicator separately against assistance as a fraction of net benefit, and any reportable related-organization pay versus none against operating margin and community benefit share. The related-pay flag measures a reporting arrangement, separately from repeated leadership.
