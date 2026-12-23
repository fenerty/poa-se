# Would a hospital volume study support a $70.5 million savings target?

Austin P. Fenerty · Present on Admission: Standard Error

**Start with the joint replacement study.** Its published Medicare payment comparison holds up. The size of its hypothetical savings depends on what gets equal weight. Counting each hospital equally reproduces **$70.5 million**. Counting each discharge equally gives **$57.2 million** for the same hospitals and stays. Neither calculation establishes what Medicare would save by redirecting patients.

[Replay the paper alongside the SQL](../site/paired.html?demo=medicare) or [inspect the model](../warehouse/inpatient_research.sql).

## Which studies are worth rebuilding?

| Priority | Decision and published target | Evidence of reach | What can be checked |
| --- | --- | --- | --- |
| 1 | [Courtney et al., *Journal of Arthroplasty* (2018)](https://doi.org/10.1016/j.arth.2017.07.040). Would sending joint replacements to higher-volume hospitals reduce Medicare spending? | [OpenAlex, 64 citations, top 10%](https://openalex.org/W2741443084) | Reproduce the two payment means in Table 2 and the national illustration on page 3. Change the weighting, threshold, and file edition separately. |
| 2 | [Bai and Anderson, *Health Affairs* (2015)](https://doi.org/10.1377/hlthaff.2014.1414). Which hospitals charge the most relative to allowable cost? | [OpenAlex, 192 citations, top 1%](https://openalex.org/W2268658643) | Test which worksheet columns and reporting periods support the published rankings. Two source checks below leave the national replication open. |
| 3 | [Park, Kim, and Werner, *Journal of General Internal Medicine* (2015)](https://doi.org/10.1007/s11606-015-3352-0). How much do hospital charges vary for common conditions? | [OpenAlex, 26 citations, top 10%](https://openalex.org/W1997783575) | Verify the starting population. Obtain the published group definitions and historical covariates before attempting the Table 1 median. |

The counts and rank bands above come from indexed snapshots of the individual OpenAlex work records reviewed on December 22, 2026. Counts change with indexing. They measure scholarly citation. Readership and study quality require separate evidence. The order reflects what can be tested with independently traceable source records.

## 1. Does the average hospital represent the average stay?

### Reproduce the paper

The [authors’ manuscript, pages 2–4](https://www.nickfrischmd.com/pdf/improving-value-in-total-hip-and-knee-arthroplasty.pdf#page=2) links a 2014 CMS inpatient charge file to Hospital Compare. The financial comparison uses MS-DRG 470, a group covering major lower-extremity joint replacement or reattachment without a major complication or comorbidity. Keep the unit as a disclosed inpatient discharge. The file cannot enumerate every joint replacement, identify individual patients, or measure all care after discharge.

1. Open the [CMS FY2014 inpatient ZIP](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2014_csv.zip), identified as `legacy-service-2014` in the [fiscal source register](../config/claims-legacy.lock.json). In `Medicare_Provider_Charge_Inpatient_DRGALL_FY2014.csv`, retain the first three digits of `DRG Definition` equal to `470`. Preserve the six-digit `Provider Id` and original CSV record number, counting the header as row one.
2. Verify one row per provider. The file yields **2,702 hospitals and 458,259 discharges**, matching the study’s final provider count and volume. The smallest disclosed group has 11 discharges. [CMS explains its suppression rule and the earlier top-100 restriction](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_outpatient_faq.pdf). An absent group could represent undisclosed activity.
3. Use [Table 2’s explicit cutoff](https://www.nickfrischmd.com/pdf/improving-value-in-total-hip-and-knee-arthroplasty.pdf#page=4). Assign hospitals with 100 or fewer disclosed stays to the lower-volume group. Take the simple mean of `Average Medicare Payments` in each group. Keep `Average Total Payments` and `Average Covered Charges` separate.

| FY2014, same hospitals throughout | Lower volume | Higher volume |
| --- | ---: | ---: |
| Hospitals | 1,263 | 1,439 |
| Discharges | 60,895 | 397,364 |
| Medicare payment per discharge, equal weight per hospital | $13,289.37 | $12,131.38 |
| Medicare payment per discharge, equal weight per discharge | $13,025.96 | $12,086.84 |

The first pair of payment means rounds to the published $13,289 and $12,131. The two groups have very different sizes. A hospital with 11 disclosed discharges has the same influence as one with 100 in the lower-volume hospital average.

### Change one choice at a time

**Weighting.** For a typical hospital, average the hospital means. For a typical disclosed discharge, divide the sum of each hospital’s mean times its discharges by the group’s total discharges. Apply the same rule to both groups. The [paper’s hypothetical calculation on page 3](https://www.nickfrischmd.com/pdf/improving-value-in-total-hip-and-knee-arthroplasty.pdf#page=3) multiplies a whole-dollar gap by the lower-volume case count.

| Method | Gap per discharge rounded first | Gap × 60,895 | Round only the final product to cents |
| --- | ---: | ---: | ---: |
| Equal hospital weights | $1,158 | $70,516,410 | $70,516,037.27 |
| Discharge weights | $939 | $57,180,405 | $57,187,864.88 |

Under the paper’s rounding convention, the illustration falls by **$13,336,005**. The payment difference still points in the same direction. For a budget question, weighting by discharge connects the comparison to the units being multiplied. The alternative still assumes that one group’s average payment could apply to the other group’s patients.

**Threshold.** The [abstract](https://www.sciencedirect.com/science/article/pii/S0883540317306770), Methods, and Table 1 describe fewer than 100 cases. Tables 2 and 3 include 100. Exactly 11 hospitals report 100 discharges each. A strict cutoff gives 1,252 hospitals and 59,795 discharges in the lower group. Including the boundary reproduces both published counts and the payment means. Separately, 60,895 divided by 458,259 is **13.29%**. The article prints 12%. This discrepancy does not change the dollar calculation, which uses the stated count.

**Edition.** [CMS documents the April 2023 switch from fiscal to calendar years on page 6](https://data.cms.gov/sites/default/files/2024-06/MUP_INP_RY24_20240523_Methodology_508.pdf#page=6). The [calendar 2014 service file](https://data.cms.gov/data-api/v1/dataset/635d7ccd-3dd7-4f1d-a82f-4bba7fe97509/data-viewer) covers January through December. The original federal fiscal year ran from October 2013 through September 2014. Repeating the Table 2 cutoff on calendar 2014 gives 2,703 hospitals and 455,382 stays, including 1,260 lower-volume hospitals and 59,816 lower-volume stays. Equal hospital weights give $13,194.02 versus $12,097.69.

Of 2,679 provider numbers present in both editions, 60 switch sides of the cutoff. For example, CCN `010016` has 101 discharges on fiscal record 132,403 and 99 on calendar record 572. Another 23 numbers appear only in the fiscal file, and 24 only in the calendar file. Release revisions could also contribute to the differences. Keep the two versions separate.

### Can the direction change?

Select **Each discharge**, then open **Test the cutoff, dates, financial match, and rounding**. Limit the sample to exact report dates. The FY2014 cohort shrinks from 2,702 hospitals to 428. A match requires the same provider, state, and dates and a single eligible short-term hospital report. The calendar file has 1,061 such matches. Keep these overlapping editions separate.

With the fiscal matches and the paper’s cutoff, the discharge-weighted illustration is **+$4,597,658**. Try **225** stays instead. The 308 lower-volume hospitals account for 27,887 stays averaging $12,179.08, and the 120 higher-volume hospitals account for 51,273 stays averaging $12,294.86. The unrounded means give a gap of about −$115.79. Multiplying the whole-dollar gap of −$116 by 27,887 gives **−$3,234,892**.

I picked 225 to illustrate a reversal within this small subset. Across all 2,702 hospitals, the discharge-weighted difference stays positive throughout the tested range of 25 to 250. Matching dates changes which hospitals we compare. The accompanying all-payer service margins divide total service income by total net patient revenue in each group. They cover all patient services and cannot establish profitability for these operations.

### What remains untested

The agreement covers the final cohort counts, Medicare payment means, and arithmetic. A count match cannot verify every Hospital Compare linkage. Reproducing the outcome models requires the study’s historical quality extracts, demographic inputs, geographic definitions, and exclusion decisions. The [authors discuss coding, selection, and limits of risk adjustment on page 5](https://www.nickfrischmd.com/pdf/improving-value-in-total-hip-and-knee-arthroplasty.pdf#page=5). These summaries cannot establish the clinical effects, transfer capacity, or reimbursement consequences of moving a patient.

## 2. Which column goes on top?

The [Bai and Anderson study](https://www.healthaffairs.org/doi/abs/10.1377/hlthaff.2014.1414) reports a nationwide mean charge-to-cost ratio of 3.4 and a mean of 10.1 among the leading 50 hospitals. [Appendix A](https://www.murphy.senate.gov/imo/media/doc/50%20Hospitals%20with%20Highest%20Markups.pdf#page=1) lists North Okaloosa and Bayonne first, each at 12.6. A reader following the worksheet references faces two distinct replication questions.

**Direction of the ratio.** The [article’s methods, reproduced on page 923](https://dev-search.txcourts.gov/SearchMedia.aspx?DT=BRIEFS&MediaID=fb8a4baa-8cb1-438a-b62b-3e16e7ac8c74&MediaVersionID=2b7d4a0a-7d13-4480-bd28-ff5bc9f636b2&coa=cossup#page=33), assign charges to column 5 and costs to column 8. The [October 2012 CMS form, Worksheet C, Part I, pages 40-563–564](https://www.cms.gov/regulations-and-guidance/guidance/transmittals/downloads/r5p240f.pdf#page=61), assigns costs to column 5 and combined charges to column 8. Use line 202 and retain both cells. A literal reading of the column references gives the reciprocal of the stated measure.

**Which 2012?** The methods describe fiscal periods beginning May 1, 2012, through April 30, 2013. Compare two North Okaloosa filings for CCN `100122` from the [locked CMS worksheet archives](../config/worksheet.lock.json). Both use `C000001`, line `20200`, and the numeric member’s one-based data rows.

| Archive and report | Period start | Cost, column 5 | Charges, column 8 | Charges ÷ cost |
| --- | --- | ---: | ---: | ---: |
| [2012](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2012.ZIP) · 799952 | April 1, 2012 | $65,151,336 · row 17,610,287 | $822,484,268 · row 17,610,290 | 12.6242 |
| [2013](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2013.ZIP) · 770822 | April 1, 2013 | $66,493,860 · row 10,013,045 | $918,079,692 · row 10,013,048 | 13.8070 |

The first filing gives 12.6 using the form labels and 0.0792 using the printed column references. Its start date falls outside the stated window. The second filing falls inside. Both records were processed after publication. This supports a possible transposition in the written method and leaves the study’s source vintage unresolved. It does not establish which cells the authors used or invalidate their ranking.

**Next check.** Locate a period-appropriate HCRIS archive, reconstruct the starting cohort, account for the 49 reported exclusions below 0.2, and reconcile the 4,483 remaining hospitals before comparing all 50 ranks. Track ties using unrounded values. Keep a literal date-window run alongside a file-year run. The detailed Worksheet C cells require a dedicated extraction from the archives. The existing income-statement projection alone cannot supply them.

**A separate claims comparison.** The two Appendix A leaders also appear in the FY2014 DRG 470 cohort. North Okaloosa has higher average charges but lower average Medicare payments than Bayonne. This illustrates why a charge ranking is insufficient for a Medicare budget decision.

| FY2014 DRG 470 | CMS CSV record | Stays | Mean covered charges | Mean Medicare payment |
| --- | ---: | ---: | ---: | ---: |
| North Okaloosa · `100122` | 132,912 | 17 | $188,738 | $10,983 |
| Bayonne · `310025` | 133,899 | 18 | $170,367 | $14,052 |

These are two small groups from a later year. The paper studied hospital-wide markups. Its authors explicitly distinguish public payment rules from exposure to list prices. The comparison says nothing about what an uninsured person actually paid.

## 3. Can the hospital sample explain a charge difference?

[Park, Kim, and Werner’s Table 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC4617932/) reports a median of **$29,551** across hospitals for six conditions combined. The [FY2011 CMS ZIP](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2011_csv.zip) contains 163,065 disclosed hospital–DRG rows and 3,337 provider numbers, matching the starting count. This edition publishes only the top 100 DRGs. Its minimum observed count is 11.

First recover the exact code sets in supplemental Table 1. Reproduce the 43 hospitals excluded for missing all six conditions, leaving 3,294. Rebuild each hospital’s mean charge with its own discharge weights. The authors excluded a further 423 hospitals for incomplete covariates. Recreate that 2,871-hospital roster before comparing medians. A national median over every available row answers a different question.

The historical County Health Rankings measures, market definitions, and complete-case roster remain unresolved. After reproducing the sample, hold hospitals fixed and compare hospital-specific weights with a common mix on shared groups. Document coverage lost to that restriction. This could test how much charge variation reflects the observed mix. It cannot establish why hospitals set their charges.

## Reuse the evidence

The [calendar source register](../config/inpatient-history.lock.json) and the [2024 provider](../config/claims-provider.lock.json) and [service](../config/claims-service.lock.json) receipts cover both products for 2013–2024. The [fiscal register](../config/claims-legacy.lock.json) preserves earlier releases separately. The [hospital cost report summaries](../config/cms.lock.json) span file years 2011–2024.

For each replication, save the publication and target cell, file hash and member, period basis, provider and group identifiers, row locators, inclusion decision, weighting rule, and rounding rule. Reconcile hospitals, discharges, and dollars before and after joins. Use provider totals to assess detail coverage. Never spread undisclosed stays among diagnosis groups or sum provider totals after joining to multiple service rows. The [Medicare briefing](../site/claims.html) shows how these checks work on public aggregates.
