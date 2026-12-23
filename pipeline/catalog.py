"""Which numbers in the briefing can a visitor reproduce with SQL?

Build a small, typed, public projection from the selected Parquet releases.
Only this module's explicit columns can reach the browser. The full build
uses DuckDB, while the portable release check needs only the standard library.
Run python -B -m pipeline.catalog --verify to replay every exported byte.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

if __package__:
    from . import claims_receipt, financial_receipt, inpatient_receipt
else:  # The offline ZIP builder can also run as python pipeline/portable.py.
    import claims_receipt, financial_receipt, inpatient_receipt

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = "site/catalog-data.js"
PREFIX = b"window.POA_CATALOG = "
# Pin the complete, reviewed projection independently of its own metadata.
# After a deliberate refresh, compare the replay and tests before repinning.
REVIEWED_SHA256 = "f65c351ea782c072ac9d3b3ae82ce159dbc73b1620a087f4274a0bf5c2ee0657"

CCN = "Six-character CMS Certification Number. Keep leading zeros."
REPORT = "CMS summary report ID within its file year."
REVENUE = "All-payer net patient revenue in dollars."
EXPENSE = "Total patient-service expenses in dollars."
INCOME = "Net patient revenue less expenses in dollars."
CSV_ROW = "CMS cost report summary CSV row, counting the header as row 1."
YEAR = "Calendar year of Original Medicare inpatient discharges."
MEDICARE = "Medicare payments in dollars. Missing amounts remain NULL."
CY = "inpatient-history"
FY = "claims-research"


def project(db):
    """Describe each projection beside its SELECT so aliases cannot drift.

    The browser receives text dates, whole-dollar integers, and REAL values
    for ratios and per-stay means. Decimal source averages are cast only at
    this boundary. Gold calculations come from the original warehouse.
    """
    tables = []
    types = {"VARCHAR": "TEXT", "INTEGER": "INTEGER", "BIGINT": "INTEGER", "DOUBLE": "REAL"}

    def table(key, description, grain, source, doc, parents, query, **notes):
        schema, name = key.split(".")
        result = db.sql(query)
        if result.columns != list(notes):
            raise ValueError("Catalog column descriptions disagree with " + key)
        columns = [[col, types[str(kind)], notes[col]] for col, kind in zip(result.columns, result.types)]
        tables.append(dict(schema=schema, name=name, description=description, grain=grain,
                           source=source, href=f"../docs/{doc}.md", parents=parents,
                           columns=columns, rows=result.fetchall()))

    # Restrict the source-cell preview to the 15 exact matches. The two
    # compare-only summaries stay in the dashboard, without borrowed cells.
    db.execute("""CREATE TEMP VIEW catalog_maine AS
        SELECT * FROM financial_lineage
        WHERE state='ME' AND file_year=2022 AND kind='STH' AND disposition='Included'""")
    table("bronze.worksheet_cells",
          "Selected numeric G-2 and G-3 cells for 15 exact Maine matches. Subtotals overlap.",
          "One cell per report, worksheet, line, and column",
          "CMS HCRIS 2022 · financial_cells", "financial", [], """
        SELECT c.report AS report_id, c.worksheet, c.line, c.col, c.amount, c.member, c.source_row
        FROM financial_cells c JOIN catalog_maine m
          ON c.edition=m.exact_edition AND c.report=m.report_id
        WHERE c.amount IS NOT NULL ORDER BY c.report, c.source_row""",
          report_id="HCRIS 2022 report ID, verified against the summary.",
          worksheet="G2 records gross revenue. G3 reports income and expenses.",
          line="Worksheet line code. For example, 02702 means line 27.02.",
          col="Worksheet column code. G2 column 001 covers inpatient amounts.",
          amount="Reported dollars at this coordinate.", member="CSV member of the CMS archive.",
          source_row="Record number in the headerless numeric file, starting at 1.")

    table("silver.maine_reports",
          "All 17 eligible short-term hospital summaries in Maine’s 2022 file. Fiscal dates vary.",
          "One summary per report", "CMS 2022 · financial_lineage", "financial",
          ["bronze.worksheet_cells"], """
        SELECT report_id, ccn, hospital, city, starts::VARCHAR AS starts, ends::VARCHAR AS ends,
               revenue, expense, service_income, decision AS worksheet_status, csv_row
        FROM catalog_maine ORDER BY revenue DESC, report_id""",
          report_id=REPORT, ccn=CCN, hospital="Hospital name on the summary.", city="Reported city.",
          starts="First day of the fiscal period.", ends="Last day of the fiscal period.",
          revenue=REVENUE, expense=EXPENSE, service_income=INCOME,
          worksheet_status="exact links to source cells. compare_only has a different worksheet report ID.",
          csv_row=CSV_ROW)

    # Split the many-column inpatient_finance product into two projections.
    # Expose a join key only for an eligible, unique, same-state report that
    # covers the exact calendar year. Keep every provider and missing amount.
    table("silver.inpatient_provider",
          "Original Medicare hospital totals for 2013–2024. Disclosed diagnosis groups overlap these totals.",
          "One provider per calendar year", "CMS inpatient files · inpatient_finance", CY, [], """
        SELECT year, ccn, name AS hospital, city, state, discharges, medicare, total_payment, charges, visible_cases,
               detail_status, fiscal_status, CASE WHEN fiscal_status='aligned' THEN report_id END AS report_id,
               source_row
        FROM inpatient_finance ORDER BY year, ccn""",
          year=YEAR, ccn=CCN, hospital="Provider name in this annual edition. Names can change.",
          city="Reported provider city. A provider can cover multiple campuses.",
          state="Provider state or territory.",
          discharges="Stays, including repeat visits by the same person.", medicare=MEDICARE,
          total_payment="Payments across payers for these stays, including Medicare, in dollars.",
          charges="Submitted covered charges in dollars, before payment adjustments.",
          visible_cases="Stays in disclosed diagnosis groups. NULL means no published detail.",
          detail_status="partial, no_detail, or review when details exceed the provider total.",
          fiscal_status="aligned for exact dates, offset for a different period, or unavailable.",
          report_id="Only exact calendar matches. Join aligned_reports on year, ccn, and report_id.",
          source_row="Provider file row, counting the header as row 1.")

    table("silver.aligned_reports",
          "Short-term hospitals with matching provider, state, and calendar dates. Financials cover all payers.",
          "One eligible cost report per matched provider-year",
          "CMS cost reports · inpatient_finance", CY, ["silver.inpatient_provider"], """
        SELECT year, report_id, ccn, starts::VARCHAR AS starts, ends::VARCHAR AS ends, title_xviii,
               all_discharges, net_patient_revenue AS revenue, expense, service_income, csv_row
        FROM inpatient_finance WHERE fiscal_status='aligned' ORDER BY year, ccn""",
          year=YEAR, report_id=REPORT, ccn=CCN, starts="Fiscal year start.", ends="Fiscal year end.",
          title_xviii="Title XVIII discharges on the cost report. Definitions can differ from claims.",
          all_discharges="Discharges across payers on the cost report.", revenue=REVENUE,
          expense=EXPENSE, service_income=INCOME, csv_row=CSV_ROW)

    table("silver.inpatient_study",
          "Disclosed MS-DRG 470 stays from October 2013 to September 2014. Only 428 reports match those dates.",
          "One provider in federal FY2014", "CMS inpatient archive · inpatient_study", FY, [], """
        SELECT ccn, state, discharges, avg_medicare::DOUBLE AS avg_medicare,
               avg_charge::DOUBLE AS avg_charge, report_id, revenue, service_income, source_row, csv_row
        FROM inpatient_study WHERE period='FY' ORDER BY ccn""",
          ccn=CCN, state="Provider state or territory.",
          discharges="Disclosed stays in the group. CMS withholds counts of ten or fewer.",
          avg_medicare="Mean Medicare payment per stay in dollars.",
          avg_charge="Mean covered charge per stay in dollars.",
          report_id="Unique eligible FY2014 report with matching dates. Calendar reports cover a different period.",
          revenue=REVENUE, service_income=INCOME,
          source_row="FY2014 hospital and diagnosis file row, counting the header as row 1.", csv_row=CSV_ROW)

    table("gold.financial_ranking",
          "Ten published amounts match CMS. State accounts cover the two leaders. The publisher omitted dates.",
          "One hospital per published rank", "Definitive Healthcare, Maine, and CMS · financial_ranking",
          "research-trace", ["silver.maine_reports"], """
        SELECT rank, ccn, label, published_revenue, state_revenue, atlas_id AS report_id,
               starts::VARCHAR AS starts, ends::VARCHAR AS ends, state_a_page, state_b_page
        FROM financial_ranking ORDER BY rank""",
          rank="Position in the June 2024 ranking.", ccn=CCN, label="Short hospital name.",
          published_revenue="Published net patient revenue in dollars.",
          state_revenue="Maine FY2022 net patient service revenue in dollars. NULL for unreviewed rows.",
          report_id=REPORT, starts="Matching CMS report start.", ends="Matching CMS report end.",
          state_a_page="Maine Report A PDF page.", state_b_page="Maine Report B PDF page.")

    table("gold.financial_maine",
          "Maine’s 2022 pooled margin under three alternative treatments of the Bangor filing.",
          "One scenario for the same starting cohort", "CMS 2022 · financial_maine", "financial",
          ["silver.maine_reports", "bronze.worksheet_cells"], """
        SELECT scenario, reports, revenue, expense, service_income, service_losses, pooled_margin,
               report AS report_id, repeated FROM financial_maine ORDER BY scenario""",
          scenario="as_filed, count_once with deductions fixed, or omit_report. Only as_filed is observed.",
          reports="Included summaries in this scenario.", revenue=REVENUE, expense=EXPENSE,
          service_income=INCOME, service_losses="Reports with negative patient-service income.",
          pooled_margin="Total service income divided by total revenue, expressed as a fraction.",
          report_id="Bangor report under review.", repeated="Identical G2 inpatient amounts, in dollars.")

    table("gold.inpatient_year",
          "Annual inpatient totals. The payment average excludes stays with missing dollars.",
          "One calendar year", "CMS inpatient files · inpatient_year", CY,
          ["silver.inpatient_provider", "silver.aligned_reports"], """
        SELECT year, providers, discharges, disclosed, medicare, missing_payments,
               priced_cases, payment_per_discharge, review, aligned FROM inpatient_year ORDER BY year""",
          year=YEAR, providers="Reporting providers.", discharges="Total Original Medicare stays.",
          disclosed="Stays in published diagnosis groups.", medicare="Sum of reported Medicare payments in dollars.",
          missing_payments="Provider rows with missing payment amounts.",
          priced_cases="Discharges with payment data.",
          payment_per_discharge="Medicare dollars divided by priced cases.",
          review="Providers where disclosed stays exceed total discharges.",
          aligned="Providers linked to a cost report with exact dates.")

    table("gold.inpatient_sensitivity",
          "How the FY2014 joint replacement estimate changes with weighting, the cutoff, and the sample.",
          "One hypothetical per cohort, cutoff, and weighting method",
          "Courtney et al. recreation · inpatient_sensitivity", FY, ["silver.inpatient_study"], """
        SELECT cohort, cutoff, weighting, low_hospitals, high_hospitals, low_cases, high_cases,
               low_mean, high_mean, gap, round_first, unrounded FROM inpatient_sensitivity
        WHERE period='FY' ORDER BY cohort DESC, cutoff DESC, weighting""",
          cohort="all disclosed providers or only those with aligned fiscal reports.",
          cutoff="Largest number of stays counted as low volume.",
          weighting="Equal weight per hospital or per stay.",
          low_hospitals="Providers at or below the cutoff.", high_hospitals="Providers above the cutoff.",
          low_cases="Low-volume stays.", high_cases="High-volume stays.",
          low_mean="Low-volume mean Medicare dollars per stay.",
          high_mean="High-volume mean Medicare dollars per stay.",
          gap="Low-volume mean minus high-volume mean, in dollars.",
          round_first="Rounded gap times low-volume stays. Hypothetical dollars only.",
          unrounded="Same hypothetical using the unrounded gap.")
    return tables


def build():
    """Attach verified release files, including their financial and claims parents."""
    import duckdb
    from . import inpatient
    with duckdb.connect() as db:
        key, meta = inpatient.attach(db)
        value = dict(release=key, claims=meta["claims"], financial=meta["financial"], tables=project(db))
    return inpatient_receipt.script(PREFIX, value)


def verify_public(assets):
    """Reject changed rows, metadata, or a projection from a different release."""
    raw = assets[OUTPUT]
    if sha256(raw).hexdigest() != REVIEWED_SHA256:
        raise ValueError("Changed catalog projection")
    financial = financial_receipt.decode(assets["site/financial-release.js"])["id"]
    claims = claims_receipt.decode(assets["site/claims-release.js"], financial)["id"]
    history = inpatient_receipt.decode(assets["site/inpatient-release.js"], claims)
    data = json.loads(raw[len(PREFIX):-2])
    if (data["financial"] != financial or data["claims"] != claims
            or data["release"] != history["id"] or history["manifest"]["financial"] != financial):
        raise ValueError("Catalog uses different releases")
    return data["release"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Rebuild and compare without writing files.")
    args = parser.parse_args()
    candidate = build()
    path = ROOT / OUTPUT
    if args.verify:
        if candidate != path.read_bytes():
            raise ValueError("Catalog differs from the warehouse replay")
        assets = {OUTPUT: candidate}
        for name in ("financial", "claims", "inpatient"):
            selector = f"site/{name}-release.js"
            assets[selector] = (ROOT / selector).read_bytes()
        verify_public(assets)
    else:
        temp = path.with_suffix(".js.tmp")
        temp.write_bytes(candidate)
        temp.replace(path)
    print(f"{OUTPUT} · {len(candidate):,} bytes · SHA-256 {sha256(candidate).hexdigest()}")


if __name__ == "__main__":
    main()
