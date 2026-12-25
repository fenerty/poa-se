"""Bind the successful local dbt build to a read-only replay on Pages."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

if __package__:
    from . import financial_receipt
else:
    import financial_receipt

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = "site/dbt-replay.js"
FINANCE = "site/financial-release.js"
MODEL = "dbt/models/maine_revenue.sql"
TEST = "dbt/tests/maine_worksheet.sql"
SOURCES = (MODEL, TEST, "dbt/dbt_project.yml", "dbt/profiles.yml")
PREFIX = b"window.POA_DBT = "
# Review the generated statement and rerun both the passing and failing cases
# before changing this pin. No build machine state travels with the statement.
REVIEWED_SHA256 = "7f0b4ed2462fb14b4d6d5ab1319e97dc958c58e97868164d150375249b0af187"


def source_hash(assets):
    return sha256(b"".join(sha256(assets[name]).digest() for name in SOURCES)).hexdigest()


def verify_public(assets):
    """Check the exact source, release, and SQL without a dbt installation."""
    raw = assets[OUTPUT]
    if sha256(raw).hexdigest() != REVIEWED_SHA256:
        raise ValueError("Changed dbt replay")
    replay = json.loads(raw[len(PREFIX):-2])
    if replay["source_sha256"] != source_hash(assets):
        raise ValueError("Changed dbt project or SQL source")
    if replay["release"] != financial_receipt.decode(assets[FINANCE])["id"]:
        raise ValueError("Different financial release for dbt replay")
    return replay["release"]


def map_once(sql, before, after):
    if sql.count(before) != 1:
        raise ValueError("Review the changed dbt relation mapping")
    return sql.replace(before, after)


def build(target, assets):
    """Use the compiled SELECTs from one dbt build, never the DDL wrappers."""
    manifest = json.loads((target / "manifest.json").read_bytes())
    run = json.loads((target / "run_results.json").read_bytes())
    meta = manifest["metadata"]
    if (run["args"]["which"] != "build" or meta["adapter_type"] != "duckdb"
            or meta["project_name"] != "poa_se" or not meta["invocation_id"]
            or any(meta[k] != run["metadata"][k] for k in ("invocation_id", "dbt_version"))):
        raise ValueError("Expected matching artifacts from one DuckDB dbt build")
    results = {row["unique_id"]: row for row in run["results"]}
    model_id, test_id = "model.poa_se.maine_revenue", "test.poa_se.maine_worksheet"
    if (len(run["results"]) != 2 or set(results) != {model_id, test_id}
            or results[model_id]["status"] != "success" or results[test_id]["status"] != "pass"
            or results[test_id]["failures"] != 0
            or manifest["nodes"][test_id]["depends_on"]["nodes"] != [model_id]):
        raise ValueError("Expected one successful Maine model and zero failing test rows")

    def compiled(key, path):
        node = manifest["nodes"][key]
        text = (target / "compiled/poa_se" / path.removeprefix("dbt/")).read_text(encoding="utf-8")
        if (node["raw_code"] != assets[path].decode().replace("\r\n", "\n").strip()
                or text != node["compiled_code"] or text != results[key]["compiled_code"]):
            raise ValueError("Stale or inconsistent dbt compilation for " + path)
        return text

    release = financial_receipt.decode(assets[FINANCE])["id"]
    model = compiled(model_id, MODEL)
    for name in ("financial_reports", "financial_pairs", "financial_cells"):
        model = map_once(model, f"read_parquet('../data/financial/{release}/{name}.parquet')",
                         "warehouse." + name)
    test = map_once(compiled(test_id, TEST), '"memory"."main"."maine_revenue"', "maine_revenue")
    # Preserve every failure row. The model and test each retain their own WITH.
    sql = f"WITH maine_revenue AS (\n{model}\n)\nSELECT * FROM (\n{test}\n) AS failing_rows"
    payload = dict(release=release, dbt_version=meta["dbt_version"], source_sha256=source_hash(assets), sql=sql)
    return PREFIX + financial_receipt.pack(payload).replace(b"<", b"\\u003c") + b";\n"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--target", type=Path, help="Target directory from dbt build")
    cli.add_argument("--verify", action="store_true", help="Check the selected replay without writing")
    args = cli.parse_args()
    if not args.target and not args.verify:
        cli.error("Supply --target to rebuild or --verify to check the selected replay")
    assets = {path: (ROOT / path).read_bytes() for path in (*SOURCES, FINANCE)}
    output = ROOT / OUTPUT
    raw = build(args.target, assets) if args.target else output.read_bytes()
    print(f"{OUTPUT} · {len(raw):,} bytes · SHA-256 {sha256(raw).hexdigest()}")
    verify_public({**assets, OUTPUT: raw})
    if args.verify:
        if output.read_bytes() != raw:
            raise ValueError("dbt replay differs from the selected build")
    else:
        temporary = output.with_suffix(".js.tmp")
        temporary.write_bytes(raw)
        temporary.replace(output)


if __name__ == "__main__":
    main()
