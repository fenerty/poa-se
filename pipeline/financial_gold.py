"""Build executive measures from one selected financial release, entirely offline.

The caller attaches the shared financial tables and owns export and selection.
The only extra evidence is the Maine ranking and its two state comparisons.
Reuse the project's reviewed publication parsers on pinned originals. No
browser asset is a source. Neither scenario writes back to the source tables.
"""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from pipeline import research_trace as trace


ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "warehouse/financial_gold.sql"
ORDER = {
    "financial_dashboard": "file_year, kind, region",
    "financial_maine": "scenario",
    "financial_comparisons": "file_year, kind, region",
    "financial_ranking": "rank",
}
CONFIGS = ("config/research-trace.json", "config/eastern-maine.json", "config/cms.lock.json")


def _inputs():
    cfg, maine, cms = (json.loads((ROOT / path).read_bytes()) for path in CONFIGS)
    article, = [item for item in cfg["files"] if item["id"] == "definitive"]
    citation, = [item for item in cfg["sources"] if item["id"] == "definitive"]
    summary, = [item for item in cms["editions"] if item["year"] == cfg["ranking"]["summary_year"]]
    trace.need(citation["published"] == "2024-06-10" and citation["url"] == article["url"]
               and summary["year"] == 2022 and summary["rows"] == 6069,
               "Maine ranking or summary edition changed")
    return cfg, maine, article, summary


def sources():
    """Preserve the source hashes in the locks and fingerprint the locks themselves."""
    _, maine, article, summary = _inputs()
    rows = [article, summary, dict(maine["sources"][0], id="maine-report-b"),
            dict(maine["sources"][1], id="maine-report-a")]
    for path in CONFIGS:
        data = (ROOT / path).read_bytes()
        rows.append(dict(id=path, path=path, bytes=len(data), sha256=sha256(data).hexdigest()))
    return rows


def _publication(db):
    """Validate publication identities and fields that the Atlas does not project.

    The original 2022 summary supplies discharge counts. The SQL separately
    checks uniqueness and exact source locators against the shared release.
    For the two state figures, period agreement is checked on the CMS side.
    The publisher omitted dates and Maine only reported a fiscal year.
    """
    cfg, maine, article, summary = _inputs()
    reviewed = cfg["ranking"]["reviewed_hospitals"]
    published = trace.published_entries(trace.source(article).decode("utf-8"))
    profiles = defaultdict(list)
    for ccn, report, start, end, net, beds in db.sql("""
            SELECT ccn, report, "begin", "end", net, beds FROM financial_statements
            WHERE year = 2022 AND state = 'ME'""").fetchall():
        profiles[ccn].append(dict(report=report, begin=start.isoformat(), end=end.isoformat(),
                                  net=net, beds=beds))
    raw = trace.check((ROOT / summary["path"]).read_bytes(), summary)
    entries = trace.match_ranking(published, reviewed, raw.decode(summary["encoding"]),
                                  summary["rows"], profiles)
    state = trace.state_pair(maine, *entries[:2])
    # The comparison covers only the two leaders. Do not fill eight unavailable
    # amounts with zeros or manufacture a statewide ranking from this pair.
    accounts = {1: (state["first"], 87, 39), 2: (state["second"], 47, 39)}
    db.execute("""CREATE TEMP TABLE gold_publication (
        rank INTEGER PRIMARY KEY, publisher_id VARCHAR, ccn VARCHAR, label VARCHAR,
        published_revenue BIGINT, discharges INTEGER, beds INTEGER, summary_id VARCHAR,
        worksheet_id VARCHAR, summary_row INTEGER, state_revenue BIGINT,
        state_b_page INTEGER, state_a_page INTEGER)""")
    db.executemany("INSERT INTO gold_publication VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        (r["rank"], r["publisher_id"], r["ccn"], r["label"], r["net"], r["discharges"],
         r["beds"], r["report"], r["worksheet_report"], r["line"],
         *accounts.get(r["rank"], (None, None, None))) for r in entries])
    return sum(r["net"] for r in entries)


