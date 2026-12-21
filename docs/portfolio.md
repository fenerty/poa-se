# Present on Admission: Standard Error

Open the [local Maine comparison](../site/explore.html). Check the edition IDs on the [hosted site](https://apf.fyi/poa-se/site/tracker.html#research-trace) before using it for this walkthrough.

## Suggested project card

**Present on Admission: Standard Error**  
*A second opinion on U.S. healthcare data.*

What put Eastern Maine at the top of a hospital ranking? I matched the ten published revenues with Medicare records. The state’s hospital accounts reverse the top two. One hospital’s worksheet counts a $1.18 billion subtotal twice.

**Compare the two hospitals** · [Local overview](../site/explore.html)

The chosen repository slug is `poa-se`. The portfolio address is `apf.fyi/poa-se/`. Keep the full title and Austin P. Fenerty’s byline together when space allows.

## Choose one demonstration

Switch from the ranking to the state accounts. A $338 million lead becomes a $662 million shortfall relative to the other hospital. The second hospital’s $179.5 million difference is unresolved. The homepage map tests a different question by omitting the flagged report entirely.

| Interest | Demonstration | What to leave open |
| --- | --- | --- |
| Data engineering | [Run the ten matches](../site/observatory.html#maineMatch). Open the [wage lineage explorer](../site/observatory.html#lineage) and follow a row into the SQL. | A discrepancy between versions alone cannot establish an incorrect payment. |
| Clinical informatics | [Switch the labor measure](../site/labor.html) for the same six Geisinger providers. | Direct care contracts do not measure every kind of contracted work. |
| Medical economics | [Compare the Maine ranking](../site/trace.html#ranking) with two state accounts. | The second hospital’s difference remains unresolved. |
| Actuarial work | [Reconstruct Arizona’s avoided payments](../site/retirement.html). | Modeled distribution and actual payments are different questions. |

For a technical review, open the [UW wage comparison](../site/reconciliation.html), switch editions and inspect the source rows. Follow the [rebuild instructions](reconciliation.md) or the [release ledger](../site/tracker.html#reconciliation). Earlier research remains available in the [archive](../site/library.html?topic=archive).

## Suggested résumé bullet

Built a reproducible hospital finance pipeline in Python and DuckDB, screened 86,216 Medicare cost reports and reconciled flagged entries to audits and tax filings. Traced 46 changes in pooled margin sign to individual reports and tested model sensitivity with clustered regression.

Use these counts with this release. Avoid calling 46 comparisons confirmed errors or counting the $1.18 billion as a financial loss or savings. The public release uses the selected portable assets, with original documents available from their publishers.
