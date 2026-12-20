# When one hospital changes the state margin

[National dashboard](../site/explore.html) · [Check a report](../site/proof.html?report=811195) · [Test a reversal](../site/reversals.html?case=PA-CAH-2024) · [Source register](../site/tracker.html#proof)

Pennsylvania’s 16 critical access hospitals reported a combined **$3,990,172 patient-service loss** in FY2024. Leave out one hospital and the remaining 15 show a **$916,156 surplus**. Keep that hospital and use the patient revenue and expenses in its audit schedule instead, and the group shows a **$6,339,588 loss**.

Both calculations are useful. The first measures how much the group depends on one member. The second tests a different accounting basis for the same hospitals. Neither changes the original report.

## Reproduce the Pennsylvania result

Open [Pennsylvania, critical access, FY2024](../site/reversals.html?case=PA-CAH-2024). Select **As filed**, then toggle [Endless Mountains Health Systems](../site/profile.html?ccn=391306&report=837482). Pooled patient-service margin equals 100 times total service income divided by total net patient revenue. A hospital with more net revenue carries more weight.

| Calculation | Reports | Net patient revenue | Service income | Margin |
| --- | ---: | ---: | ---: | ---: |
| As filed | 16 | $688,947,440 | −$3,990,172 | −0.58% |
| Omit report 837482 | 15 | $668,866,261 | $916,156 | +0.14% |
| Keep it using the audit comparison | 16 | $686,598,025 | −$6,339,588 | −0.92% |

The CMS reports for [2022](../site/profile.html?ccn=391306&report=785482), [2023](../site/profile.html?ccn=391306&report=817617) and [2024](../site/profile.html?ccn=391306&report=837482) each show gross patient revenue of $30,547,216 and net patient revenue of $20,081,179. The consecutive-year rule flags the later period when **both** figures recur. The 2024 expenses of $24,987,507 produce a $4,906,328 service loss. Removing it accounts for the entire swing.

The first entity column of the [2024 combining schedule, PDF page 33](https://app.fac.gov/dissemination/report/pdf/2024-12-GSAFAC-0000419694#page=33) shows patient revenue of $17,731,764 and expenses of $24,987,508. Add those figures to the other 15 reports for the third row. The [2023 schedule, PDF page 29](https://app.fac.gov/dissemination/report/pdf/2023-12-GSAFAC-0000057915#page=29) shows $20,657,451 and $24,053,531. In both years the expense is $1 above CMS. Schedule D of each [matching Form 990](../config/proof-bridges.lock.json) confirms the audited expense. Different definitions of patient revenue could account for part of the gap. The figures do not establish why the CMS amounts repeat.

## Two different sets of reports

The [national screen](national.md) checks 86,216 CMS worksheet reports in FY2011–24. The [atlas](../site/index.html) uses 61,603 eligible reports from a separate summary edition. Exact report, year, provider and period matches connect 58,019 of those to the worksheet edition. Unmatched atlas reports stay in all pooled margins. A missing link cannot supply evidence for omission.

| Question | Population | Result |
| --- | --- | --- |
| What do outside records say about newly identified exact dollar matches? | 22 focused IDs less the six found by the earlier exact checks | 16 reports across 14 Medicare provider numbers |
| Which local margins change sign under the broad omission? | 1,344 populated groups of state or DC, type and fiscal file year | 46 groups across 30 jurisdictions, with 147 flagged reports from 125 provider numbers |

Only [Eastern Maine](../site/proof.html?report=800403) appears in both the 16 reviewed reports and the 147 in reversing groups. Of the 16, eleven are atlas eligible, four have other hospital types and one lacks an exact atlas match. Two of the 16 previously triggered a different check, so the count of newly identified **exact matches** differs from the number of entirely new alerts.

## What counts as a reconciliation?

Match the dates and reporting entity first. Then compare the individual worksheet cells, the surrounding totals, the units and any exclusions. A tax return and state report can draw on the same financial statement. Count the report once, however many sources cover it. The review retains 33 distinct source files and cites the Texas outpatient data index separately. Six additional tax returns, two audit reports and an existing California extract support the state comparisons.

| Evidence | Reports | Decision |
| --- | ---: | --- |
| Direct reconciliation | 4 | An external record identifies the matched amount or one adjustment reproduces several hospital totals. |
| Two adjustments | 1 | The remaining difference is small only after an additional assumption about a separate line. |
| Corroborated | 8 | A stated figure or classification has outside support. The exact treatment remains unresolved. |
| Scope only | 3 | The records identify an entity, service or period without independently verifying the dollars in question. |

**Only Maine supports probable duplication.** In [report 800403](eastern-maine.md), removing one $1,179,340,387 inpatient amount reproduces the state’s hospital-level gross revenue exactly. Net patient revenue comes within $1 and the overall loss within $3. The resulting [Maine short-term margin](../site/reversals.html?case=ME-STH-2022) would be −19.83%. Omitting the entire hospital yields −19.40%. The state and CMS records do not show how the entry arose.

**The three Louisiana matches reflect transfers.** [Reeves Memorial](proof-public.md) reported equal revenue and expense entries in 2015, 2016 and 2017. The district’s grant expense agrees each year. Taking the transfer out of gross revenue reproduces the audited gross charges. Removing both sides lowers patient-service income and leaves overall income unchanged.

**A $2 gap can still leave the main question open.** [Braxton](../site/proof.html?report=811195) reports $7,732,793 of overall income against $408,365 on the audit basis. Removing one repeated line across both columns takes out $5,368,607. That leaves $1,955,821 unexplained. Setting aside another $1,955,819 of pharmacy revenue leaves $2. Neither external record establishes both assumptions. The [public hospital comparisons](proof-public.md) also document Citizens Memorial, where an unaudited service schedule supports an outpatient classification and a $1,736,069 gross difference remains after one omission.

**Similar totals can cover different organizations.** The [Florida comparison](proof-state.md#florida) places CMS G-3 lines 3 and 24 within $471,530 of the obligated group after eliminations, yet $41,792,470 above the hospital column. The subtotal excludes G-3 line 7. Rounded group accounts cannot establish treatment of the $24,041,628 entry. Colorado, Georgia and Minnesota also have [specific numerical support](proof-state.md). At [Madonna in Nebraska](proof-network.md), one $7,712,606 hospital-wide loss appears in three Medicare reports. The auditor qualified the opinion over the omitted foundation. The remaining Texas, Michigan and Ohio sources support scope only.

## What makes a group cross zero?

Start with every eligible short-term or critical access hospital in a group. Remove a flagged report’s service income **and** its net patient revenue once, even when several checks apply. Require a positive remaining revenue total and strictly opposite signs before and after. Zero is neither a loss nor a surplus. The US aggregates are outside the 1,344 local groups.

The focused rules omit 15 eligible reports nationwide. Two groups reverse, [Hawaii critical access in 2015](../site/reversals.html?case=HI-CAH-2015) and [Maine short-term in 2022](../site/reversals.html?case=ME-STH-2022). The ten broad rules omit 1,884 eligible reports nationwide. Of 46 reversals, **33 move from loss to surplus and 13 from surplus to loss**. Twenty-two start less than one percentage point from zero.

- **Sufficient alone** means omitting only this report crosses zero. This is possible in 40 groups. Eighteen have just one flagged report. Three have multiple individually sufficient reports.
- **Required for the broad reversal** means restoring this report to the group after all flags were omitted prevents the reversal. A report can be required even when it cannot flip the group by itself.
- **Smallest set** orders service incomes in the direction of the original balance, largest surplus first for a surplus and largest loss first for a loss. Break ties by report ID. Each prefix removes as much of the original balance as any set of that size. With positive revenue remaining, the first crossing gives the minimum count. Other sets can work. Six groups require combinations, including [California in 2016](../site/reversals.html?case=CA-STH-2016), where at least ten of twelve are needed.
- **Rule effects** repeat these tests by flag. A rule alone omits every report bearing it. Disabling a rule keeps any report flagged by another rule in the omission set. The annual movement flag is sufficient in 38 of the 46 groups and required in 33.

For a contribution that adds up across reports, let `S` and `R` be the original service income and net patient revenue, and `R_after` the retained revenue after all flagged reports leave. A removed report with service income `s` and revenue `r` contributes `100 × ((S / R) × r − s) / R_after` percentage points. These contributions sum to the full margin change before rounding. Omitting each report separately uses different denominators, so the individual changes generally do not add up.

## Why the threshold matters

Reapply the annual change rule to the same eligible, linked pairs while keeping the other nine rules fixed. Use the absolute difference in percentage points and include equality. The last two columns compare group identities with the original 30-point result.

| Annual movement | Reports omitted | Reversals | Original 46 retained | Other groups reversing |
| --- | ---: | ---: | ---: | ---: |
| 20 points | 3,397 | 57 | 42 | 15 |
| 30 points | 1,884 | 46 | 46 | 0 |
| 40 points | 1,299 | 34 | 34 | 0 |
| 50 points | 1,034 | 29 | 28 | 1 |
| 75 points | 732 | 21 | 18 | 3 |
| 100 points | 580 | 21 | 17 | 4 |
| Disabled | 411 | 16 | 13 | 3 |

Restoring hospitals with opposite-signed incomes can create a new reversal while removing another. The annual movement rule by itself reverses 40 groups across the full 1,344, including two outside the original 46. Restricting omission to reports carrying **only** that flag reverses 35. These scenarios select on financial results and can bias comparisons. A reversal measures sensitivity to the selection.

The [revision comparison](revisions.md) keeps the same matched fiscal periods on both sides and changes the source edition. Among 1,056 local groups with paired data, four reverse. None is among the 46 above. Coverage differs, so the two counts answer different questions.

## Follow a report across entities

[California in 2013](../site/reversals.html?case=CA-STH-2013), [Wisconsin in 2021](../site/reversals.html?case=WI-CAH-2021) and [Arizona in 2022](../site/reversals.html?case=AZ-STH-2022) link selected Medicare periods to filings listing nine, two and 32 facilities respectively. An organization-wide program revenue total cannot be assigned to a single provider from the listing. For St. Luke’s, California’s [2013 state extract](../config/loma.lock.json) identifies facility 106380964, row 37. The campus reported $109,809,103 of net patient revenue against $3,410,823,027 in CMS report 791813. A campus and a broader filing can both be accurately transcribed while answering different questions.

## Verify the release

The [review builder](../pipeline/proof.py) checks the case IDs, source hashes, form dates and arithmetic. The [driver calculations](../pipeline/drivers.py) check every group against the selected national screen. The [evidence tests](../tests/test_proof.py) and [driver tests](../tests/test_drivers.py) independently verify the published results. The [runbook](runbook.md#independent-evidence-and-margin-reversals) describes the original records, source registers, versioned manifest, driver CSV and offline checks. External comparisons support an interpretation of specific entries. They do not establish intent, clinical quality or any requirement to amend a Medicare report.