def _validate(db, publication_total):
    """Stop selection on changed inputs, duplicated dollars, or a broken control."""
    before = db.sql("""SELECT count(*), sum(revenue), sum(expense), sum(service_income), sum(net_income)
        FROM financial_reports WHERE disposition = 'Included'""").fetchone()
    for scope in ("region = 'US'", "region <> 'US'"):
        after = db.sql(f"""SELECT sum(reports), sum(revenue), sum(expense), sum(service_income),
            sum(net_income) FROM financial_dashboard WHERE {scope}""").fetchone()
        trace.need(before == after, "Financial dashboard changed report counts or dollars")
    cohort = db.sql("""
        SELECT count(*), count(DISTINCT (file_year, report_id)),
               count_if(pairing = 'same_id'), count_if(pairing = 'different_id'),
               count_if(service_fields_differ),
               count_if(net IS NULL OR service IS NULL OR expenses IS NULL OR net <= 0
                        OR net - expenses <> service OR revenue - expense <> service_income
                        OR service_fields_differ IS DISTINCT FROM
                           (net <> revenue OR expenses <> expense OR service <> service_income))
        FROM gold_cohort""").fetchone()
    trace.need(cohort == (61603, 61603, 58019, 3584, 62, 0), "Fixed-period financial coverage")
    groups = db.sql("""SELECT count(*), count_if(changed > 0), count_if(reversal)
        FROM financial_comparisons""").fetchone()
    trace.need(groups == (1344, 48, 1) and db.sql(
        "SELECT count(*) FROM financial_dashboard").fetchone() == (1372,), "Financial group coverage")
    ca = db.sql("""SELECT file_year, kind, region, reports, changed,
          atlas_revenue, atlas_service_income, statement_revenue, statement_service_income
        FROM financial_comparisons WHERE reversal""").fetchall()
    trace.need(ca == [(2018, "STH", "CA", 248, 1, 99887672305, 772675640, 98450693044, -646195743)],
               "California paired reversal")
    trace.need(db.sql("""SELECT ccn, report_id, statement_id FROM gold_cohort WHERE
        state = 'CA' AND file_year = 2018 AND kind = 'STH' AND service_fields_differ""").fetchall()
        == [("050373", "683947", "840084")], "California report change")

    trace.need(db.sql("SELECT * FROM gold_subtotal").fetchall() ==
               [("800403", 1179340387, 7399690, 7399694)], "Maine worksheet coordinates")
    scenarios = db.sql("""SELECT scenario, reports, revenue, service_income, service_losses
        FROM financial_maine ORDER BY scenario""").fetchall()
    trace.need(scenarios == [
        ("as_filed", 17, 6783996949, 67672867, 16),
        ("count_once", 17, 5604656562, -1111667520, 17),
        ("omit_report", 16, 4734489820, -918372330, 16)], "Maine sensitivity totals")
    rows = db.sql("""SELECT count(*), count(DISTINCT ccn), sum(published_revenue),
              count(state_revenue), count_if(atlas_id <> statement_id)
        FROM financial_ranking""").fetchone()
    trace.need(rows == (10, 10, 6025809731, 2, 2) and rows[2] == publication_total,
               "Maine ranking coverage or financial totals")
    leads = db.sql("""SELECT a.published_revenue - b.published_revenue,
                a.state_revenue - b.state_revenue,
                a.published_revenue - s.repeated - a.state_revenue
        FROM financial_ranking a, financial_ranking b, gold_subtotal s
        WHERE a.rank = 1 AND b.rank = 2 AND a.atlas_id = s.report""").fetchone()
    trace.need(leads == (337627722, -662175566, -1), "Maine ranking comparison")
    return dict(eligible=cohort[0], same_id=cohort[2], different_id=cohort[3],
                service_changes=cohort[4], state_groups=groups[0], changed_groups=groups[1],
                reversals=groups[2], maine_scenarios=len(scenarios), ranking_rows=rows[0],
                ranking_total=rows[2], published_lead=leads[0], state_lead=leads[1],
                lead_swing=leads[0] - leads[1])


def build(db):
    """Materialize the four Gold tables in the caller's fresh connection."""
    publication_total = _publication(db)
    db.execute(SQL.read_text(encoding="utf-8"))
    return _validate(db, publication_total)
