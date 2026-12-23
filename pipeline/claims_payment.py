"""Arizona FY2019 IPPS base-payment sensitivity from five pinned public files.

The model uses aggregated FY2017 MedPAR volume. OIG supplies the alternative
index. No claim-level amounts, paid totals or settlement events are inferred.
Use a private candidate DuckDB connection. Release selection is the caller's.
"""
import csv
from decimal import Decimal
from io import StringIO
import re
from zipfile import ZipFile

from pipeline import retirement_audits as audit
from pipeline.investigations import ROOT, checked, load, need

LOCKS = {"config/retirement.lock.json": ("az", "impact", "rates"),
         "config/connecticut.lock.json": ("t19", "n19")}
FILES = [*LOCKS, "pipeline/claims_payment.py", "warehouse/claims_payment.sql",
         "pipeline/retirement_audits.py", "pipeline/investigations.py", "pipeline/research_trace.py"]
ORDER = {"claims_rates": "rate_fy, edition, ccn", "claims_volume": "rate_fy, volume_fy, ccn",
         "claims_rule": "rate_fy", "claims_payment": "rate_fy, ccn", "claims_scenarios": "scenario"}
SQL = ROOT / "warehouse/claims_payment.sql"
IMPACT = {"FR": "FY 2019 IPPS Final Rule Impact File (FR data).txt",
          "CN": "FY 2019 IPPS FR and CN Impact File (CN data).txt"}
DICTIONARY = "FY 2019 IPPS FR and CN Impact File (Variable Descriptions).txt"


def sources():
    """The two older source locks are shared with the financial investigations."""
    result = []
    for lock, keys in LOCKS.items():
        entries = load(lock)["editions"]
        for key in keys:
            item, = [row for row in entries if row["id"] == key]
            result.append(item)
    return result


def _tables(db):
    db.execute("""
        CREATE TABLE claims_rates (
            ccn VARCHAR, rate_fy INTEGER, edition VARCHAR, source_id VARCHAR,
            table2_member VARCHAR, table2_row INTEGER, table3_member VARCHAR, table3_row INTEGER,
            rural_row INTEGER, geography VARCHAR, designation VARCHAR, effective_area VARCHAR,
            fips VARCHAR, redesignated BOOLEAN, area_floor BOOLEAN, hourly_wage DECIMAL(10,4),
            wage_index DECIMAL(6,4), rural_index DECIMAL(6,4),
            PRIMARY KEY (rate_fy, edition, ccn), UNIQUE (rate_fy, edition, table2_row));
        CREATE TABLE claims_volume (
            ccn VARCHAR, name VARCHAR, rate_fy INTEGER, volume_fy INTEGER, volume_as_of VARCHAR,
            source_id VARCHAR, impact_member VARCHAR, impact_row INTEGER,
            initial_impact_member VARCHAR, initial_impact_row INTEGER,
            mirror_source_id VARCHAR, nber_row INTEGER, dictionary_member VARCHAR,
            bills_definition_row INTEGER, tacmiv35_definition_row INTEGER, tacmiv36_definition_row INTEGER,
            geography VARCHAR, post_area VARCHAR, fips VARCHAR,
            initial_index DECIMAL(6,4), corrected_index DECIMAL(6,4), cases INTEGER,
            tacmiv35 DECIMAL(8,4), tacmiv36 DECIMAL(8,4),
            initial_tacmiv35 DECIMAL(13,9), initial_tacmiv36 DECIMAL(13,9),
            PRIMARY KEY (rate_fy, volume_fy, ccn), UNIQUE (source_id, impact_member, impact_row));
        CREATE TABLE claims_rule (
            rate_fy INTEGER PRIMARY KEY, audit_ccn VARCHAR, audit_report VARCHAR,
            audit_source_id VARCHAR, audit_page INTEGER, method_page INTEGER,
            audit_estimate BIGINT, wages_over BIGINT, hours_over INTEGER,
            initial_index DECIMAL(6,4), corrected_index DECIMAL(6,4),
            counterfactual_index DECIMAL(6,4), rates_source_id VARCHAR, rates_member VARCHAR,
            labor_row INTEGER, capital_row INTEGER, labor_rate DECIMAL(9,2), capital_rate DECIMAL(9,2),
            gaf_exponent DECIMAL(5,4), capital_per_weight DECIMAL(25,23), scope VARCHAR);
    """)


