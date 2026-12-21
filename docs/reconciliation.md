# Why did UW Medical Center’s reported wages change by $34.5 million?

[Switch between the two filings](../site/reconciliation.html) · [Compare all 119 differences](../site/reconciliation.html#compare) · [Inspect editions and checksums](../site/tracker.html#reconciliation)

UW Medical Center’s July 2023–June 2024 cost report changed. The six FY2027 Medicare wage files kept the earlier total. The entire difference traces to 221,660 hours of physician administrative work and $34,505,484 on Worksheet S-3, Part II, line 15. Both dollars and hours disappear from the later report. Neither replacement line carries them.

## Reproduce the UW finding

Use CCN `500008` and both dates, July 1, 2023 and June 30, 2024. The April 2025 and October 2026 dates describe archive editions. The wage file’s FY2027 describes the calculation year. Each edition can contain a different report for one period.

| Measure | April 2025 archive | October 2026 archive | FY2027 corrected wage file |
|---|---:|---:|---:|
| Report or S-3 file row | 793137 | 825928 | 2809 |
| Created | Dec 10, 2024 | Dec 12, 2025 | Dec 10, 2024 |
| II.15 physician administration | $34,505,484 | Absent | $34,505,484 |
| II.15 paid hours | 221,660 | Absent | 221,660 |
| II.25.52 associated wage-related costs | $8,114,226 | $8,114,226 | $8,114,226 |
| III.4 other wages | $305,416,663 | $270,911,179 | $305,416,663 |
| III.5 wage-related costs | $268,772,201 | $268,772,201 | $268,772,201 |
| III.6 total wages | $1,201,105,875 | $1,166,600,391 | $1,201,105,875 |
| III.6 paid hours | 15,707,719 | 15,486,059 | 15,707,719 |

In the [April archive](https://web.archive.org/web/20250628102414id_/https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2023.ZIP), start with RPT row 4,513. NMRC rows 14,305,247–248 hold the salary and hours and 14,305,368–369 hold the totals. In the [October archive](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2023.ZIP), use RPT row 3,080 and NMRC rows 8,997,584–585. II.25.52 persists at rows 14,305,269 and 8,997,485. The public download URL can change contents. Compare the file digests in the [release manifest](../site/reconciliation-release.js) before following a row number.

Both reports show receipt on November 29, 2024 and the same status code. Processing dates are December 11, 2024 and December 16, 2025. A refresh keyed on receipt and status would miss the change. The files cannot identify who changed the record, whether a conversion dropped the entry, or whether the costs qualified.

### Did Medicare actually use those wages?

The [December 20, 2024 instructions](https://www.cms.gov/files/document/r23p240i.pdf#page=88) split administrative physician work from a home office or related organization between salaried and contracted work for periods starting October 1, 2022 or later. UW and Harborview’s earlier records were already processed. The [FY2027 final rule, 91 FR 49795–97](https://www.govinfo.gov/content/pkg/FR-2026-08-04/html/2026-15833.htm) counts both dollars and hours on 15, 15.01 and 15.02 for the transition. The rule uses the two new lines in future years.

The [calculation](../pipeline/uw_wage.py) starts with Part II inputs, removes overhead for excluded areas, applies the 1.00721 timing factor for the July–June period and uses the published nurse mix factors with the 2022 survey. Use five decimal places for the ratios, carry unrounded intermediate amounts and round the outputs to cents and whole hours. Each survey’s displayed components add to $1 less than its total. The replay uses the published total. Harborview’s source lines carry hundredths of an hour even where the displayed total has one decimal place.

| Provider | [Corrected adjusted wages](https://www.cms.gov/files/zip/fy2027-ipps-fr-wage-index-puf.zip) and replay | Without II.15 dollars and hours | Published hourly wage | Scenario hourly wage |
|---|---:|---:|---:|---:|
| UW | $1,192,408,626.20 | $1,157,391,419.06 | $77.5474 | $76.3710 |
| Harborview | $767,377,347.03 | $746,100,072.77 | $73.1450 | $71.8865 |

For UW, check the occupational mix survey row 2,735, provider output row 2,831 and corrected Table 2 cell J2983. For Harborview, check rows 2,759 and 2,856 and cell J3009. Both hospitals are in area 42644. The scenario holds every other input fixed. It tests the importance of the line to the provider calculation. It does not recalculate area indexes, floors, budget neutrality or any hospital payment.

### What corroborates the change?

* The [related organization worksheet](../pipeline/wage_related.py) is unchanged for each hospital. Harborview’s School of Medicine administration adjustment on A-8-1 line 3 equals $28,504,577 less $7,664,149, exactly $20,840,428. At UW the equivalent calculation is $50,452,798 less $8,149,075, or $42,303,723. That is $7,798,239 above UW’s salary line. No individual Part A adjustment equals that salary amount. This is another accounting check within the same reports. It cannot establish payroll eligibility. See [§4017](https://www.cms.gov/files/document/r24p240i.pdf#page=166).
* For the following July–June period, the FY2028 preliminary wage file and FY2024 reports 825067 and 824207 agree on line 15.01 at $42,425,477 and $22,601,353 respectively. These are different periods. Neither figure substitutes for a missing FY2023 entry.
* Of the 54 numeric corrected rows with nonzero II.15 wages, **26 have the UW pattern** in the discrepancy population. The earlier report and corrected wage file agree on both dollar totals and II.15 dollars and hours. No other formula input changed in the comparison. The later filing loses exactly those dollars and hours and contains no entry anywhere on II.15, 15.01 or 15.02. Together the missing entries total **$63,363,252 and 364,219.48 hours**. All 26 retain the same receipt date, 19 retain the status code and five keep nonzero II.25.52 costs. All earlier records were processed by December 20, 2024. All later ones were processed after it. The timing supports investigating the transition. It cannot identify the cause.

The strongest missing evidence is the before-and-after S-3 schedule or contractor change history for reports 793137 and 825928, including the allocation behind II.15 and II.25.52. The pattern warrants checking the export process as well as the hospital records.

## Where did the other hospitals move the old line?

[Check all 54](../site/reconciliation.html#transition). The [transition check](../pipeline/wage_transition.py) starts from the corrected file and independently selects every numeric provider with nonzero II.15 wages. Each has a matching period in both archives. All 54 earlier reports agree with that wage file on II.15 dollars and hours. This adds two reports each for 25 providers outside the discrepancy sample. The other 29 were already in it.

| Later report | Providers | Example |
|---|---:|---|
| No entry on any of the three lines | 26 | UW drops $34,505,484 and 221,660 hours. |
| Same dollars on a replacement line | 25 | UVA shifts $26,884,074 and 174,502 hours to II.15.01. St. Cloud is the only one of the 25 with changed hours, up 450. |
| Same dollars on the original line | 2 | CCNs 050136 and 050424 retain the old entry. |
| Changed amount on a replacement line | 1 | [Providence Cedars-Sinai Tarzana](../site/reconciliation.html?ccn=050761#compare) moves from $22,645 for 92 hours to $92 for 92 hours. |

Tarzana’s later NMRC rows 16,511,229–232 show $92 in both salary columns, 92 hours and a calculated rate of $1.00. Earlier rows 6,144,592–595 show a rate of $246.14. The identical numbers warrant source review. They cannot establish a transcription error on their own.

## All 15 million-dollar differences

The gap is corrected III.6 less October III.6. A positive sign means the wage file is higher. These 15 have exact matches in both archives. Nine match both April totals, three have identical totals across the two archives but a different wage file, and three changed on both sides. Each provider link opens the original rows and arithmetic.

| Hospital | Gap | What changes |
|---|---:|---|
| [UW Medical Center](../site/reconciliation.html?ccn=500008#compare) | +$34,505,484 | Later report loses legacy physician administration and 221,660 hours. |
| [El Camino](../site/reconciliation.html?ccn=050308#compare) | −$26,404,759 | Both reports retain $26,396,642 in administrative contracts and $8,117 in dietary contracts. Both disappear from the January wage file. |
| [Harborview](../site/reconciliation.html?ccn=500064#compare) | +$20,840,428 | Later report loses II.15 and 112,320 hours. A-8-1 keeps the same adjustment. |
| [Singing River](../site/reconciliation.html?ccn=250040#compare) | +$11,843,191 | January reduces Part B exclusions by $9,695,240 and adds $2,147,951 in wage-related costs. |
| [St. Elizabeth’s](../site/reconciliation.html?ccn=220036#compare) | +$6,393,483 | Later report loses II.15 and 22,938 hours. |
| [Presbyterian Matthews](../site/reconciliation.html?ccn=340171#compare) | +$3,975,119 | Direct care contracts fall from $13,181,327 to $9,206,208 in the later report. |
| [Valley Medical Center](../site/reconciliation.html?ccn=500088#compare) | −$3,459,623 | The later report deducts less for excluded areas, raising the total. |
| [Ochsner LSU Health – St. Mary](../site/reconciliation.html?ccn=190317#compare) | −$2,980,357 | Earlier II.15 shows $2,980,357 and 21,006 hours once. The later report shows the identical pair on both new lines. The corrected wage file includes only the contract entry. |
| [Corewell Grosse Pointe](../site/reconciliation.html?ccn=230089#compare) | −$2,696,465 | January removes administrative contracts. Physician costs move to II.15.01 without changing the total. |
| [Thomasville](../site/reconciliation.html?ccn=340085#compare) | +$2,540,261 | The later report lowers direct care contracts from $7,471,814 to $4,931,553. |
| [Gundersen Lutheran](../site/reconciliation.html?ccn=520087#compare) | −$2,227,147 | Both sides increase housekeeping and dietary contracts. The remaining difference is administrative contracts. |
| [Presbyterian Huntersville](../site/reconciliation.html?ccn=340183#compare) | +$1,914,240 | The later report lowers direct care contracts from $8,147,310 to $6,233,070. |
| [HCA Florida South Shore](../site/reconciliation.html?ccn=100259#compare) | +$1,530,737 | Later home office salaries fall $1,441,380 and related costs fall $89,357. |
| [Loma Linda University Children’s](../site/reconciliation.html?ccn=050778#compare) | −$1,512,113 | Both sides add $5,929,471 of housekeeping contracts. Only the later filing raises total salaries. |
| [Monmouth Southern Campus](../site/reconciliation.html?ccn=310084#compare) | +$1,167,531 | Both sides add $607,430 of administrative contracts. Only the wage file removes a Part B exclusion. |

For Ochsner, check report 843403, NMRC rows 18,611,734–735 and 18,611,738–739 against report 793836 and corrected S-3 row 1,224. The repeated pair merits a payroll check. Separate employees and contractors could have generated equal amounts. The corrected file contains only one copy.

## Rebuild the evidence

The [provider release](relationships.md) joins each numeric wage row by CCN and both fiscal dates. Of 3,007 rows, 2,888 agree on both III.5 and III.6. This comparison examines the other 119, including Delaware County’s one earlier-only match. The 27 nonnumeric identifiers are outside this population. Every earlier counterpart is unique. Lookups for 110043, 110083 and 500152 have no preliminary match. The engine leaves those stages blank.

[Extract](../pipeline/wage_cells.py) all available S-3 Parts II–IV cells for 237 discrepancy reports and 50 comparison reports from the two original archives. Compare overlapping cells in both directions to the warehouse. Each value retains its edition, report, coordinates and one-based NMRC row. A missing source cell remains null. Arithmetic gives an absent addend zero weight. A published zero remains an explicit value.

The [formula](../pipeline/wage_bridge.py) adds II.1, 28, 33 and 35, subtracts 2, 3, 4.01, 5, 6, 7, 7.01, 8, 9 and 10, then adds 11, 12, 13, 14.01, 14.02, 15, 15.01, 15.02 and the wage-related costs from 17, 22, 25.50, 25.51 and 25.52. It validates the corrected file for all 3,007 numeric records. It checks III.5 independently because III.6 already includes it. Offsetting movements and changes to hours remain visible. All 119 differences reconcile to the cent. Coverage is conditional on a difference in either of the two dollar totals. This screen cannot measure changes confined to hours or offsetting entries at the other 2,888 providers.

Run from the repository with the locked source bytes and selected warehouse and provider releases. The portable copy includes the resulting evidence and code. Raw archives and local Parquet data stay in the workspace.

```powershell
python -B -m pipeline.relationships --verify
python -B -m pipeline.reconciliation --build
python -B -m pipeline.reconciliation --verify
python -B -m unittest discover -s tests
node tests/check-site.cjs
```

The [release builder](../pipeline/reconciliation.py) creates a content-addressed directory under `data/reconciliation`. Verification rebuilds independently, checks the parent releases, compares all five Parquet tables in both directions, and checks both site files and the selector. The tracker loads the small manifest separately from the provider view. No fetch or scheduled process is required.

```python
import duckdb
from pipeline import reconciliation
with duckdb.connect() as db:
    key, info = reconciliation.attach(db)
    print(key, info["parent"])
    print(db.sql("""
        SELECT ccn, wage_gap_cents, sum(effect) AS rebuilt_cents
        FROM wage_bridges JOIN wage_changes USING (ccn)
        WHERE large GROUP BY ccn, wage_gap_cents
        ORDER BY abs(wage_gap_cents) DESC
    """))
```

`wage_bridges` holds 119 provider-period comparisons. `wage_changes` stores 459 changed inputs, including hours and movements that contribute zero to the selected gap. `wage_stage_rows` stores 714 provider-stage slots and 711 matched source rows. Dollar fields in those tables are cents and hour fields are hundredths. The 108 `wage_line15` records preserve both editions for all 54 providers. The 43,160 original `wage_cells` retain the reported units. Aggregate changed inputs by provider before joining any total. The release checks one row per provider and period and reconciles the original dollar sums after the join.
