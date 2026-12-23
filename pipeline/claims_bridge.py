"""Link Medicare inpatient aggregates to the selected financial release.

The revenue in a cost report and the payments in the Part A file have
different populations and accounting definitions, even when dates agree.
Only compare volume fields on a declared basis. Never prorate a fiscal filing.
"""
from pipeline.investigations import ROOT, checked, load, need
from pipeline.medicare import records, scalar

FILES = ["config/claims-provider.lock.json", "config/cms.lock.json",
         "pipeline/claims_bridge.py", "warehouse/claims_bridge.sql"]
ORDER = {"claims_provider": "year, ccn", "claims_utilization": "file_year, csv_row",
         "claims_periods": "series, ccn, observation_year, file_year, report_id",
         "claims_finance": "year, ccn", "claims_common": "pair, year, drg",
         "claims_mix": "pair, year, stage", "claims_volume_check": "ccn"}


def sources():
    """Use existing Atlas bytes for utilization and keep one new provider receipt."""
    return load("config/claims-provider.lock.json")["editions"] + load("config/cms.lock.json")["editions"]


def project(db):
    provider, *summaries = sources()
    catalog = load("data/raw/claims-service/catalog.json")
    entry, = [e for e in catalog["dataset"] if e["identifier"] == provider["catalog_id"]]
    need(entry["modified"] == provider["catalog_modified"] and
         entry["temporal"][0]["startDate"] == "2024-01-01" and
         entry["temporal"][0]["endDate"] == "2024-12-31" and
         provider["url"] in [d.get("downloadURL") for d in entry["distribution"]],
         "Provider source differs from catalog")
    db.execute("""CREATE TEMP TABLE raw_provider AS SELECT * FROM read_csv(?, header=true,
               all_varchar=true, parallel=false, strict_mode=true) WITH ORDINALITY""",
               [str(checked(provider))])
    for i, s in enumerate(summaries):
        # WITH ORDINALITY is one-based after the summary CSV header. Read
        # each edition separately, preserving the original source row key.
        prefix = "INSERT INTO raw_utilization BY NAME " if i else "CREATE TEMP TABLE raw_utilization AS "
        db.execute(prefix + """
            SELECT ?::INTEGER AS file_year, ? AS source_sha, ordinality AS csv_record, rpt_rec_num,
                   "Provider CCN", "Fiscal Year Begin Date", "Fiscal Year End Date",
                   "Total Discharges Title XVIII", "Total Discharges (V + XVIII + XIX + Unknown)",
                   "Total Days Title XVIII", "Total Days (V + XVIII + XIX + Unknown)",
                   "Inpatient Total Charges", "Inpatient Revenue"
            FROM read_csv(?, header=true, all_varchar=true, parallel=false, strict_mode=true)
            WITH ORDINALITY""", [s["year"], s["sha256"], str(checked(s))])
    db.execute((ROOT / "warehouse/claims_bridge.sql").read_text("utf-8"))


