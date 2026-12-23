# Which hospital did Medicare pay more per stay?

Austin P. Fenerty · Present on Admission: Standard Error

[Open the Medicare briefing](../site/claims.html) or [look up a hospital](../site/claims.html#hospital). Start with the **unit of observation**. The public inpatient files summarize paid stays. A row can be a hospital or a hospital and diagnosis group. It never identifies an individual claim. This release cannot track a patient over time, measure readmissions or replay adjudication.

## The denominator changes the answer

In calendar 2024 the [CMS provider file](https://data.cms.gov/provider-summary-by-type-of-service/medicare-inpatient-hospitals/medicare-inpatient-hospitals-by-provider) reports 6,904,504 discharges at 3,044 providers. Medicare payments total $107,019,986,512. Total payments across payers for those stays are $129,307,578,572. Covered charges are $646,875,657,637. These measures overlap. Do not add them.

The [service file](https://data.cms.gov/provider-summary-by-type-of-service/medicare-inpatient-hospitals/medicare-inpatient-hospitals-by-provider-and-service) reports 4,952,481 discharges across 145,879 provider and diagnosis rows. The net difference is 1,952,023. CMS suppresses small groups. A count of missing stays inferred solely from that suppression rule would miss a counterexample. At CCN `110209`, provider row 810 reports 539. Service rows 40,627–40,629 report 20, 448 and 72, totaling 540. The warehouse retains all rows, withholds coverage for that hospital and leaves the cause unresolved.

### Portland and Bangor

[Compare the four estimates](../site/claims.html#mix). The table shows average Medicare payments per discharge in the 2024 inpatient files. Each row is a different comparison. Calculate differences before rounding.

| Stays and weights | Eastern Maine | Maine Medical | Portland minus Bangor |
|---|---:|---:|---:|
| All reported stays | $15,112.94 | $17,715.90 | $2,602.95 |
| Each hospital’s disclosed groups | $14,632.46 | $17,167.81 | $2,535.34 |
| Only shared groups, own mix | $14,541.73 | $16,109.68 | $1,567.95 |
| Only shared groups, pooled mix | $14,830.93 | $15,974.74 | $1,143.81 |

Restricting the sample to 84 shared groups leaves 2,593 of 3,886 stays in Bangor and 4,475 of 7,830 in Portland. The last two rows isolate the effect of applying common weights **within this sample**. Other payment adjustments and within-group differences remain. This comparison cannot establish quality, efficiency, profit or an overpayment. The earlier Maine revenue ranking uses separate financial records and periods.

## Follow a hospital to its cost report

The [join](../warehouse/claims_bridge.sql) adds utilization fields to 86,212 financial filings across 2011–24 using the original source digest, row, report, provider, and dates. The overlap table carries identifiers and dates only. Never sum dollars through this many-to-many relationship.

For the hospital comparison, each 2024 provider can receive one eligible short-term financial record with the same CCN and state. Exactly 1,207 have matching calendar dates, 1,667 have an offset period and 170 lack a qualifying match. Of the 1,207 with matching dates, 1,124 have more discharges in the inpatient claims file than in the Title XVIII field, 54 have fewer and 29 match. Filter the explorer to inspect each set. Review scope and reporting rules before interpreting any discrepancy. Both Maine reports above start October 1, 2023 and end September 30, 2024. Dividing one series by the other would mix periods.

The separate Hospital Service Area input reports 13,512,386 disclosed discharges and includes applicable Medicare Advantage activity. An estimated 13,159,336 map to county context and 353,050 remain unmapped. Its ZIP distribution cannot be used to assign a diagnosis or a payment to a ZIP.

## Reproduce a payment estimate

[Change the case weights in Arizona](../site/claims.html#payment). The FY2019 wage-floor model uses 146,607 historical FY2017 MedPAR discharges at 54 providers. The modeled increase avoided is $11,519,986, including 95.3% outside the audited hospital. The audit’s rounded estimate was $11.6 million. The difference is unresolved. The alternative grouper changes the estimate to $11,523,943. Keep both scenarios separate from observed CY2024 payments. See the [assumptions, original sources and runnable SQL](claims-methods.md) and [audit reconstruction](retirement.md).

### How much does the source of volume matter?

Holding 53 hospitals, the rates and v36 weights fixed, substituting cost-report discharge counts raises the modeled increase by **$356,109**. The paired estimates are $11,506,216 from MedPAR and $11,862,325 from cost reports. Both exclude CCN `030001` because report 711312 covers only January through April 2017. At St. Joseph’s the substitute is 5,685 Title XVIII discharges in report 824429 versus 5,233 MedPAR cases. The periods differ. The audit used some older filings. This comparison isolates a modeling choice and cannot identify an error in either source.

## Rebuild or query the release

The [builder](../pipeline/claims.py) selects claims edition `ea7a36c7fa228737` against [financial edition](financial.md) `594e952b3ec457b4`. Reproduction needs the full workspace and original locked inputs. A portable review contains the verified browser projection, source locators, transformation code and tests. Downloaded source archives and local analytical tables stay outside that package.

```powershell
# Verify the financial parent, then build and independently replay its child.
python -B -m pipeline.financial --verify
python -B -m pipeline.claims --build
python -B -m pipeline.claims --verify
python -B -m unittest discover -s tests -p "test_claims*.py"
```

```python
import duckdb
from pipeline import claims

# One connection exposes both releases. Pin a prior claims ID as the
# optional second argument to reopen its own financial parent.
with duckdb.connect() as db:
    release, manifest = claims.attach(db)
    print(release, manifest["financial"])
    print(db.sql("""
        SELECT fiscal_status, count(*) AS hospitals, sum(discharges) AS stays,
               sum(medicare) AS observed_medicare_dollars
        FROM claims_finance
        WHERE year = 2024
        GROUP BY fiscal_status
        ORDER BY fiscal_status
    """).fetchall())
```

### Medallion architecture

- **Bronze** retains source files and versioned receipts. The [provider](../config/claims-provider.lock.json) and [service](../config/claims-service.lock.json) locks identify distinct CMS products. The manifest pins the source hashes, financial parent, code, and software versions.
- **Silver** preserves dates and text identifiers, including leading zeros. The warehouse stores separate [service](../warehouse/claims_service.sql), [patient origin](../warehouse/claims_origins.sql), [utilization](../warehouse/claims_bridge.sql) and [payment rule](../warehouse/claims_payment.sql) records. Missing or suppressed observations stay distinguishable from observed zeroes.
- **Gold** exposes `claims_finance`, `claims_common`, `claims_mix`, `claims_origins_summary`, `claims_payment`, `claims_volume_check` and `claims_scenarios` for different questions. [Inspect all 20 products](../site/claims.html#lineage). The [projection](../pipeline/claims_view.py) executes the SQL shown in the briefing.

Each build compares sorted Parquet exports with their inputs in both directions, including row multiplicity. It rechecks the source versions before atomically replacing the single local selector. Verification rebuilds independently and compares bytes. If a check fails, retain the last verified release, inspect the changed receipt or source row and rerun without editing the generated JavaScript.

[Inpatient history](inpatient-history.md) extends these tables to all twelve common calendar editions. The [study replay](claims-research.md) uses the separate fiscal archive. Review provider and diagnosis changes before interpreting trends. A publication replication should pin the cited edition, population, exclusions, weighting, and expected result before testing alternatives. The [financial lineage walkthrough](../site/financial.html#lineage) shows how the local controls could transfer to an enterprise stack.
