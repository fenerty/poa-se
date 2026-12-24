"""Package the reviewed transformations for the read-only file browser.

Run python -B -m pipeline.workspace after changing a listed file. Use
--verify to check the saved browser bundle without writing any files.
The portable builder repeats this comparison against its own selected bytes.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = "site/workspace-files.js"
PREFIX = b"window.POA_WORKSPACE = "
LANGUAGES = {".py": "Python", ".R": "R", ".sql": "DuckDB SQL"}

# The keys are also the browser's navigation order. Do not walk the project
# directory or include automatically discovered files. Every key must already
# be an individual, public artifact in the portable release.
FILES = {
    "warehouse/financial_gold.sql":
        "Compare Maine’s reported revenue with state accounts and test what changes if Bangor’s subtotal counts once.",
    "warehouse/financial_silver.sql":
        "Link financial summaries to the exact filing, worksheet, and cell for each reporting period.",
    "warehouse/financial_coverage.sql":
        "Separate exact report matches from filings with the same dates and a different report number.",
    "warehouse/financial_views.sql":
        "Follow a financial measure back to the source edition and row that supplied it.",
    "warehouse/bayonne.sql":
        "Rebuild Bayonne’s 2011 rankings, read its filings, and track charges and payments through 2024.",
    "warehouse/hospital_income.sql":
        "Match five full calendar years of claims and cost reports. Trace pandemic funding to Worksheet G-3.",
    "warehouse/markup_study.sql":
        "Switch between the published 50 and our own ranking, then compare payments for the same mix of stays.",
    "pipeline/hospital_studies.py":
        "Check the public queries, the continuity of the hospital panel, and both sides of each income statement.",
    "pipeline/markup_study.py":
        "Match Appendix A to Medicare provider IDs, audit the Worksheet C ranking, and reconcile disclosed stays.",
    "warehouse/financial_research.sql":
        "Recreate patient-care profit for ten hospitals across four file editions in the Bai and Anderson study.",
    "warehouse/inpatient_history.sql":
        "Compare reported stays with disclosed diagnosis groups and link each hospital to eligible cost reports.",
    "warehouse/inpatient_research.sql":
        "Test how weighting hospitals or stays changes the 2014 joint replacement payment estimate.",
    "warehouse/claims_bridge.sql":
        "Compare 2024 hospital totals with diagnosis groups and cost reports without duplicating payments.",
    "warehouse/claims_service.sql":
        "Prepare the 2024 inpatient service rows while preserving the hospital and diagnosis identifiers.",
    "warehouse/claims_legacy.sql":
        "Keep older federal fiscal years separate from calendar years and flag limited diagnosis coverage.",
    "warehouse/claims_payment.sql":
        "Model how the wage correction changes estimated Medicare reimbursement for Arizona hospitals.",
    "warehouse/claims_origins.sql":
        "Preserve suppressed ZIP counts and estimate where patients traveled from using Census geography.",
    "dbt/models/maine_revenue.sql":
        "Build one row per eligible Maine report and attach worksheet amounts only for exact filing matches.",
    "dbt/tests/maine_worksheet.sql":
        "Check the Maine population, revenue totals, and repeated Bangor subtotal. Each returned row is a failure.",
    "pipeline/public_warehouse.py":
        "Review public fields, keep suppressed counts missing, and verify the Parquet files the editor reads.",
    "pipeline/financial_view.py":
        "Follow the hospital selection and the dashboard numbers from the Gold tables into the briefing.",
    "pipeline/national.py":
        "Group eligible records and compare the national dashboard before and after each set of exclusions.",
    "pipeline/national_rules.py":
        "Define the focused and broader checks for unusual hospital reports.",
    "pipeline/financial.py":
        "Assemble the financial warehouse and reconcile its outputs before selecting a release.",
    "pipeline/financial_silver.py":
        "Validate report links and verify that attaching a second source preserves the financial totals.",
    "pipeline/financial_gold.py":
        "Check the ranking, the dashboard measures, and the alternative treatments of Bangor’s filing.",
    "pipeline/claims.py":
        "Build Medicare claims summaries and payment models against a specific financial release.",
    "pipeline/inpatient.py":
        "Build the multi-year inpatient tables, reconcile annual totals, and prepare the study comparison.",
    "warehouse/interval_replay.sql":
        "Model the precision of earlier hospital intervals and compare the hypothetical labels with the archive.",
    "warehouse/withdrawal_replay.sql":
        "Fit earlier intervals by measure and count changes for rates and signed excess days separately.",
    "pipeline/withdrawal.py":
        "Verify the withdrawal against September and count distinct CMS reporting IDs without publishing them.",
    "pipeline/withdrawal_order.py":
        "Test a coding hypothesis against location, provider order, and four outpatient comparisons.",
    "pipeline/interval_width.R":
        "Compare simulated interval widths with CMS, before and after adding low-volume hospitals.",
    "pipeline/roster.R":
        "Put low-volume hospitals back in provider order and test 1 to 24 simulated cases per entry.",
    "pipeline/interval_join.R":
        "Reconstruct the two hospital joins in base R and compare simulated bounds with the published intervals.",
    "pipeline/interval_replay.py":
        "Verify both sides of every label change before publishing the six aggregate scenarios.",
    "pipeline/interval_order.py":
        "Test whether assigning uncertainty by rank can reproduce the pattern in the withdrawn intervals.",
    "warehouse/medicare_checks.sql":
        "Audit the withdrawn intervals, change the enrollment baseline, and rank spending before and after standardization.",
    "pipeline/benchmark.py":
        "Match hospital reporting windows across CMS archives and retain each comparison’s publication status.",
    "pipeline/enrollment.py":
        "Reconcile monthly Original Medicare, Medicare Advantage, and other plan counts by benefit.",
    "pipeline/geography.py":
        "Validate residence-based Medicare spending and utilization for the all-age population.",
    "warehouse/joint_activity.sql":
        "Separate facility stays, fracture coding, and outpatient procedures. Keep overlapping geography levels apart.",
    "pipeline/outpatient.py":
        "Trace each national or state estimate to its CMS file and check for suppressed counts.",
    "pipeline/psps.py":
        "Compare professional billing across inpatient hospitals, outpatient departments, and surgery centers.",
    "pipeline/study_years.py":
        "Recalculate the DRG 470 payment gap for each fiscal and calendar year, then give both groups the same state mix.",
    "tests/test_public_warehouse.py":
        "Check the public Parquet tables, test excluded fields, and verify suppression and reconciliation.",
    "tests/test_financial_gold.py":
        "Test the Maine ranking, the two sensitivity calculations, and the checks against false reversals.",
    "tests/test_inpatient.py":
        "Check the historical releases and verify the payment comparison from the published study.",
}


def build(assets):
    """Use exactly the packaged UTF-8 bytes, including their line endings."""
    files = []
    for path, purpose in FILES.items():
        if path not in assets:
            raise ValueError("Missing public workspace source " + path)
        raw = assets[path]
        language = "dbt SQL" if path.startswith("dbt/") else LANGUAGES[Path(path).suffix]
        files.append(dict(path=path, purpose=purpose, language=language, bytes=len(raw),
                          sha256=sha256(raw).hexdigest(), text=raw.decode("utf-8")))
    # A local script works even under file://. The file contents are JSON
    # strings, never evaluated as code or interpreted as markup by the reader.
    payload = json.dumps(files, indent=2, ensure_ascii=True).replace("<", r"\u003c")
    return PREFIX + payload.encode("ascii") + b";\n"


def verify_public(assets):
    """Reject stale text, stale hashes, extra files, and unshipped sources."""
    expected = build(assets)
    if assets.get(OUTPUT) != expected:
        raise ValueError("Project files differ from the selected sources. Rebuild with python -B -m pipeline.workspace")
    return sha256(expected).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Compare the current source bundle without writing.")
    args = parser.parse_args()
    assets = {}
    for path in FILES:
        source = ROOT / path
        if source.resolve() != source or source.is_symlink():
            raise ValueError("Unexpected workspace source path " + path)
        assets[path] = source.read_bytes()
    output = ROOT / OUTPUT
    if not args.verify:
        temporary = output.with_suffix(".js.tmp")
        temporary.write_bytes(build(assets))
        temporary.replace(output)
    assets[OUTPUT] = output.read_bytes()
    digest = verify_public(assets)
    print(f"{OUTPUT} · {len(FILES)} files · {len(assets[OUTPUT]):,} bytes · SHA-256 {digest}")


if __name__ == "__main__":
    main()