def validate(db):
    """Balance provider volume and dollars on both sides of all enrichments."""
    for table in ("claims_provider", "claims_finance"):
        totals = db.execute(f"""
            SELECT count(*), count(DISTINCT ccn), count(DISTINCT source_row), sum(discharges),
                   sum(medicare), sum(total_payment), sum(charges),
                   count_if(length(ccn)<>6 OR discharges<=0 OR medicare>total_payment
                            OR beneficiaries>discharges)
            FROM {table}""").fetchone()
        need(totals == (3044, 3044, 3044, 6904504, 107019986512, 129307578572, 646875657637, 0),
             "Provider volume or dollars changed in " + table)
    need(db.execute("""SELECT count(*), count(DISTINCT (file_year,report_id))
                       FROM claims_utilization""").fetchone() == (86212, 86212)
         and scalar(db, "SELECT count(*) FROM raw_utilization") == 86212,
         "Changed financial utilization coverage")
    need(not scalar(db, """SELECT count(*) FROM claims_service_summary s
         LEFT JOIN claims_provider p USING (year,ccn) WHERE p.ccn IS NULL OR s.state<>p.state"""),
         "Unmatched or conflicting service identity")
    need(db.execute("""SELECT sum(visible_cases), count(visible_cases), count_if(detail_status='no_detail')
        FROM claims_finance""").fetchone() == (4952481, 2906, 138), "Service volume changed")
    # Preserve the actual exception. A blanket cap at 100% would hide this.
    need(db.sql("""SELECT ccn, discharges, visible_cases, coverage FROM claims_finance
                   WHERE detail_status='review'""").fetchall() == [("110209", 539, 540, None)],
         "Revisit provider/service disagreement")
    need(not scalar(db, """SELECT count(*) FROM claims_periods WHERE overlap_days <= 0
         OR overlap_days > 366 OR exact_candidates>1"""), "Ambiguous or invalid period overlap")
    need(not scalar(db, """SELECT count(*) FROM claims_finance
         WHERE fiscal_status='aligned' AND (starts<>'2024-01-01' OR ends<>'2024-12-31')"""),
         "Misaligned financial record")
    # Use discharge weights, never an unweighted average of diagnosis means.
    need(db.execute("""SELECT pair, groups_shared, left_cases, right_cases,
            round(left_payment), round(right_payment) FROM claims_mix WHERE stage=4 ORDER BY pair""").fetchall()
         == [("maine",84,2593,4475,14831,15975), ("pennsylvania",103,3952,3834,15596,13028)],
         "Common mix benchmark changed")
    need(scalar(db, "SELECT count(*) FROM claims_mix") == 8 and
         not scalar(db, """SELECT count(*) FROM (
             SELECT pair FROM claims_common GROUP BY pair
             HAVING abs(sum(pooled_weight)-1)>1e-10 OR count(*)<>count(DISTINCT drg))"""),
         "Duplicate DRGs or unbalanced weights")
    checks = records(db, """
        SELECT count(*) AS providers, sum(discharges) AS discharges,
               sum(visible_cases) AS disclosed, sum(discharges)-sum(visible_cases) AS net_gap,
               sum(medicare) AS medicare, sum(total_payment) AS total_payment, sum(charges) AS charges,
               count_if(detail_status='no_detail') AS no_detail, count_if(detail_status='review') AS review,
               count_if(fiscal_status='aligned') AS aligned, count_if(fiscal_status='offset') AS offsets,
               count_if(fiscal_status='unavailable') AS unavailable,
               count_if(fiscal_status='aligned' AND title_xviii=discharges) AS equal_counts,
               count(origin_disclosed) AS origin_disclosed
        FROM claims_finance""")[0]
    # Reject ambiguous or missing reports before calculating any paired sum.
    # The common cohort excludes the same provider from both denominators.
    need(db.execute("""SELECT count(*), count(DISTINCT ccn), count(report_id), sum(cases),
           count(report_base), count_if(disposition='Included') FROM claims_volume_check
        """).fetchone() == (54, 54, 54, 146607, 53, 53), "Arizona volume join changed")
    need(db.execute("""SELECT ccn, report_id, disposition FROM claims_volume_check
           WHERE report_base IS NULL""").fetchall() == [('030001', '711312', 'Nonstandard duration')],
         "Review unmatched Arizona filing")
    need((checks["aligned"], checks["offsets"], checks["unavailable"], checks["equal_counts"]) ==
         (1207, 1667, 170, 29), "Review financial date and volume checks")
    checks["periods"] = records(db, """
        SELECT series, count(*) AS overlaps, count(DISTINCT ccn) AS providers,
               count_if(aligned AND disposition='Included') AS exact
        FROM claims_periods GROUP BY series ORDER BY series""")
    return checks


def build(db):
    project(db)
    return validate(db)
