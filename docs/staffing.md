# Did staffing recover after private equity buyouts?

[Present on Admission: Standard Error](../site/staffing.html) · Austin P. Fenerty · Local research note 23c366497491b460 · December 20, 2026

I reproduced the published staffing regressions. The data show a large short-run decline in the authors’ measure. There is less evidence that nurses, physicians and pharmacists returned to their previous staffing levels. A different, direct measure of registered nurse hours gives some evidence of improvement in a small independent group. It cannot determine the effect for the original hospitals.

## Who counted?

[Janet Gao, Yongseok Kim and Merih Sevilir, Journal of Financial Economics, 2025](https://doi.org/10.1016/j.jfineco.2025.104107) describe a temporary decline in core medical workers. See the [public manuscript](https://www.ecgi.global/sites/default/files/2026-10/fin-787-2021_private_equity_in_the_hospital_industry_0.pdf) on PDF pp. 12, 17–18, 21–22, 28, 44 and 53. Appendix A gives the following Medicare wage-reporting categories on worksheet S-3 Part II.

| Lines | Work captured |
|---|---|
| 2, 3 | Nonphysician anesthetists |
| 4, 4.01, 5 | Physician administration, teaching and Part B professionals, including some nonphysicians |
| 7, 7.01 | Interns and residents, including contracted trainees |
| 11 | Direct patient care contractors in multiple occupations |
| 13, 15, 16 | Physician administration and teaching under contract or through the home office |
| 38 | Nursing administration |
| 40 | Pharmacy department |

The study divides annual paid hours by 2,080. For all 50,891 nonmissing core observations, the supplied log outcome is consistent with log(1 + core FTEs) to within 0.0000003. An FTE is a unit of paid work. A person may contribute part of an FTE or more than one. Neither the count nor the occupation survey directly measures hours at the bedside.

The [period form, PDF p. 11](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/Downloads/R10P240F.pdf#page=11) puts nursing administration and pharmacy under overhead. Under [CMS instructions, PDF p. 120](https://www.cms.gov/regulations-and-guidance/guidance/transmittals/2018downloads/r13p240.pdf#page=120), ordinary direct nursing costs usually go to patient care areas. If a hospital cannot allocate them, the administration center can include direct nursing. A pharmacy department can include other workers, too. Contracted direct care can include laboratory, diagnostic and rehabilitation personnel. The instructions on pp. 70–72 also identify contracted subsets that can appear in more than one category. Without the extraction code we cannot know which overlaps were resolved.

The [older form](https://www.cms.gov/regulations-and-guidance/guidance/transmittals/downloads/r20p236.pdf#page=18) had different line numbers and scope. I did not apply the newer lines to the full 2001–2018 period. Both the original matching and the outcome use the study’s constructed variables. A complete replacement would require checking historical definitions and repeating the matching as well as the outcome regression.

## Reproducing the published comparisons

I used the authors’ [Mendeley Data version 2](https://data.mendeley.com/datasets/nz7vyhgvzp/2), published May 19, 2025. The [independent Python estimator](../pipeline/pe_models.py) reads two data files. I reviewed the Stata instructions and output without executing downloaded code. No pseudo-claims data enter this analysis.

1. Start with 68,609 unique hospital-years in `data/full-sample.dta` and 712 rows forming 356 matches in `data/matched-pair.dta`. Link the masked IDs as specified in `code/06a-generate-tables-for-main-results.do`. Controls can recur across pairs. There are 11,937 unique pair-hospital-years after the link.
2. Keep event years −4 to +8, leaving 8,194 observations. Keep eligible private deals and apply the authors’ public-listing exclusion to both members in the affected event year. That leaves 4,419 observations across 222 pairs before outcome and control completeness checks.
3. Use log beds, case mix, Medicare and Medicaid shares, outpatient share, log population, log fair market rent and Black and Asian population shares. Absorb hospital, pair and event-time fixed effects by repeated within-group demeaning. Keep the two types of private acquirer separate. Cluster scores by hospital. With N rows, G clusters, K slope coefficients, P pairs and T event years, the finite-sample multiplier is G/(G−1) × (N−1)/(N−K−P−T+1). Use a t reference with G−1 degrees of freedom.
4. Verify the displayed betas and t-statistics against Table 5 A and B and the package’s `output/tabs/tab5a.tex` and `tab5b.tex`. All 16 pairs match. Panel A prints the complete-case counts before dropping singletons (3,691 and 2,231). One isolated observation per regression contributes no within-group information. Panel B reports the effective 4,281 observations. The estimates use 382 hospital clusters in Panel B.

| Private equity target estimate | Coefficient | Hospital-clustered SE | Relative gap | 95% interval |
|---|---:|---:|---:|---:|
| A · Years 0–4, separate regression | −0.1620 | 0.0342 | −15.0% | −20.5% to −9.0% |
| A · Years 5–8, separate regression | −0.0120 | 0.0761 | −1.2% | −14.9% to +14.8% |
| B · Years 0–4, joint model | −0.1598 | 0.0336 | −14.8% | −20.2% to −8.9% |
| B · Additional change in years 5–8 | +0.0943 | 0.0518 | +9.9% | −0.8% to +21.7% |
| B · Years 5–8, sum of coefficients | −0.0655 | 0.0642 | −6.3% | −17.4% to +6.3% |

These are gaps in changes relative to matched controls, with years −4 through −1 as baseline. Percentages are 100 × (exp(coefficient) − 1) on the one-plus-FTE scale. The reported long-run window excludes years 0–4 in A. B pools both windows, interacts each acquisition indicator with the late period and uses the full estimated covariance to test their sum. The additional change has p = 0.0694. The sum has p = 0.3084. Neither establishes equivalence to the baseline. No subgroup should be interpreted as an estimate specifically at year eight.

[Internet Appendix Table IA5, PDF p. 9](https://prod-dcd-datasets-public-files-eu-west-1.s3.eu-west-1.amazonaws.com/cce905bb-628d-489a-82b6-2dda32521a3b#page=9) drops physicians. The authors report −0.1846 and +0.0315 in separate windows. In the joint model the initial −0.1823 plus 0.1277 implies a late coefficient of −0.0546. The covariance is unavailable. The separate nurses-and-pharmacists variable is absent from the public panel, so I could only check the reported arithmetic. Dropping physicians does not resolve nursing coverage.

## What changes in the same data?

| Joint model | Rows | Early gap | Late gap | p for early-to-late change |
|---|---:|---:|---:|---:|
| Published measure and scope | 4,281 | −14.8% | −6.3% | 0.069 |
| Same pairs represented in all three periods | 1,562 | −6.7% | −1.6% | 0.307 |
| Total FTEs less administrative FTEs | 4,281 | −5.0% | −5.4% | 0.880 |
| Follow acquisitions through public listing | 5,030 | −14.7% | −11.7% | 0.355 |
| Follow through listing, omit 2006 cohort | 2,458 | −10.5% | −2.3% | 0.073 |

- **Follow-up composition.** 177 distinct private equity targets contribute after acquisition in the early window, 52 in the late window. The individual counts at years 5, 6, 7 and 8 are 51, 49, 40 and 36. Later acquisitions also have less time before the panel ends. These counts differ from all the treated and control hospital IDs contributing to estimation.
- **Same pairs.** Keep only years observed for both hospitals and pairs represented before purchase and in both post-deal windows. There are 68 pairs, including 48 private equity pairs. Only 20 pairs have complete data for every year. For those, the rebound is +0.0394 log points (p = 0.633). These selected survivors have less precision.
- **Broader staffing.** Subtract the supplied administrative FTEs from total FTEs, apply log(1 + FTEs) and keep the identical estimation rows. This includes many support roles. It shows that the rebound depends on the outcome definition. It is unsuitable as a count of nurses, pharmacists and physicians.
- **After listing.** Retain all available years for the original pairs and include PE-backed public years with PE exposure. The authors explicitly describe their narrower ownership scope on PDF p. 17. The alternative adds 749 observations and 96 additional late targets, all from the 2006 cohort. That cohort contributes 102 private equity targets early, one late under the original rule and 97 late in the extension. The late gap is −11.7% (95% interval −20.6% to −1.8%, p = 0.022). Freezing assignment at the initial deal instead gives −11.6%. Omitting 2006 leaves a −2.3% gap. The alternative follows hospitals beyond a change of ownership, so it cannot attribute later staffing to ongoing private equity control. Shared shocks across one transaction can also make hospital-level intervals too narrow.
- **Interpretation.** These are exploratory specifications. I did not adjust for multiple testing. Significance changing across runs cannot by itself establish significant differences between estimates. The files mask hospital IDs and omit individual occupation hours, the source construction and the bridge from hospitals to cost reports. I made no attempt to recover those identities.

## Was the 2006 cohort HCA?

The evidence strongly favors HCA for one large deal. The authors mask the identities. The [follow-up code](../pipeline/pe_followup.py) links deals only within the authors’ own files and checks an independent roster at the aggregate level.

1. Start with 2,139 rows in `data/hospital-acquisition.dta` in [version 2](https://data.mendeley.com/datasets/nz7vyhgvzp/2). Select `peacquirer = 1` and `publicacquirer = 0`. The seven 2006 deals contain 144, 3, 1, 1, 1, 1 and 1 hospitals. Masked deal 282 is the largest.
2. Left join the 177 private equity targets in the matched panel at purchase to the acquisition file by masked hospital ID and acquisition year. Require one-to-one cardinality. The join retains 177 targets and agrees on 176. A 2016 target has a different buyer classification. Keep the estimation panel’s coding. All 102 targets in 2006 and all 52 with late observations link successfully.
3. Of the 102, **101 belong to deal 282**. The single 2006 target still contributing under the paper’s late rule comes from another deal. For deal 282 the original panel has 96, 96, 95 and 94 targets in 2011–14, all coded as private equity backed and public. Those 381 target observations drop out under the paper’s rule, along with the corresponding comparison years.
4. [Kim and colleagues’ public registry](https://github.com/sungilkim94/Kim-PE-Data) assigns its 152 purchases in 2006 to HCA deal D-021 on November 17. Of these, 139 carry an IPO exit on March 10, 2011. All 16 state counts for the 101 fit within this 20-state roster. The two sources happen to have the same total number of 2006 purchases but different scopes. State counts and dates support the inference. There is no common unmasked identifier. The 102 matched study targets are also separate from the 102 public providers with usable RN surveys below.

### What changes if the IPO and the loss of majority control are separate events?

HCA’s [buyout announcement](https://investor.hcahealthcare.com/news/news-details/2006/HCA-Completes-Merger-With-Private-Investor-Group/default.aspx) and [offering announcement](https://investor.hcahealthcare.com/news/news-details/2011/HCA-Announces-Pricing-of-its-Initial-Public-Offering/default.aspx) match this timing. The [2012 proxy, ownership table note 1](https://www.sec.gov/Archives/edgar/data/860730/000119312512119885/d313045ddef14a.htm) puts Hercules Holding II at 61.7% on March 1, 2012. The vehicle included Bain and KKR affiliates **and** the Frist family. The [2013 proxy, Director Independence](https://www.sec.gov/Archives/edgar/data/860730/000119312513107652/d497948ddef14a.htm) dates the end of majority control to February 15, 2013. The [2014 proxy, Board Composition](https://www.sec.gov/Archives/edgar/data/860730/000119312514100077/d684956ddef14a.htm) says each sponsor’s ownership fell below 10% on November 1, 2013. This history does not establish that the private equity firms alone held a majority.

For each cutoff, start with the same 222 pairs. Restore excluded years only for deal 282, including both sides where available. Add the PE-backed public indicator to the PE exposure and recompute its late interaction. Keep all other deals and exclusions fixed. The 2011–12 cutoff uses year labels before the loss of majority control. It adds 375 records, 370 with complete inputs. It cannot establish control for every day in each reporting period.

| Years restored for deal 282 | Rows | Early gap | Late gap | Change | p for change |
|---|---:|---:|---:|---:|---:|
| None, published joint model | 4,281 | −14.8% | −6.3% | +9.9% | 0.069 |
| 2011 | 4,467 | −14.7% | −12.5% | +2.6% | 0.501 |
| 2011–12 | 4,651 | −14.7% | −12.9% | +2.1% | 0.596 |
| 2011–13 | 4,833 | −14.7% | −12.3% | +2.8% | 0.468 |
| 2011–14 | 5,010 | −14.7% | −11.8% | +3.4% | 0.377 |

Restoring 2011–12 gives a late 95% interval of −21.9% to −2.9% and a change interval of −5.5% to +10.2%. Through 2014, **the 96 reappearing targets and their peers alone** give −16.5% early and −16.7% late, a change of −0.2% (95% interval −9.6% to +10.1%, p = 0.963). A single transaction can affect all 96 together. Clustering by hospital reproduces the paper’s convention and cannot account for a common deal shock. These are alternative follow-up questions. The authors explicitly state their listing rule.

## Did the same 52 hospitals recover?

Select the 52 private equity targets with a usable PE observation in years 5–8 under the published rule. Each also contributes before purchase and in years 0–4. They span 27 transactions with at most seven targets in any one deal. This design conditions on remaining observable. It cannot represent all 177 original targets. The published late restriction still allows other hospitals to contribute baseline and control observations.

| Joint model with the study’s core measure | Rows | Early gap | Late gap | Relative change (95% interval) | p for change |
|---|---:|---:|---:|---:|---:|
| Published, 177 early and 52 late | 4,281 | −14.8% | −6.3% | +9.9% (−0.8 to +21.7) | 0.069 |
| Only the 52 and original comparisons | 1,200 | −3.0% | +4.0% | +7.2% (−4.3 to +20.1) | 0.226 |
| Same 52 plus all 45 other private acquisition pairs | 2,082 | −10.2% | −3.2% | +7.7% (−2.0 to +18.4) | 0.122 |
| Only pairs with shared event years in every window, 48 | 1,104 | −1.9% | +5.1% | +7.1% (−5.1 to +20.9) | 0.262 |

**What the estimates mean.** Each gap compares change since years −4 to −1 with change among peers, adjusting as in Table 5B. The change column exponentiates the late interaction. For instance, 1.03984 / 0.96994 − 1 gives roughly 7.2%. There is no precise evidence of a rebound in the fixed group. The intervals also allow meaningful improvement. A late gap near zero does not prove a return to baseline.

- The 52-only early interval is −13.5% to +8.8%, the late interval −11.5% to +22.1%. With the other 45 pairs retained, the early gap has p = 0.048 and the late gap p = 0.662. These pairs help estimate common event-time effects and covariate slopes. The study’s separate Table 5A regressions give −3.1% and +6.3% for the 52 alone, −10.1% and −1.7% with the 45 pairs retained. The joint model tests the change directly.
- The 52-only model has 1,133 distinct hospital-years across 96 hospital IDs. The original matches yield 597 comparison rows from 44 distinct controls covering 51 matches. One comparison has no usable rows and three others lack late observations. The 52 targets supply 184 pre-deal, 242 early and 176 late observations under their initial classification. A further row switches buyer type at year eight. Retain a single indicator for that switch since its late interaction is identical. Removing both sides for this event year gives +7.2% (p = 0.226). Requiring aligned event years in every window leaves 48 PE pairs, a stricter test than keeping the same 52 targets.
- The smaller early loss in the 52-only model cannot be attributed entirely to selection. In a single early regression with common slopes and all 222 pairs, the 52 show −10.9% and the other 125 show −16.5%. The difference has p = 0.213. Omitting each of 11 acquisition years from the 52-only model gives gains of +0.7% to +10.8%. Omitting 2004 removes 21 targets and gives −11.5% early, −10.9% late (change p = 0.909). See [all 11 tests](../site/staffing.html#same52).

### How many regained their own pre-buyout average?

Average core FTEs within each period for each target using the 602 complete rows under the initial classification, then give each hospital one vote. The three averages are 59.63, 58.40 and 58.30. Of the 52, 27 declined early. Eleven of those 27 improved later and **four** equaled or exceeded their own baseline. Eight reached at least 95% of baseline. Three of the 20 that lost over 10% returned fully. Of the 25 without an initial decline, 21 were still at or above baseline late.

Allow all 621 observed staffing rows regardless of covariate completeness and the count becomes five full returns among 27 early declines. Only 18 targets supply all 13 complete years. These are descriptive comparisons without peer adjustment. Selecting hospitals with early losses can also induce regression to the mean. The count and the relative regression answer different questions.

## Check the field against an occupation survey

The [CMS Occupational Mix Survey](https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/wage-index-files) counts RN paid hours in designated cost centers. [Instructions, pp. 3–6](https://www.cms.gov/medicare/medicare-fee-for-service-payment/acuteinpatientpps/downloads/wage-index-occupational-mix-survey2013.pdf#page=3) cover employees, eligible contractors, some supervisors and paid leave. Nurses doing only administrative work without direct care or direct supervision fall outside the RN category. The broader nursing field includes other occupations. Use RNHR for registered nurses.

I matched exact CCNs and calendar dates across CMS wage survey extracts and [cost reports](../config/worksheet.lock.json). The 2013 survey appears in FY2016 files, the 2016 survey in the FY2019 correction. The published 13 lines are applied to column 5 of S300002. Sum numeric cells only. Preserve missing flags and drop all-blank or nonpositive totals. This transparent approximation cannot recover any unpublished transformations. Counting an absent line as an observed zero would obscure changes in reporting.

| Check | 2013 | 2016 |
|---|---:|---:|
| Survey providers | 3,135 | 3,113 |
| Exact calendar surveys | 2,740 | 2,477 |
| Full Jan–Dec Medicare reports | 2,292 | 2,304 |
| Exact matches | 1,095 | 965 |
| Positive listed-line sums | 1,091 | 962 |
| Sum below RN hours alone | 1,060 | 924 |
| Median within-provider sum divided by RN hours | 25.0% | 27.9% |
| Median nursing administration divided by RN hours, where present | 7.4% | 7.9% |

The RN survey and the sum do not measure identical work. The shortfall cannot be interpreted as the number of missing nurses. However, movement also differs. Of 836 exact matched providers present twice, 195 had rising worksheet sums and falling RN hours. Another 114 went the other way. Among the 309 disagreements, 88 had absolute changes of at least 10% for both measures. Restricting to the 356 with identical sets of populated lines leaves 130 disagreements. Dropping contracted trainees (7.01) leaves 307 disagreements in the full comparison. Using the broader survey nursing category versus RN hours alone gives 97.

**Worked example.** For Sinai-Grace (230024), use survey text rows 1,373 and 1,371 and reports [799249](../site/profile.html?ccn=230024&report=799249#profileDetail) and [788544](../site/profile.html?ccn=230024&report=788544#profileDetail). RN paid hours fell from 1,287,114 to 1,116,310. The available line sum rose from 624,241 to 1,066,658. Direct care contract hours changed from blank to 447,082 hours. The change in field coverage warrants caution. [Inspect the cells](../site/staffing.html#example).

## Independent buyout test

[Kim and colleagues’ registry](https://github.com/sungilkim94/Kim-PE-Data) identifies deals publicly. This is a separate descriptive exercise, independent of the masked ID space. I kept first listed leveraged buyouts, a usable unique six-digit CCN mapping to a single hospital and vice versa, closing year confirmed by date, and no ambiguous LBO, disputed acute status, new opening or repeated same-year deal. I follow the first purchase even if the hospital subsequently changes hands.

Use the nearest preceding survey, first strictly subsequent survey and first survey at least five years after the deal. Match on pre-deal log RN hours per day within a factor of two. Select three nearest providers outside the entire registry with replacement across targets. A CCN missing from the registry may have changed hands otherwise. No parallel-trend assumption has been verified. The periods are survey dates, including July 2007–June 2008, not the federal file labels. For each outcome I subtract the mean peer log change from each target’s log change, average those differences equally across targets, then exponentiate. Daily normalization cancels out for peers observed over identical dates.

**Same hospitals, different outcomes.** Deals in 2009–11 can be measured in both 2013 and 2016. Requiring both measures at both dates and matching nationally on baseline RN volume leaves 12 acquired hospitals across five deals and 29 unique comparison hospitals. Four targets had a recorded exit by the end of follow-up. Relative growth was +11.5% on the worksheet sum and +8.9% on RN hours. Both are post-purchase dates. This measures change between windows. The RN comparison against its own pre-deal survey goes from −4.0% to +4.5% in this group. There is no identical pre-deal comparison for the 13 lines.

| Transaction omitted | Remaining targets | Change in listed hours relative to peers | Change in RN hours relative to peers |
|---|---:|---:|---:|
| None | 12 | +11.5% | +8.9% |
| D-037 | 6 | +37.4% | +3.1% |
| D-038 | 9 | −4.4% | +15.5% |
| D-045 | 11 | +11.2% | +7.1% |
| D-051 | 11 | +13.1% | +10.6% |
| D-055 | 11 | +11.6% | +7.0% |

The one-peer national comparison gives +19.9% and +8.1%, five peers give +16.5% and +9.5%. Requiring three peers with the same first two CCN digits leaves four targets and yields +49.8% and +1.3%. One transaction supplies half the main sample. Omission ranges describe fragility, not sampling intervals.

**RN-only comparison.** Without requiring cost reports, use three peers sharing the first two CCN digits. Of 88 first-year LBO records from 2009–17, 55 meet the identity, date and flag screens. Nineteen lack a required exact wave and four lack enough peers. Of the 32 retained, 19 have all three surveys by 2018, representing eight deals, 47 unique peers and 12 recorded exits. The early and late RN gaps are −9.0% and −7.2%. One peer yields −6.4% and −8.9%. Allowing 350–380 days yields −10.9% and −9.4% in 21 targets. The remaining 13 providers require 2019 or 2022 follow-up, including pandemic-era data, so their much larger −28.3% and −43.3% gaps stay separate. Pooling these groups would obscure very different histories.

**Separate large transaction.** [HCA’s November 2006 buyout](https://investor.hcahealthcare.com/news/news-details/2006/HCA-Completes-Merger-With-Private-Investor-Group/default.aspx) and [2011 public offering](https://investor.hcahealthcare.com/news/news-details/2011/HCA-Announces-Pricing-of-its-Initial-Public-Offering/default.aspx) illustrate the ownership distinction. I did not assign any masked hospital to HCA. Of 152 registry rows, 143 passed identity and eligibility checks, 34 lacked exact surveys and seven lacked peers. For the remaining 102 providers in that single deal, daily RN hours compared with 167 distinct peers changed by −2.8%, +0.5% and +7.7% from January–June 2006 to July 2007–June 2008, 2010 and 2013 respectively. The last reading follows the IPO. The 2006 total includes staff and management nurses, later surveys use RNHR. This comparison has one transaction, potential seasonality and a survey definition change.

## Reproduce

The [source register](../site/tracker.html#staffing) and [lock](../config/pe-staffing.lock.json) cover 23 captured files. Two previously locked CMS archives are reused. The [survey code](../pipeline/staffing.py) preserves reported dates, converts documented calendar serials, removes empty provider lines, verifies unique CCNs and checks RN ≤ nursing ≤ total hours. Survey row numbers include the header. Report and numeric worksheet files count their first physical line as one. The [selected evidence](../site/staffing-data.js) includes public registry row numbers, peer lists, sample exclusions, report and survey locators, model estimates and sensitivity checks.

Use Python 3.12 and [the audit dependencies](../requirements-audit.txt) in the full workspace. Run `python -B -m pipeline.staffing --verify` and `python -B -m unittest discover -s tests -p test_staffing.py`. The [tests](../tests/test_staffing.py) compare absorption against explicit dummy regression, check the published values and recompute the omission tests. Use `--build` only to select a reviewed edition. The portable review includes code and selected results. Original downloads remain outside it.

A better occupation-specific reanalysis would use comparable RN, physician and pharmacist hours in the original hospitals, handle employee and contract overlaps, rematch on the revised baseline and report results by transaction with and without public listings. The present evidence supports a measurement concern and a narrower recovery claim. It cannot establish the original sample’s bedside nursing trajectory. No outreach or publication.
