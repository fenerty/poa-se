# Did surgeons also bill for more joint replacements without an inpatient stay?

Yes. Between 2017 and 2024, orthopedic surgeons reported **373,286 fewer inpatient services** and **330,789 more hospital outpatient services** for hip and knee replacement in the public Medicare files. Ambulatory surgery centers (ASCs) added another 70,379 disclosed submissions.

Hospital outpatient growth equaled **88.6%** of the inpatient decline in this professional billing series. Including ASCs raises that comparison to **107.5%**. The latter can exceed 100% because total volume and disclosure also changed. These percentages cannot tell us what fraction of inpatient stays moved settings.

## What was counted?

The [CMS Physician/Supplier Procedure Summary (PSPS)](https://data.cms.gov/summary-statistics-on-use-and-payments/physiciansupplier-procedure-summary) summarizes calendar-year Medicare fee-for-service Part B claims. Its [methodology](https://data.cms.gov/sites/default/files/2020-09/Physician_Supplier_Procedure_%20Summary_methodology_0.pdf) describes the final-action window. The [CMS joint replacement FAQ](https://www.cms.gov/priorities/innovation/media/document/cjr-model-faqs-py6-8#page=19) identifies total hip replacement as 27130 and total knee replacement as 27447. The inpatient-only list changed in 2018 for knees and 2020 for hips. A submitted bill alone does not establish coverage.

The same filters apply to every year. The [CMS record layout](https://www.cms.gov/research-statistics-data-and-systems/files-for-order/nonidentifiabledatafiles/downloads/pspsrecordlayoutaugust2010.pdf) defines specialty 20 as orthopedic surgery and service type 2 as surgery. This excludes assistant service type 8 and ASC facility type F. We group the professional bill by its place of service.

| Calendar year | Inpatient hospital (21) | Outpatient hospital (19, 22) | ASC (24) | Other places | Source cells | Submitted count withheld |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2017 | 442,383 | 5,937 | 76¹ | 300 | 6,563 | 4,891 |
| 2018 | 402,113 | 55,070 | 311 | 228 | 7,125 | 5,245 |
| 2019 | 385,471 | 84,658 | 308¹ | 200 | 7,164 | 5,247 |
| 2020 | 209,557 | 160,563 | 10,501 | 326 | 7,996 | 5,876 |
| 2021 | 141,457 | 245,152 | 29,831 | 360 | 8,538 | 6,162 |
| 2022 | 107,071 | 305,439 | 43,654 | 331 | 8,790 | 6,314 |
| 2023 | 88,321 | 332,668 | 55,566 | 190 | 8,479 | 5,997 |
| 2024 | 69,097 | 336,726 | 70,455 | 123 | 8,262 | 5,907 |

¹ Only knee submissions are visible. Every hip count in that setting and year was withheld.

The first four columns of counts sum disclosed submissions. A person may have multiple services, including bilateral procedures. These files include denials. Medicare Advantage is outside this series. The same operation can generate both a professional bill and a facility claim. **Never add these counts to inpatient or hospital outpatient facility totals.** No hospital identifier or patient link is available for the 100-stay payment comparison.

## What could change the answer?

- **Suppression.** [CMS withholds small cells in the public product](https://www.cms.gov/data-research/cms-data/data-available-researchers/limited-data-set-lds-files/physician-supplier-procedure-summary-psps-limited-data-set-lds). Of 62,917 cells, 45,639 lack a submitted count, and 60,338 lack a denied count. The share of services hidden remains unknown. A blank through 2020 or an asterisk from 2021 becomes NULL. The two fields have different disclosure patterns, so subtracting visible denials from visible submissions cannot recover allowed volume.
- **Modifiers and quality flags.** A secondary calculation excludes both modifier positions for codes 62, 66, 80, 81, 82, and AS, which identify co-surgeons, teams, or assistants. It also drops nonzero CMS error indicators. The files contain 303 cells flagged 4 in 2020 and 216 in 2022. CMS labels 4 as an invalid procedure code. The source does not resolve why those records carry the flag. After both exclusions, the two comparisons still round to 88.6% and 107.5%.
- **Geography.** Carrier and payment locality are billing dimensions. They cannot establish where a patient lived, which hospital admitted them, or whether a specific case moved to an ASC.

## How to reproduce it

The [source lock](../config/psps.lock.json) lists all 16 direct CMS API links, their calendar years, modification dates, retrieval times, row counts, byte counts, and SHA-256 hashes. The [pipeline](../pipeline/psps.py) accepts only the reviewed responses. The largest has 4,883 cells, below the 5,000-row request limit. A changed response requires a fresh review. The fetch step never overwrites retained files.

```sh
python -B -m pipeline.psps --fetch
python -B -m pipeline.psps --verify
python -B -m unittest tests.test_psps
```

The local raw files live in `data/psps/psps-{year}-{hcpcs}.json`. To trace a national row, match `source_sha` to the lock and filter that response by place of service. An individual source cell is identified by the procedure, two modifiers, specialty, carrier, pricing locality, service type, place of service, and error flag. The flag distinguishes otherwise identical keys in 2020 and 2022. Count fields gained the `PSPS_` prefix in 2020.

Calling `psps.attach(db)` validates 30,934,712 bytes and creates the temporary DuckDB table `claims_psps`. The public projection contains only 64 national rows. Each has a calendar year, procedure code, setting, source hash, and six measures. This query displays disclosed services alongside the number of procedures with at least one visible count, the source cell counts, and the alternative calculation.

```sql
SELECT year, setting,
       sum(submitted) AS visible_submissions,
       count(submitted) AS procedures_with_counts,
       sum(cells) AS source_cells,
       sum(suppressed) AS cells_without_submitted_counts,
       sum(denied) AS visible_denials,
       sum(denied_suppressed) AS cells_without_denied_counts,
       sum(sensitivity) AS submissions_after_exclusions
FROM warehouse.claims_psps
GROUP BY year, setting
ORDER BY year, setting
```

Use the unqualified table name for a direct Python connection. The [independent SQL test](../tests/test_psps.py) reads the original CMS JSON with DuckDB and checks all 64 rows, including wholly suppressed groups. Across the eight files for each procedure, the combined controls are 3,584,443 disclosed submissions and 70,942 disclosed denials.
