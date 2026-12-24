# Would a hospital volume study support a $70.5 million savings target?

Austin P. Fenerty · Present on Admission: Standard Error

**Start with the joint replacement study.** Its published Medicare payment comparison holds up. The size of its hypothetical savings depends on what gets equal weight. Counting each hospital equally reproduces **$70.5 million**. Counting each discharge equally gives **$57.2 million** for the same hospitals and stays. Neither calculation establishes what Medicare would save by redirecting patients.

[Replay the paper alongside the SQL](../site/paired.html?demo=medicare&v=stories1), [compare all years](../site/paired.html?demo=years&v=stories1), or [inspect the model](../warehouse/inpatient_research.sql).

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

**I picked 225 after seeing the result.** The useful finding is how easily a change in the hospital mix can change the answer. For the paper’s payment question, keep all 2,702 hospitals and reproduce Table 2 at 100. In the [replay](../site/paired.html?demo=medicare&v=stories1), open **Test the cutoff, dates, financial match, and rounding**, start with **428 hospitals at 100**, then **Explore 225 stays**. Both examples weight discharges equally. A positive gap means Medicare paid more per stay at lower-volume hospitals.

**Why 100?** [Courtney and colleagues, page 3](https://www.nickfrischmd.com/pdf/improving-value-in-total-hip-and-knee-arthroplasty.pdf#page=3) describe using their plot of average Medicare payments against hospital volume to choose 100. That makes it a useful replication target. The data here do not establish a clinical threshold. A [separate study of length of stay](https://pmc.ncbi.nlm.nih.gov/articles/PMC3138906/) used 225 or more hip replacements for its highest volume quartile and a different threshold for knees. That definition cannot validate a split above 225 combined Medicare DRG 470 stays. The 75th percentile of hospital volume in our full FY2014 sample is 222. At 222 the gap is +$448.64 nationally and −$106.29 among the fiscal matches. Checking this nearby cutoff after inspecting the results is still exploratory.

**Why 428?** Asking how a hospital’s payments relate to its finances during the same period gives us a reason to require October 1, 2013, through September 30, 2014. The [warehouse match](../warehouse/inpatient_research.sql) requires one eligible short-term hospital report with the same provider, state, start date, and end date. Annual cost reports follow the hospital’s own reporting calendar. Of 2,702 hospitals, 2,219 had an eligible overlapping report with different dates and 55 had no eligible overlap. Count each provider once when checking overlaps. The remaining 428 cover 79,160 of 458,259 stays and 37 states. This rule excludes about 83% of stays for a reason unrelated to measuring the national payment gap. The accompanying all-payer service margin divides combined service income by combined net patient revenue. It cannot establish profitability for one procedure.

| Comparison, lower minus higher volume | At 100 | At 225 |
| --- | ---: | ---: |
| All 2,702 FY hospitals, equal weight per stay | +$939.12 | +$456.10 |
| 428 FY matches, equal weight per stay | +$494.50 | −$115.79 |
| 1,061 CY matches, equal weight per stay | +$961.63 | +$511.47 |

Giving each of the 428 hospitals one vote at 225 also leaves a positive gap of **+$250.93**. CY2014 overlaps FY2014 and uses a different set of financial matches. That overlap limits its use to a sensitivity check.

#### Who changed groups?

| FY hospital volume | Matched hospitals | Disclosed stays | Mean payment per stay |
| --- | ---: | ---: | ---: |
| 100 or fewer | 190 | 9,307 | $12,690.43 |
| 101–225 | 118 | 18,580 | $11,922.93 |
| Above 225 | 120 | 51,273 | $12,294.86 |

No matched hospital had exactly 225 stays. The middle group has the lowest payment. At 100 it pulls down the higher-volume mean. At 225 it pulls down the lower-volume mean. The lower mean falls to $12,179.08, and the higher mean rises from $12,195.93 to $12,294.86. Compute gaps before rounding the means. The first gap is $494.4971 before rounding, so its nearest whole dollar is $494. Following the paper’s multiplication changes +$494 × 9,307 = **+$4,597,658** to −$116 × 27,887 = **−$3,234,892**. No individual payment changed.

#### How much of this depends on where care occurred?

1. At 225, keep all 428 matches. The gap is **−$115.79**. Removing one hospital at a time gives gaps from −$152.22 to −$29.53. No single hospital explains the sign.
2. Keep only the 29 states with at least one hospital in each group. This drops 1,842 lower-volume stays and leaves 26,045 lower-volume and 51,273 higher-volume stays. The gap using these groups’ actual state shares is **−$86.67**.
3. Keep those same 77,318 stays. Calculate each state’s lower minus higher gap. Average the gaps using the state’s share of combined stays. With identical state shares on both sides, the gap is **+$108.07**. In 19 of 29 states, lower-volume hospitals received more per stay.

In the 29 shared states, Massachusetts accounted for 2,065 of 26,045 lower-volume stays (7.9%) and 7,942 of 51,273 higher-volume stays (15.5%). Its respective means were $14,664 and $15,460. Both exceed their group averages. Keeping the state and changing the weights lets us examine its influence. Differences in patient mix, geography within states, and payment policies can still affect the comparison. This calculation cannot identify what would happen to a patient who changed hospitals.

Select either state comparison in datavibes to [inspect its SQL](../site/state-mix.js). For a per-state audit, replace the final SELECT after the shared_states definition with the following query.

```sql
SELECT state, low_n, high_n, low_usd / low_n AS low_mean,
       high_usd / high_n AS high_mean, gap,
       1.0 * state_n / SUM(state_n) OVER () AS shared_weight
FROM shared_states
ORDER BY shared_weight DESC
```

#### What holds across the full slider?

Across all 226 integers from 25 through 250, the FY discharge-weighted gap stays positive nationally. Among exact matches it turns negative at **166–172 and 206–250** (52 cutoffs). Limiting to states with both groups leaves 45 negative gaps (206–250). Equalizing their state mix leaves two (249–250). The shared states can change as the slider moves. Adjacent settings reuse almost all the same observations, so these counts do not measure probability or statistical significance. The annual check below returns to the full reporting population and holds the cutoff at 100 for every edition.

### Does the payment gap hold up over time?

**The FY2014 payment finding survives the state adjustment. Its size changes substantially in later years.** Open [Across years](../site/paired.html?demo=years&v=stories1). The initial comparison gives each discharge equal weight. Select **Each hospital** for the paper’s weighting. Click a figure to run the annual SQL in datavibes. Select **Calendar 2013–24**, then 2023 and 2024, to see why a national average can be misleading.

**Comparison rule.** In each edition independently, take every hospital with disclosed MS-DRG 470 stays. Split volume at 100 or fewer versus more than 100, following [Table 2](https://www.nickfrischmd.com/pdf/improving-value-in-total-hip-and-knee-arthroplasty.pdf#page=4). Use Medicare payments per stay. Keep the two groups’ means at full precision until subtraction. Positive means the lower-volume group received more. The annual cohorts can change. We do not require a financial match or follow a fixed list of 2014 hospitals.

**Observed** uses all reporting hospitals. **Shared** keeps only states with both groups but retains the two groups’ actual distributions. **Same mix** uses the same state weights on both sides. For each shared state, subtract the higher-volume mean from the lower-volume mean. Weight the resulting gap by that state’s share of the shared population. The stay analysis weights provider means by discharges and states by combined discharges. The hospital analysis gives provider means equal weight and weights states by combined hospital counts. The latter is an extension of the published calculation. D.C. counts as one jurisdiction.

**The original denominator.** FY2014 starts with 2,702 hospitals and 458,259 stays. Five D.C. and six North Dakota hospitals reported only higher-volume rows. Those 3,327 stays remain in the national average. The comparison within states covers 2,691 hospitals and 454,932 stays in the other 49 states. Of those states, 42 have a positive discharge-weighted gap. The adjusted means are $13,089.85 and $12,087.38. Holding geography constant increases the positive gap to $1,002.47 per stay.

#### Federal fiscal years

| Edition | Hospitals | Disclosed stays | Shared states | Hospital, observed | Hospital, same mix | Stay, observed | Stay, shared | Stay, same mix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FY2011 | 2,750 | 427,207 | 50 | +$941.13 | +$962.01 | +$780.47 | +$779.28 | +$823.98 |
| FY2012 | 2,730 | 430,717 | 50 | +$980.38 | +$981.86 | +$744.91 | +$744.11 | +$796.10 |
| FY2013 | 2,715 | 444,816 | 50 | +$1,029.68 | +$993.22 | +$821.97 | +$820.59 | +$844.75 |
| FY2014 | 2,702 | 458,259 | 49 | +$1,157.99 | +$1,140.08 | +$939.12 | +$940.11 | +$1,002.47 |
| FY2015 | 2,677 | 463,930 | 49 | +$934.76 | +$959.22 | +$704.54 | +$703.92 | +$809.74 |
| FY2016 | 2,684 | 501,443 | 50 | +$1,014.51 | +$1,081.37 | +$746.86 | +$745.76 | +$980.71 |
| FY2017 | 2,666 | 510,632 | 50 | +$1,040.56 | +$1,064.90 | +$842.79 | +$841.83 | +$959.91 |

#### Calendar years

| Edition | Hospitals | Disclosed stays | Shared states | Hospital, observed | Hospital, same mix | Stay, observed | Stay, shared | Stay, same mix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CY2013 | 2,712 | 451,603 | 50 | +$931.39 | +$907.53 | +$763.50 | +$762.09 | +$788.93 |
| CY2014 | 2,703 | 455,382 | 49 | +$1,096.33 | +$1,045.92 | +$879.99 | +$880.61 | +$883.81 |
| CY2015 | 2,682 | 471,763 | 50 | +$874.69 | +$937.68 | +$684.43 | +$683.09 | +$830.26 |
| CY2016 | 2,685 | 504,279 | 50 | +$1,078.88 | +$1,127.20 | +$753.75 | +$752.61 | +$929.97 |
| CY2017 | 2,659 | 513,699 | 50 | +$1,057.62 | +$1,095.91 | +$836.62 | +$835.43 | +$988.85 |
| CY2018 | 2,611 | 443,252 | 51 | +$1,057.95 | +$1,157.98 | +$751.86 | +$751.86 | +$914.19 |
| CY2019 | 2,545 | 413,876 | 51 | +$1,169.14 | +$1,175.21 | +$836.59 | +$836.59 | +$907.40 |
| CY2020 | 2,306 | 203,480 | 49 | +$832.34 | +$797.40 | +$624.94 | +$607.84 | +$583.13 |
| CY2021 | 1,533 | 110,827 | 42 | +$358.28 | +$452.09 | +$253.00 | +$264.67 | +$325.22 |
| CY2022 | 1,371 | 84,253 | 37 | −$54.09 | +$244.26 | −$0.76 | −$254.95 | +$140.49 |
| CY2023 | 1,311 | 71,939 | 39 | −$294.97 | +$234.50 | −$450.83 | −$416.70 | −$4.39 |
| CY2024 | 1,212 | 59,121 | 34 | −$625.49 | +$275.16 | −$900.12 | −$816.37 | +$166.89 |

**What changed in recent years?** The raw hospital and discharge gaps both turn negative in 2022–24. Applying common geographic shares gives a positive hospital-weighted gap in every file and a positive discharge-weighted gap in all but CY2023. The number of states with both groups changes too. These are overlapping descriptive comparisons. Counting editions with a given sign does not give a probability or measure statistical significance.

- **CY2023 is sensitive to the boundary.** The adjusted discharge gap is −$4.39. [One South Dakota hospital](../config/inpatient-history.lock.json) (CCN `430014`, CY2023 provider and service row 120,668) disclosed exactly 100 stays. Moving that one row to the higher group under the abstract’s strict cutoff yields +$2.23 across the same 39 states. Treat this as an exploratory check. The table retains 100 in the lower group.
- **CY2024 shows why state shares matter.** Restricting to 34 shared states leaves 1,067 hospitals and 54,931 stays. New York accounts for 1,285 of 30,385 lower-volume stays (4.2%) and 5,232 of 24,546 higher-volume stays (21.3%). Its respective means of $16,608 and $18,117 exceed the corresponding pooled means of $13,999 and $14,816. The actual mix gives a gap of −$816.37. Balancing state shares gives +$166.89. Fifteen of the 34 states have only one higher-volume hospital.
- **Would the result hold with a fixed set of states?** As an additional sensitivity, keep the 29 jurisdictions that have both groups in all 19 files. Give them their combined FY2014 discharge shares in every edition. The adjusted gap stays positive, including +$84.42 in CY2023 and +$308.30 in CY2024. This answers a narrower question because the other jurisdictions never enter. It was an exploratory check after seeing the annual results.

**Why the populations differ.** The [CMS inpatient files](https://data.cms.gov/provider-summary-by-type-of-service/medicare-inpatient-hospitals/medicare-inpatient-hospitals-by-provider-and-service) report Original Medicare inpatient activity by hospital and diagnosis group. FY2011–13 include only the top 100 groups, which include DRG 470 in each edition. CMS omits groups with ten or fewer stays. The [fiscal archive](claims-legacy.md) and [calendar files](inpatient-history.md) overlap. Never add them. The [CMS rules](https://www.cms.gov/priorities/innovation/media/document/cjr-model-faqs-py6-8#page=19) allowed outpatient payment for total knee replacement in 2018 and total hip replacement in 2020. On October 1, 2020, [MS-DRGs 521 and 522](https://www.cms.gov/files/document/covid-vax-ifc-4.pdf#page=110) separated certain hip fracture cases from 469 and 470. The analysis holds the code fixed. The number of disclosed inpatient stays fell from 513,699 in calendar 2017 to 59,121 in 2024. These summaries cannot distinguish changes in activity from changes in setting, coding, payer mix, or disclosure.

**Audit.** The [annual build](../pipeline/study_years.py) checks each file against the reviewed manifest and uses decimal arithmetic. The [annual tests](../tests/test_study_years.py) independently reconcile provider counts, discharges, common populations, means, and gaps. The [browser queries](../site/warehouse-metrics.js) start from the selected year of `claims_legacy_service` or `inpatient_service`. The 19 files contain no missing DRG 470 payment means. Each gap is measured in that edition’s dollars. The state adjustment leaves patient risk, teaching status, local payment adjustments, and many other factors uncontrolled. Neither the gap nor its change identifies savings.

### Did joint replacements move outpatient?

[Compare facilities and surgeons](../site/paired.html?demo=outpatient&v=stories1). Keep the 2017 baseline fixed. The national inpatient summaries include discharges that do not appear in the disclosed hospital rows. That changes the decline through 2024 from 454,578 to 450,436. The [facility comparison](outpatient-sources.md) identifies 317,419 outpatient hip and knee services. Those services are 70.5% as large as the inpatient decline. Restricting both series to the same jurisdictions gives 72.1%. No episode identifiers connect the two.

**What does that do to the study?** The original conclusion concerns hospitals grouped by inpatient volume. CMS publishes outpatient hip and knee procedure detail at the national and state levels. The hospital file combines those operations with other procedures. We cannot classify hospitals by their combined volume, even if we hold the cutoff at 100. Applying a national outpatient share to every hospital would impose the very pattern we want to measure.

**We can answer a different payment question.** In 2024, the mean Medicare facility payment per outpatient hip or knee service was lower than the DRG 470 mean per stay in all 49 shared states and D.C. Within each jurisdiction, subtract the outpatient mean from the inpatient mean. Weight each difference by the jurisdiction’s share of combined units. The resulting gap is **$2,782.69**. This adjusts for state mix only. Patient needs, procedure mix, and payment rules differ. The [surgeon submission series](psps.md) tests the change in setting using the same two procedure codes in hospitals and ambulatory surgery centers.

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

**A national extension.** [Bayonne’s billing](hospital-studies.md) connects this ranking to the original reporting. Our [independent 50](markup-study.md) come from 3,538 eligible reports. The [national test](../site/paired.html?demo=markup&v=stories1) lets visitors change the unit of payment and peer weights. The published roster remains an open question.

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

## What else can we check against the claims?

- [Original Medicare enrollment](enrollment.md) changes the population at risk. Test three ways to split the observed decline in group 470 between the stay rate and enrollment. This overlaps the care setting question.
- [Geographic spending](geography.md) compares actual and standardized payments per eligible resident. Balancing states across hospitals answers a different question.
- [Hip and knee complications](benchmark.md) show why a published comparison deserves its own audit. The quality population includes Medicare Advantage. Never attach the hospital interval to the prior fee-for-service volume analysis as if the cohorts matched.
- [Across all 18 measures](withdrawal.md), compare alternative precision models, [test the code hypothesis](withdrawal-order.md), and isolate [excess days](edac.md) from the positive rates. The published hospital tables allow 43,489 comparisons. The missing 779 in national totals remain outside the calculation.

## Reuse the evidence

The [calendar source register](../config/inpatient-history.lock.json) and the [2024 provider](../config/claims-provider.lock.json) and [service](../config/claims-service.lock.json) receipts cover both products for 2013–2024. The [fiscal register](../config/claims-legacy.lock.json) preserves earlier releases separately. The [hospital cost report summaries](../config/cms.lock.json) span file years 2011–2024.

For each replication, save the publication and target cell, file hash and member, period basis, provider and group identifiers, row locators, inclusion decision, weighting rule, and rounding rule. Reconcile hospitals, discharges, and dollars before and after joins. Use provider totals to assess detail coverage. Never spread undisclosed stays among diagnosis groups or sum provider totals after joining to multiple service rows. The [Medicare briefing](../site/claims.html) shows how these checks work on public aggregates.
