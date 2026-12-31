"""Publish only the IDs, statuses, and durations from a reviewed Maine Jobs exercise."""
from datetime import datetime, timezone
from hashlib import sha256
import json

if __package__:
    from . import dbt_replay
else:
    import dbt_replay

OUTPUT = "site/maine-job-record.js"
PREFIX = b"window.POA_MAINE_RECORD = "
RELEASE = "594e952b3ec457b4"
REVISION = "41f685f8ecaf4c1f7fd6705d7b987de1a53be054"
PROJECT_SHA256 = "39d97a54b4498aea593ad2cbe8a94d59fad2bd59040d8e8c2d79b2026b4bb9c0"
SQL_SHA256 = "c44d2a7ccdd22e43b9969e7d5be9b8f9a631a804954a8a48265d441116db9675"
RECORD_SHA256 = "b04f9cf51f3d861de21b84e296f616fafd70ce43dea2d290eb24c5cb230dce07"


def _reviewed_sql(assets):
    if dbt_replay.verify_public(assets) != RELEASE:
        raise ValueError("Maine job recorded for a different financial release")
    sql = json.loads(assets[dbt_replay.OUTPUT][len(dbt_replay.PREFIX):-2])["sql"]
    if sha256(sql.encode()).hexdigest() != SQL_SHA256:
        raise ValueError("Maine job recorded for different dbt SQL")
    return sql


def build(project, assets):
    """Rebuild from the original saved project bytes. Never publish the project itself."""
    if sha256(project).hexdigest() != PROJECT_SHA256:
        raise ValueError("Unreviewed Maine workspace history")
    saved = json.loads(project)
    model, test = (view["sql"].strip() for view in saved["views"])
    model = model.replace("bronze.", "warehouse.")
    test = test.replace("silver.maine_revenue", "maine_revenue")
    if _reviewed_sql(assets) != f"WITH maine_revenue AS (\n{model}\n)\nSELECT * FROM (\n{test}\n) AS failing_rows":
        raise ValueError("Restored Maine workspace differs from the dbt replay")

    passed, partial, failed = saved["jobs"]["runs"][:3]
    if partial["name"] != "Repair of " + failed["id"]:
        raise ValueError("Unrelated Maine repair")
    runs = {}
    for label, run in (("passed", passed), ("partial", partial), ("failed", failed)):
        tasks = []
        for task in run["tasks"]:
            status = task["status"]
            if status == "skipped" and task.get("detail") == "Reused successful validation from the original run.":
                status = "reused"
            tasks.append(dict(status="passed" if status == "succeeded" else status, ms=task["durationMs"]))
        runs[label] = dict(id=run["id"], ms=run["durationMs"], tasks=tasks)
    date = datetime.fromtimestamp(passed["startedAt"] / 1000, timezone.utc).date().isoformat()
    record = dict(release=RELEASE, revision=REVISION, date=date, runs=runs)
    return PREFIX + json.dumps(record, separators=(",", ":")).encode() + b";\n"


def verify_public(assets):
    """Verify the selected recording independently of private inputs or the current editor version."""
    _reviewed_sql(assets)
    if sha256(assets[OUTPUT]).hexdigest() != RECORD_SHA256:
        raise ValueError("Changed Maine job recording")
    return RELEASE
