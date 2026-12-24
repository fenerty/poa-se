"""Which hospital records can anyone query from a browser?

Build a separate, field-reviewed publication from immutable releases.
The only publishable objects are the approved manifest and its exact shards.
Neither a directory walk nor the set of DuckDB views selects what goes live.
Building requires the private releases. Verifying an export needs only Python.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "data/public-warehouse"
RELEASES = dict(financial="594e952b3ec457b4", claims="ea7a36c7fa228737", release="fe51b73094277b21")
# Review this independently of the candidate. The manifest binds the schema,
# sample rows, parents, and SHA-256 digest of every content-addressed file.
MANIFEST_SHA256 = "fb3460f5a06732e1470736b20c3c9f8fe5466a3b668f0545db2d2aa4388c1c42"

# Positive list of public fields. See docs/public-fields.md for the audit.
# Selecting by name also prevents excluded columns reaching Parquet metadata
# (e.g., column statistics), previews, or the browser's information schema.
FIELDS = {
    "medicare_enrollment": ("year month geo_level state fips geography total original ma_other total_a "
                            "original_a ma_other_a total_b original_b ma_other_b total_ab original_ab "
                            "ma_other_ab source_row"),
    "medicare_geography": ("year geo_level geography fips beneficiaries actual_total standardized_total "
                           "actual_pc standardized_pc ip_actual_pc ip_standardized_pc ip_stays_per_1000 "
                           "op_actual_pc op_standardized_pc op_visits_per_1000 asc_actual_pc "
                           "asc_standardized_pc asc_events_per_1000 source_row"),
    "quality_intervals": ("revision source_file source_row measure period_start period_end cases score "
                          "low_estimate high_estimate comparison footnote august_row interval_status"),
    "quality_national": ("revision source_file source_row measure period_start period_end national_rate "
                         "better same worse too_few"),
    "inpatient_geo": "year geo_level fips geography drg discharges avg_charge avg_total avg_medicare source_row",
    "outpatient_geo": ("year geo_level fips geography service_level hcpcs apc beneficiaries services "
                       "service_charge service_allowed service_payment source_row"),
    "outpatient_provider": ("year ccn state apc beneficiaries services service_charge service_allowed "
                            "service_payment source_row"),
    "joint_activity": "year geo_level fips geography setting code units unit_payment source_row",
    "claims_psps": "year hcpcs setting submitted cells suppressed denied denied_suppressed sensitivity source_sha",
    "financial_reports": (
        "file_year source_sha csv_record report_id ccn hospital city state zip county kind control "
        "rural_urban starts ends revenue expense service_income other_income other_expense "
        "net_income charity_cost uncompensated_cost beds days domestic full_reports disposition"
    ),
    "financial_statements": (
        "year report ccn begin end status processed rpt_row name city state gross allowances net "
        "expenses service other_income other_expense income beds patient_days charges edition"
    ),
    "financial_pairs": (
        "file_year ccn starts ends atlas_id csv_record statement_id rpt_row disposition revenue net "
        "expense expenses service_income service net_income income pairing service_fields_differ "
        "net_income_differs edition decision source_sha csv_row rpt_member statement_sha"
    ),
    "financial_cells": (
        "edition report worksheet line col amount member source_row"
    ),
    "financial_history": (
        "edition report worksheet line col amount member source_row"
    ),
    "financial_exhibit": (
        "exhibit_row ccn name state beds published_dollars source_id pdf_page doi"
    ),
    "financial_research_editions": (
        "edition edition_order source_id archive_reports rpt_member nmrc_member modified "
        "captured_at url sha256"
    ),
    "financial_research_reports": (
        "edition report ccn period_start period_end rpt_row status processed beds beds_row"
    ),
    "financial_dashboard": (
        "file_year kind region reports same_id different_id service_losses net_losses revenue "
        "expense service_income net_income pooled_margin"
    ),
    "financial_comparisons": (
        "file_year kind region reports different_id changed atlas_revenue atlas_service_income "
        "atlas_margin statement_revenue statement_service_income statement_margin reversal"
    ),
    "financial_ranking": (
        "rank publisher_id ccn label published_revenue state_revenue atlas_id statement_id starts "
        "ends csv_record rpt_row summary_row discharges beds state_b_page state_a_page"
    ),
    "financial_maine": (
        "scenario reports revenue expense service_income service_losses pooled_margin report "
        "repeated first_row second_row"
    ),
    "financial_replication": (
        "edition edition_order exhibit_row ccn name state beds period_start period_end report "
        "rpt_row status processed published_dollars gross deductions net expenses service "
        "appropriations net_row expenses_row appropriations_row profit matches"
    ),
    "claims_provider": (
        "year ccn name state city beneficiaries discharges covered_days days medicare total_payment "
        "charges source_row"
    ),
    "claims_service": (
        "year ccn name state city zip state_fips ruca ruca_desc drg drg_desc discharges "
        "avg_medicare avg_total avg_charge source_row"
    ),
    "claims_service_summary": (
        "year ccn name state drgs discharges avg_medicare avg_total avg_charge medicare_weighted "
        "total_weighted charge_weighted"
    ),
    "claims_utilization": (
        "file_year report_id ccn starts ends source_sha csv_row title_xviii all_discharges "
        "title_xviii_days all_days inpatient_charges inpatient_revenue"
    ),
    "claims_periods": (
        "series ccn observation_year first_day last_day file_year report_id starts ends disposition "
        "overlap_days aligned exact_candidates"
    ),
    "claims_finance": (
        "year ccn name state city beneficiaries discharges covered_days days medicare total_payment "
        "charges source_row avg_medicare visible_cases drgs medicare_weighted visible_avg_medicare "
        "detail_status coverage origin_disclosed origin_hidden origin_mapped origin_poverty_pct "
        "report_id starts ends csv_row worksheet_status net_patient_revenue expense service_income "
        "title_xviii all_discharges inpatient_charges inpatient_revenue fiscal_status"
    ),
    "claims_common": (
        "pair left_ccn right_ccn year drg drg_desc left_row right_row left_cases right_cases "
        "left_mean right_mean pooled_cases pooled_weight"
    ),
    "claims_mix": (
        "pair left_ccn right_ccn year groups_shared stage basis left_cases right_cases left_payment "
        "right_payment gap left_share right_share"
    ),
    "claims_origins_zip": (
        "calendar_year ccn zip source_row suppressed cases days charges"
    ),
    "claims_origins_counties": (
        "calendar_year fips state county poverty_pct uninsured_pct unemployment_pct poverty_lower "
        "poverty_upper uninsured_moe saipe_row sahie_row laus_row"
    ),
    "claims_origins_tracts": (
        "geography_year zip tract fips relationship_row population_row population part_land "
        "tract_land estimated_population"
    ),
    "claims_origins_weights": (
        "geography_year zip fips intersections estimated_population weight"
    ),
    "claims_origins_contributions": (
        "calendar_year ccn zip source_row fips weight usable mapped_cases reason"
    ),
    "claims_origins_summary": (
        "calendar_year ccn zip_rows disclosed_rows suppressed_rows disclosed_cases disclosed_days "
        "disclosed_charges first_row last_row mapped_cases unmapped_cases mapped_share poverty_pct "
        "uninsured_pct unemployment_pct hidden_mapped_rows poverty_min_pct poverty_max_pct "
        "uninsured_min_pct uninsured_max_pct unemployment_min_pct unemployment_max_pct"
    ),
    "claims_rates": (
        "ccn rate_fy edition source_id table2_member table2_row table3_member table3_row rural_row "
        "geography designation effective_area fips redesignated area_floor hourly_wage wage_index "
        "rural_index"
    ),
    "claims_volume": (
        "ccn name rate_fy volume_fy volume_as_of source_id impact_member impact_row "
        "initial_impact_member initial_impact_row mirror_source_id nber_row dictionary_member "
        "bills_definition_row tacmiv35_definition_row tacmiv36_definition_row geography post_area "
        "fips initial_index corrected_index cases tacmiv35 tacmiv36 initial_tacmiv35 "
        "initial_tacmiv36"
    ),
    "claims_rule": (
        "rate_fy audit_ccn audit_report audit_source_id audit_page method_page audit_estimate "
        "wages_over hours_over initial_index corrected_index counterfactual_index rates_source_id "
        "rates_member labor_row capital_row labor_rate capital_rate gaf_exponent capital_per_weight "
        "scope"
    ),
    "claims_payment": (
        "ccn name rate_fy volume_fy volume_as_of initial_index corrected_index geography "
        "designation effective_area impact_post_area fips table2_row table3_row rural_row "
        "initial_table2_row impact_row initial_impact_row nber_row cases tacmiv36 tacmiv35 decision "
        "category labor_rate capital_rate gaf_exponent counterfactual_index capital_per_weight "
        "weighted_cases prior_weighted_cases operating capital modeled_base"
    ),
    "claims_scenarios": (
        "scenario grouper hospitals cases weighted_cases operating capital modeled_base st_joseph "
        "elsewhere elsewhere_pct audit_estimate difference_from_rounded_audit"
    ),
    "claims_volume_check": (
        "ccn cases modeled_base impact_row tacmiv36 file_year report_id csv_row source_sha starts "
        "ends title_xviii disposition report_base"
    ),
    "claims_legacy_national": (
        "fiscal_year starts ends drg_scope drg drg_desc discharges avg_charge avg_total "
        "avg_medicare edition member source_row"
    ),
    "claims_legacy_service": (
        "fiscal_year starts ends drg_scope drg drg_desc discharges avg_charge avg_total "
        "avg_medicare edition member source_row raw_ccn name city state hrr ccn zip"
    ),
    "inpatient_provider": (
        "year ccn name state city beneficiaries discharges medicare total_payment charges "
        "source_row"
    ),
    "inpatient_service": (
        "year ccn state drg drg_desc discharges avg_medicare avg_total avg_charge source_row"
    ),
    "inpatient_finance": (
        "year ccn name state city beneficiaries discharges medicare total_payment charges "
        "source_row avg_medicare drgs visible_cases visible_avg_medicare detail_status coverage "
        "report_id starts ends csv_row worksheet_status title_xviii all_discharges "
        "net_patient_revenue expense service_income fiscal_status"
    ),
    "inpatient_year": (
        "year providers discharges disclosed net_gap medicare total_payment charges "
        "missing_payments priced_cases payment_per_discharge no_detail review aligned offsets "
        "unavailable equal_counts"
    ),
    "inpatient_common": (
        "pair left_ccn right_ccn year drg drg_desc left_row right_row left_cases right_cases "
        "left_mean right_mean pooled_cases pooled_weight"
    ),
    "inpatient_mix": (
        "pair left_ccn right_ccn year groups_shared stage basis left_cases right_cases left_payment "
        "right_payment gap left_share right_share"
    ),
    "inpatient_study": (
        "period ccn state discharges avg_medicare avg_charge source_row starts ends file_year "
        "report_id csv_row revenue service_income"
    ),
    "inpatient_results": (
        "period cutoff cohort low_volume hospitals cases hospital_mean stay_mean mean_charge "
        "matched service_margin"
    ),
    "inpatient_sensitivity": (
        "period cohort cutoff low_hospitals high_hospitals low_cases high_cases low_margin "
        "high_margin weighting low_mean high_mean gap round_first unrounded"
    ),
}
OMITTED = {
    "financial_cells": {"text_value"},
    "financial_history": {"text_value"},
    "claims_service": {"street"},
    "claims_legacy_service": {"street", "raw_zip"},
}
# The string partition values are deliberately the warehouse editions. Do
# not conflate a cost report's file year with a provider's fiscal period.
PARTITIONS = {
    "inpatient_geo": ("year", list(range(2013, 2025))),
    "outpatient_geo": ("year", list(range(2015, 2025))),
    "outpatient_provider": ("year", list(range(2015, 2025))),
    "financial_cells": ("edition", [
        f"cms-{year}" if 2012 <= year <= 2015 else f"hcris-{year}" for year in range(2011, 2025)
    ]),
    "inpatient_service": ("year", list(range(2013, 2025))),
    "claims_legacy_service": ("fiscal_year", list(range(2011, 2018))),
}

NOTES = {
    "drg": "Medicare Severity Diagnosis Related Group. Preserve leading zeros and check the edition.",
    "drg_desc": "Published MS-DRG label in this edition.",
    "discharges": "Stays. A person can contribute multiple stays.",
    "avg_medicare": "Mean Medicare payment per discharge in dollars.",
    "avg_charge": "Mean billed charge per discharge in dollars.",
    "avg_total": "Mean total payment per discharge in dollars.",
    "source_sha": "SHA-256 of the parent source file.",
    "csv_record": "Source record number, excluding the header.",
    "csv_row": "Source row number, including the header.",
    "file_year": "CMS summary file year. Compare actual reporting dates before joining.",
    "fiscal_year": "Federal fiscal year ending September 30.",
    "edition": "Source edition. Keep distinct versions separate.",
    "report": "CMS cost report number within its source edition.",
    "amount": "Reported worksheet value. Text-only rows retain the coordinates and a null amount.",
    "mapped_cases": "Estimated discharge equivalents allocated from disclosed ZIP counts only.",
    "origin_hidden": "Number of provider ZIP rows with suppressed counts.",
    "state_revenue": "Net patient revenue from state accounts for the two Maine leaders.",
    "published_revenue": "Net patient revenue used in the published ranking.",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_suppression(db):
    """Protect source suppression and its downstream county allocations."""
    for name in ("claims_service", "claims_provider", "inpatient_provider", "inpatient_service",
                 "claims_legacy_service", "claims_legacy_national"):
        columns = ["discharges"] + (["beneficiaries"] if name.endswith("_provider") else [])
        for col in columns:
            # Some provider-years disclose stays but withhold distinct beneficiaries.
            hidden = 20 if (name, col) == ("inpatient_provider", "beneficiaries") else 0
            counts = db.sql(f"SELECT count_if({col} IS NULL), count_if({col} < 11) FROM {name}")
            require(counts.fetchone() == (hidden, 0), f"Review suppression of {name}.{col}")

    coverage = db.sql("""
        SELECT count_if(suppressed), count_if(NOT suppressed), sum(cases),
            count_if(suppressed IS NULL OR
                (suppressed AND (cases IS NOT NULL OR days IS NOT NULL OR charges IS NOT NULL)) OR
                (NOT suppressed AND (cases IS NULL OR cases < 11 OR days IS NULL OR charges IS NULL)))
        FROM claims_origins_zip
    """).fetchone()
    require(coverage == (1_009_706, 146_995, 13_512_386, 0), "Review CMS ZIP suppression")
    # More than one county can receive a share of a ZIP. Its weight is a
    # geographic lookup. Allocating even one hidden amount would fail here.
    allocations = db.sql("""
        SELECT count(*), count_if(z.suppressed), count_if(z.suppressed AND a.mapped_cases IS NOT NULL)
        FROM claims_origins_contributions a
        JOIN claims_origins_zip z USING (calendar_year, ccn, source_row)
    """).fetchone()
    require(allocations == (1_573_799, 1_369_864, 0), "Review ZIP allocations")


def checked_sources(db):
    """Validate the selected release chain, including all original Parquet hashes."""
    from pipeline import benchmark, claims, financial, inpatient, outpatient

    key, history = inpatient.attach(db)
    require(dict(release=key, financial=history["financial"], claims=history["claims"]) == RELEASES,
            "Review the fields and suppression in the newly selected releases")
    products = {}
    for family, module in (("financial", financial), ("claims", claims), ("release", inpatient)):
        version = RELEASES[family]
        manifest = history if module is inpatient else module.validate(module.HOME / version, version)
        for name, receipt in manifest["tables"].items():
            require(name not in products, "Duplicate warehouse name")
            products[name] = (version, receipt["rows"])
    # These independent CMS files have their own receipt. Never rewrite the
    # original three releases or alter the historical study population.
    for name, count in outpatient.attach(db).items():
        require(name not in products, "Duplicate setting table")
        products[name] = (outpatient.edition(), count)
    for name, count in benchmark.attach(db).items():
        require(name not in products, "Duplicate Medicare evidence table")
        products[name] = (benchmark.edition(), count)
    require(products.keys() == FIELDS.keys(), "Review changed warehouse tables")
    check_suppression(db)
    return products


def projection(name, columns):
    """Require an explicit publication decision even for an unused new field."""
    selected = FIELDS[name].split()
    withheld = OMITTED.get(name, set())
    require(not withheld.intersection(selected) and set(columns) == set(selected) | withheld
            and len(selected) == len(set(selected)), "Review changed fields in " + name)
    return ", ".join(f'"{col}"' for col in selected)


def export(db, stage, name, select, partition, value):
    """Re-encode each part independently and compare every typed row, including duplicates."""
    output = stage / "part.parquet"
    stem = name
    if partition:
        year = int(str(value)[-4:])
        stem += f"-{year}"
        # The only values in this SQL come from PARTITIONS above.
        select += f' WHERE "{partition}" = {value!r}'
    query = db.sql(select)
    query.write_parquet(str(output), compression="zstd", row_group_size=65_536)
    result = db.read_parquet(str(output))
    require((result.columns, result.types) == (query.columns, query.types), "Type drift in " + stem)
    # Both scans follow immutable Parquet order with a single DuckDB thread.
    # A positional comparison avoids a large hash aggregation on the ZIP tables.
    result.create_view("exported_part", replace=True)
    count, differences = db.sql(f"""
        SELECT count(*), count_if(source_record IS DISTINCT FROM exported)
        FROM ({select}) AS source_record POSITIONAL JOIN exported_part AS exported
    """).fetchone()
    require(count and not differences, "Changed values in " + stem)
    digest = sha256(output.read_bytes()).hexdigest()
    filename = f"{stem}-{digest[:16]}.parquet"
    output.rename(stage / filename)
    part = dict(name=filename, sha256=digest, bytes=(stage / filename).stat().st_size, rows=count)
    if partition:
        part.update(year=year, value=value)
    return part


def build(stage):
    """Create a candidate in an isolated directory without changing publication."""
    import duckdb
    from pipeline import local_workspace as workspace

    with duckdb.connect() as db:
        db.execute("SET threads=1; SET TimeZone='UTC'; SET preserve_insertion_order=true")
        products = checked_sources(db)
        require(products.keys() == workspace.TABLES.keys(), "Review table lineage")
        tables = []
        for name, (release, count) in sorted(products.items()):
            fields = projection(name, db.table(name).columns)
            select = f"SELECT {fields} FROM {name}"
            partition, values = PARTITIONS.get(name, (None, [None]))
            files = [export(db, stage, name, select, partition, v) for v in values]
            require(sum(f["rows"] for f in files) == count, "Incomplete projection of " + name)

            # The metadata and sample records come from the public copy alone.
            first = db.read_parquet(str(stage / files[0]["name"]))
            notes = {**workspace.NOTES, **NOTES}
            if name == "claims_psps":
                notes.update(suppressed="Number of cells withholding submitted services.",
                             setting="Professional place of service group. Never add to facility units.")
            if "zip" in first.columns:
                notes["zip"] = ("Approximate Census ZIP Code Tabulation Area."
                                if name in ("claims_origins_weights", "claims_origins_tracts")
                                else "Residence ZIP in the Hospital Service Area summary."
                                if name.startswith("claims_origins_") else "Hospital ZIP code.")
            columns = [[c, str(t), notes.get(c, c.replace("_", " ").capitalize())]
                       for c, t in zip(first.columns, first.types)]
            grain, parents = workspace.TABLES[name]
            table = dict(schema="warehouse", name=name, columns=columns, count=count,
                         rows=workspace._result(first, 5)["rows"], description=grain + ".",
                         grain=grain, parents=["warehouse." + p for p in parents.split()],
                         release=release, source=f"Public projection of {name} · {release}",
                         href="../docs/public-fields.md", files=files, bytes=sum(f["bytes"] for f in files))
            if partition:
                table["partition"] = partition
            tables.append(table)
    manifest = dict(**RELEASES, settings=products["joint_activity"][0],
                    evidence=products["quality_intervals"][0], tables=tables)
    (stage / "manifest.json").write_bytes(workspace.encode(manifest) + b"\n")
    return manifest


def read_file(folder, name):
    """Allow only regular files directly beneath the verified export folder."""
    file = folder / name
    require(file.resolve() == file and file.parent == folder and file.is_file(),
            "Missing or redirected public asset " + name)
    return file.read_bytes()


def assets():
    """Return only independently pinned public bytes, ignoring unrelated files."""
    data = read_file(HOME, "manifest.json")
    require(sha256(data).hexdigest() == MANIFEST_SHA256, "Unreviewed public warehouse manifest")
    manifest = json.loads(data)
    require(all(manifest[k] == v for k, v in RELEASES.items()), "Unexpected release IDs")
    require([t["name"] for t in manifest["tables"]] == sorted(FIELDS), "Unexpected table selection")
    public = {"manifest.json": data}
    for table in manifest["tables"]:
        name = table["name"]
        require([c[0] for c in table["columns"]] == FIELDS[name].split(), "Unexpected columns in " + name)
        for part in table["files"]:
            filename = part["name"]
            require(filename not in public and re.fullmatch(r"[a-z_]+(?:-\d{4})?-[a-f0-9]{16}\.parquet", filename),
                    "Unexpected Parquet name")
            raw = read_file(HOME, filename)
            require(sha256(raw).hexdigest() == part["sha256"] and len(raw) == part["bytes"],
                    "Changed Parquet bytes in " + name)
            public[filename] = raw
    return public


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Replay the export without replacing it.")
    args = parser.parse_args()
    if not args.verify:
        HOME.mkdir(exist_ok=True)
    require(HOME.resolve() == HOME and HOME.is_dir(), "Missing or redirected export directory")
    with TemporaryDirectory(dir=HOME, prefix=".stage-") as stage:
        folder = Path(stage)
        manifest = build(folder)
        receipt = folder / "manifest.json"
        digest = sha256(receipt.read_bytes()).hexdigest()
        tables = manifest["tables"]
        print(len(tables), "tables,", sum(t["count"] for t in tables), "rows,",
              sum(len(t["files"]) for t in tables), "files,", sum(t["bytes"] for t in tables), "bytes")
        print("Manifest SHA-256", digest)
        require(digest == MANIFEST_SHA256, "Review the regenerated fields, rows, and hashes before repinning")
        if not args.verify:
            # Change the manifest last. A failed build leaves the old selection usable.
            for table in tables:
                for part in table["files"]:
                    (folder / part["name"]).replace(HOME / part["name"])
            receipt.replace(HOME / receipt.name)
        assets()


if __name__ == "__main__":
    main()
