# What happens when we compare the bills with the books?

**Present on Admission: Standard Error** · Hospital studies `cfe1bff9080eb53e` · National markup comparison `c26a8bede3aa8c76`

Choose [Bayonne’s ranking](../site/paired.html?demo=bayonne&v=rosters2), [the national comparison](../site/paired.html?demo=markup&v=rosters2), or [hospital income](../site/paired.html?demo=income&v=rosters2). On Pages, each underlined number opens an editable DuckDB query. The offline edition includes the results and source files.

## Was the hospital that billed the most also paid the most?

The [2013 New York Times reporting, syndicated in the Houston Chronicle](https://www.chron.com/news/nation-world/article/N-J-hospital-leads-list-for-highest-billing-rates-4526553.php) put Bayonne Medical Center at the top of a national billing comparison. [Becker’s picked up the story](https://www.beckershospitalreview.com/finance/the-most-expensive-hospital-in-america/). A [Health Affairs Forefront analysis](https://www.healthaffairs.org/content/forefront/types-hospitals-have-high-charge-to-reimbursement-ratios) used the same claims release and added financial and organizational data.

**What reproduces.** In the [FY2011 CMS file](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_data_2011_csv.zip), 163,065 unique hospital and diagnosis group pairs cover 3,337 providers. Rank within each group before selecting Bayonne (310025). Of 100 groups published nationally, 60 have disclosed Bayonne values. Bayonne led 23 groups for average charges. The next provider led 11. No Bayonne group led on average total payment or the Medicare portion. In the calendar-year filing, $149,229,472 of net patient revenue less $139,918,011 of expense gives $9,311,461 of patient-service income, matching the reported $9.3 million. The claims and filing periods overlap for nine months. Check them separately.

**Try one diagnosis.** For chronic obstructive pulmonary disease without a qualifying complication or comorbidity (DRG 192, 48 stays, record 27,800), change the metric and leave all 2,671 reporting providers fixed.

| Average per stay | Bayonne | Rank, highest first |
| --- | ---: | ---: |
| Covered charges | $99,689.65 | 1 |
| Total payment | $5,690.19 | 497 |
| Medicare portion | $4,045.83 | 820 |

**Was it cheap?** Ranking 497th out of 2,671 puts Bayonne in the top fifth for this type of stay. Across all 23 groups where it billed the most, Bayonne ranked in the top half every time for both total payment and Medicare’s share. It led on neither payment measure. For each diagnosis, we compare twice the hospital’s payment rank with the number of reporting providers. A rank of 1 means the largest average payment. We keep the same 23 diagnoses for both checks.

**Who paid?** The article correctly reported the billing pattern and discussed private out-of-network contracts. In 2015, [Becker’s reported](https://www.beckershospitalreview.com/finance/bayonne-medical-center-charges-patient-17k-for-5-stitches/) that UnitedHealthcare paid most of a $17,000 emergency bill for five stitches at Bayonne. This single reported incident illustrates why list prices can matter to a particular payer. It tells us nothing about typical private payments.

**Where the wording matters.** For transient ischemia (DRG 069, 11 stays, record 9,118), the article’s roughly 24-fold comparison works with total payments ($120,040.36 ÷ $5,083.27). Using Medicare’s own portion ($4,268.73) gives 28.12 times. [HHS’s update note](https://www.hhs.gov/guidance/document/inpatient-charge-data-fy-2011) dates the added Medicare field to June 2, 2014, after the article. [CMS’s definitions](https://www.cms.gov/research-statistics-data-and-systems/statistics-trends-and-reports/medicare-provider-charge-data/downloads/inpatient_methodology.pdf#page=4) distinguish payments including patient and other payer contributions from Medicare’s share. The reporters discussed private contracts. These files cannot test negotiated private payments.

**A new follow-up.** Use complete calendar-year provider totals for a separate question. Among 3,044 providers reporting positive total payments in 2024, Bayonne ranked fifth for covered charges divided by total payments. The provider file's record 1,720 shows $299,222,069 and $17,888,580 across 1,007 inpatient fee-for-service discharges. At 16.73 times, that is a ratio of sums, a different measure from the 2011 group ranks. The same calendar year’s all-payer report 811731 shows $87,746,000 of net patient revenue less $156,874,190 in operating expenses, a patient-service loss of $69,128,190. CMS G-3 lines 1–5 are numeric rows 2,372,796–2,372,800. [A filing in the bankruptcy case, paragraphs 8–11](https://document.epiq11.com/document/getdocumentbycode?docId=4457528&projectCode=CPX&source=DM#page=3), records an involuntary Chapter 11 petition against Bayonne’s operator in November 2024, eleven years after the article. These figures cannot establish why the operator entered bankruptcy. [New Jersey’s March 2025 decision](https://www.nj.gov/health/bc/documents/shpb/cn/cndl-carepoint-health-bayonne-medical-center-03272025.pdf#page=2) provides separate context about bankruptcy proceedings. A fee-for-service inpatient ratio cannot explain the all-payer loss. Check ownership and reporting boundaries before drawing a continuous history.

**Optional methods check.** A discharge-weighted mean of group charge-to-total-payment ratios gives 3.77 with a standard deviation of 1.83. The hospital-level range is 0.42–16.23, with 35 hospital ratios below 1. Switching to the later Medicare-only field leaves 21 below 1. This is a partial reproduction of the Forefront post. The median remains unresolved, and the regression needs historical AHA and Leavitt data.

### How does Bayonne compare nationally?

In a [separate Worksheet C screen](markup-study.md), Bayonne ranks second in the published list and third among our 3,538 eligible providers with a charge-to-cost ratio of 12.53. This measure compares billed amounts with allowable cost. The 2011 story compares dollars per stay. The 2024 comparison divides charges by total payments. These three rankings answer different questions.

## How did net income rise as Medicare stays and income from patient care fell?

[Wang, Bai, and Anderson](https://jamanetwork.com/journals/jama-health-forum/fullarticle/2792401) used RAND cost reports and found a mean operating margin decline from −1.0% to −7.4% among 1,378 January-start hospitals in a continuous 2016–20 panel. [Fierce Healthcare](https://www.fiercehealthcare.com/providers/relief-funding-helped-hospitals-stay-green-during-covid-19s-initial-barrage-researchers) summarized the funding explanation.

**Our extension.** For each of five calendar years, require a unique provider number in the same state with a full aligned report, positive revenue, and the relevant income and Medicare counts. For 1,067 providers, mean patient-service margin went from +1.714% to −4.710% in 2019–20. The change is close to the published decline. The levels and roster differ. The earlier RAND vintage, exclusions, and July-start sample remain separate replication tasks.

Among 860 with both fewer Original Medicare inpatient discharges and lower all-payer patient-service income, 375 reported higher net income. Of those, 316 matched the worksheet report ID, 274 had a recorded [G-3 line 24.50](https://www.cms.gov/files/document/r18p240ipdf.pdf#page=357), and 273 reported positive pandemic funding. For 233 of those 273, funding equaled or exceeded the increase in net income. This line includes several funding types. Missing entries remain unknown. The calculation compares magnitudes and cannot estimate what would have happened without relief.

### How unusual was 2020?

Use the same five-year panel in each row. Compare a year with its predecessor and count a smaller loss as an improvement. A hospital can meet the two conditions one year and fall outside the group the next.

| Year | Fewer inpatient stays and lower patient-service income | Of these, higher net income |
| --- | ---: | ---: |
| 2017 | 298 | 64 |
| 2018 | 298 | 38 |
| 2019 | 381 | 104 |
| 2020 | 860 | 375 |

**What if both worksheet IDs have to match?** Apply the rule to each pair of years. In 2019–20, 896 providers remain. Their mean margin moves from +2.897% to −3.063%, down 5.960 percentage points. Of 705 with both declines, 301 reported higher net income. Of those, 258 had a positive funding entry, and 224 reported funding at least as large as the increase. Restricting the sample changes which hospitals we observe.

**Follow one entry.** Provider 010024 in Alabama reported 3,888 and 2,981 stays. Patient-service losses grew from $5,835,376 to $32,567,756. Net income rose by $4,826,728. In report 818515, Worksheet G-3, line 24.50, column 1 records $27,402,351 (`HOSP10_2020_nmrc.csv`, row 14,867,464). That comparison does not isolate the effect of funding. Provider 030014 has a different worksheet ID, 030092 has no recorded amount, and 330094 reports a negative amount. All three remain in the default list.

## How to check the figures

The [Bayonne SQL](../warehouse/bayonne.sql) ranks the full FY2011 file before selecting the hospital, joins calendar-year totals to reports once per year, and checks the original filings. The [income SQL](../warehouse/hospital_income.sql) defines the five-year panel, paired changes, and individual funding comparisons. The [builder](../pipeline/hospital_studies.py) checks unique keys, coverage, totals, and the underlying financial lines. See the [fiscal claims](claims-legacy.md), [calendar claims](inpatient-history.md), and [financial coverage](warehouse-readiness.md) for input editions and limitations.

Run `python -B -m pipeline.hospital_studies --verify` to check the shipped model and projection against their receipt. In the full project with local inputs, use `--replay` to recalculate and compare the bytes. Run `python -B -m unittest tests.test_hospital_studies` for regression checks. The [markup methods](markup-study.md) cover the separate selection and audit of the 50 hospitals.