def _rates(db, path):
    """Each provider retains both rule vintages, even if it has no volume record."""
    rows = []
    with ZipFile(path) as archive:
        for edition in ("FR", "CN"):
            providers, areas, _, rural = audit._arizona_tables(archive, edition)
            labels = {}
            for line, area in enumerate(areas, 1):
                if area[2:4] == ["AZ", "03"]:
                    need(area[0] not in labels, "Duplicate Arizona Table 3 area")
                    labels[area[0]] = (line, area)
            for ccn, (line, r) in providers.items():
                effective = r[8] or r[7]
                area_row, area = labels[effective]
                prefix = f"CMS_1694_{edition}_Table_"
                rows.append((ccn, 2019, edition, "t19", prefix+"2.txt", line,
                             prefix+"3.txt", area_row, rural["rural_row"], r[7], r[8] or None,
                             effective, r[15] or None, r[12] == "Y", area[11] == "Y",
                             Decimal(r[5]) if r[5] else None, Decimal(r[2]), Decimal(rural["index"])))
    db.executemany("INSERT INTO claims_rates VALUES (" + ",".join("?" * 18) + ")", rows)


def _impact_rows(archive, edition):
    """Address columns by header. The CN file adds FIPS, shifting most offsets."""
    data = archive.read(IMPACT[edition]).decode("cp1252")
    rows = csv.reader(StringIO(data), delimiter="\t")
    title, header = next(rows)[0], next(rows)
    need(("Final Rule August 2018" if edition == "FR" else "Correction Notice (September 2018)") in title,
         "Unexpected Impact edition")
    required = ("Provider Number", "Name", "Geographic Labor Market Area", "Post Reclass Labor Market Area",
                "FY 2019 Wage Index", "Bills", "TACMIV35", "TACMIV36")
    if edition == "CN":
        required += ("FIPS County Code",)
    need(all(header.count(k) == 1 for k in required), "Invalid Impact columns")
    indexes = {k: header.index(k) for k in required}
    selected = {}
    for number, row in enumerate(rows, 3):
        if not row or not re.fullmatch(r"03\d{4}", row[0]):
            continue
        need(row[0] not in selected, "Duplicate Arizona Impact provider")
        selected[row[0]] = (number, {k: row[j].strip() for k, j in indexes.items()})
    return selected


def _volume(db, paths):
    """Store exposure once. The FR and NBER rows check the preceding edition.

    The CN file rounds both transfer-adjusted case-mix series to four places.
    Do not substitute either the unadjusted CMI or the teaching/IME series.
    """
    _, _, nber, _, _ = audit._publication(paths)
    with ZipFile(paths["impact"]) as z:
        definitions = list(csv.reader(StringIO(z.read(DICTIONARY).decode("cp1252")), delimiter="\t"))
        fr, cn = (_impact_rows(z, key) for key in ("FR", "CN"))
    for number, field, fragment in (
        (40, "BILLS", "FY 2017 MedPAR, March 2018 update"),
        (43, "TACMIV35", "Grouper V35 and FY 2018 Post-Acute Transfer Policy"),
        (48, "TACMIV36", "Grouper V36 and FY 2019 Post-Acute Transfer Policy"),
    ):
        entry = definitions[number-1]
        need(entry[0] == field and fragment in entry[1], "Impact dictionary changed")
    need(fr.keys() == cn.keys() == nber.keys() and len(cn) == 63, "Impact roster changed")
    rows = []
    for ccn, (number, current) in cn.items():
        initial_row, initial = fr[ccn]
        mirror_row, mirror = nber[ccn]
        geo = current["Geographic Labor Market Area"].zfill(2)
        post = current["Post Reclass Labor Market Area"].zfill(2)
        need(geo == initial["Geographic Labor Market Area"].zfill(2)
             and post == initial["Post Reclass Labor Market Area"].zfill(2) == mirror["postreclma"].strip(),
             "Impact geography changed for " + ccn)
        for col, key in (("Bills", "bills"), ("TACMIV35", "tacmiv35"),
                         ("TACMIV36", "tacmiv36"), ("FY 2019 Wage Index", "wageindex")):
            need(Decimal(initial[col]) == Decimal(mirror[key]), "NBER / FR mismatch for " + ccn)
        n = int(current["Bills"])
        need(Decimal(initial["Bills"]) == n > 0, "Impact volume changed")
        for col in ("TACMIV35", "TACMIV36"):
            need(Decimal(current[col]) > 0 and
                 abs(Decimal(initial[col]) - Decimal(current[col])) <= Decimal(".00005"),
                 "Impact transfer-adjusted case mix changed")
        rows.append((ccn, current["Name"], 2019, 2017, "2018-03", "impact", IMPACT["CN"], number,
                     IMPACT["FR"], initial_row, "n19", mirror_row, DICTIONARY, 40, 43, 48,
                     geo, post, current["FIPS County Code"], Decimal(initial["FY 2019 Wage Index"]),
                     Decimal(current["FY 2019 Wage Index"]), n, Decimal(current["TACMIV35"]),
                     Decimal(current["TACMIV36"]), Decimal(initial["TACMIV35"]), Decimal(initial["TACMIV36"])))
    db.executemany("INSERT INTO claims_volume VALUES (" + ",".join("?" * 26) + ")", rows)


def _rule(db, evidence):
    """OIG Appendix C gives the index and exponent, not provider-level payments."""
    rates = evidence["published"]
    replay = evidence["replay"]
    corrected = Decimal(rates["corrected"]["index"])
    alternate = Decimal(evidence["counterfactual_index"])
    exponent = Decimal(replay["gaf_exponent"])
    capital = Decimal(replay["capital_rate"])
    # Decimal power avoids platform-dependent binary drift in row-level exports.
    # The fixed-point per-case term retains 23 fractional places for aggregation.
    cap_delta = capital * (alternate**exponent - corrected**exponent)
    db.execute("INSERT INTO claims_rule VALUES (" + ",".join("?" * 21) + ")", [
        evidence["fy"], rates["ccn"], evidence["report"], "az", 15, 23,
        evidence["oig_estimated_avoided_base_payments"], evidence["all_wages_and_related_over"],
        evidence["all_hours_over"], Decimal(rates["initial"]["index"]), corrected, alternate,
        "rates", "CMS-1694-CN Tables 1A - 1E.txt", 5, 20, Decimal(replay["labor_rate"]),
        capital, exponent, cap_delta, replay["scope"] + " " + evidence["limit"]])


def _check(db, evidence):
    """Compare the SQL calculation with the pinned Python reconstruction."""
    counts = dict(db.execute("SELECT decision, count(*) FROM claims_payment GROUP BY decision").fetchall())
    need(counts == {"modeled": 54, "off_floor": 9, "no_impact": 3}, "Arizona coverage changed")
    missing = [k for k, in db.execute("""
        SELECT ccn FROM claims_payment WHERE decision='no_impact' ORDER BY ccn""").fetchall()]
    need(missing == evidence["published"]["impact_unmatched"], "Unmatched Arizona CCN drift")
    links, total = db.execute("""
        SELECT count(*), sum(p.cases) FROM claims_payment p JOIN claims_volume v USING (ccn, rate_fy)
        WHERE p.volume_fy=v.volume_fy AND p.initial_index=v.initial_index
          AND p.corrected_index=v.corrected_index AND p.geography=v.geography AND p.fips=v.fips
          AND (p.decision <> 'modeled' OR p.effective_area=v.post_area)""").fetchone()
    need((links, total) == (63, 155334), "Impact link or volume reconciliation failed")
    replay = evidence["replay"]
    groups = {}
    for ccn, category, rule_row, impact_row, cases, cmi in db.execute("""
            SELECT ccn, category, table2_row, impact_row, cases, tacmiv36
            FROM claims_payment WHERE decision='modeled' ORDER BY ccn""").fetchall():
        item = replay["inputs"][ccn]
        need((rule_row, impact_row, cases, cmi) == (item["table2_row"], item["impact_row"],
             item["cases"], Decimal(item["tacmiv36"])), "Impact source or row drift for " + ccn)
        groups.setdefault(category, []).append(ccn)
    need(set(groups) == {"geographic_rural", "redesignated_rural", "urban_floor"} and
         all(evidence["published"][k+"_ccns"] == v for k, v in groups.items()), "Floor groups changed")
    results = {}
    for scenario, n, cases, weighted, op, cap, base, own, other, share in db.execute("""
            SELECT scenario, hospitals, cases, weighted_cases, operating, capital,
                   modeled_base, st_joseph, elsewhere, elsewhere_pct
            FROM claims_scenarios ORDER BY scenario""").fetchall():
        need((n, cases) == (54, 146607) and round(base, 2) == round(own+other, 2) == round(op+cap, 2),
             "Scenario subtotal reconciliation failed")
        results[scenario] = dict(hospitals=n, cases=cases, weighted_cases=str(weighted),
                                 operating=round(op), capital=round(cap), modeled_base=round(base),
                                 st_joseph=round(own), elsewhere=round(other), elsewhere_pct=f"{share:.1f}")
    baseline = results["audit_index"]
    need(baseline == dict(hospitals=54, cases=146607, weighted_cases=replay["total"]["weighted_cases"],
                          operating=replay["total"]["operating"], capital=replay["total"]["capital"],
                          modeled_base=replay["total"]["base"], st_joseph=replay["st_joseph"]["base"],
                          elsewhere=replay["elsewhere"]["base"], elsewhere_pct=replay["elsewhere_pct"]),
         "OIG replay differs from payment warehouse")
    need(results["prior_grouper"]["modeled_base"] == 11523943, "Review prior grouper sensitivity")
    return dict(coverage=counts, unmatched=missing, impact_cases=total,
                scenarios=results, audit_estimate=evidence["oig_estimated_avoided_base_payments"])


def build(db):
    """Stage source facts and scenarios. No external collection or file writes."""
    paths = {row["id"]: checked(row) for row in sources()}
    # Existing parser verifies the OIG language, correct rate cells and release
    # boundaries. Its separate Python calculation guards the new SQL results.
    evidence = audit._arizona(paths)
    _tables(db)
    _rates(db, paths["t19"])
    _volume(db, paths)
    _rule(db, evidence)
    db.execute(SQL.read_text("utf-8"))
    return _check(db, evidence)
