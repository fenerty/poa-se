"""Verify the official datavibes CLI against a private copy of the Maine build."""
from hashlib import file_digest
import json
from pathlib import Path
import shutil
import subprocess

from . import dbt_replay, financial_receipt

ROOT = Path(__file__).resolve().parents[1]
TABLES = ("financial_reports", "financial_pairs", "financial_cells")
MODEL = "silver.maine_revenue"
EXCEPTIONS = "gold.maine_worksheet_exceptions"
TEST = "maine_worksheet"


def _call(cli, project, command, *flags, passing=True):
    # Inherit DV_BROWSER when set. Never print subprocess diagnostics, SQL,
    # paths, or dbt artifacts, even for a failed or timed-out control.
    try:
        process = subprocess.run(
            ["node", str(cli.resolve()), command, ".", *flags, "--json"],
            cwd=project, capture_output=True, timeout=120, check=False,
        )
        result = json.loads(process.stdout)
    except subprocess.TimeoutExpired:
        raise ValueError(f"datavibes {command} timed out") from None
    except (OSError, ValueError):
        raise ValueError(f"datavibes {command} did not return a JSON report") from None
    if (not isinstance(result, dict) or result.get("ok") is not passing
            or process.returncode != (0 if passing else 1)):
        raise ValueError(f"Unexpected datavibes {command} outcome")
    return result


def _stage(project, target):
    # The caller already verified the fresh dbt target. Check the copies of
    # the three input files against the same release used by the SQL replay.
    assets = {name: (ROOT / name).read_bytes()
              for name in (*dbt_replay.SOURCES, dbt_replay.FINANCE, dbt_replay.OUTPUT)}
    release = dbt_replay.verify_public(assets)
    tables = financial_receipt.decode(assets[dbt_replay.FINANCE])["manifest"]["tables"]
    (project / "target").mkdir()
    for name in ("manifest.json", "run_results.json"):
        shutil.copyfile(target / name, project / "target" / name)
    (project / "data").mkdir()
    inputs, mapping = [], {}
    for name in TABLES:
        source = f"data/financial/{release}/{name}.parquet"
        local = f"data/{name}.parquet"
        shutil.copyfile(ROOT / source, project / local)
        with (project / local).open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != tables[name]["sha256"]:
                raise ValueError("Maine import input differs from the selected financial release")
        inputs.append(dict(name=name, file=local))
        mapping["../" + source] = "bronze." + name
    manifest = dict(version=1, name="Maine worksheet", inputs=inputs)
    (project / "datavibes.json").write_text(json.dumps(manifest), encoding="utf-8")
    (project / "dbt.json").write_text(json.dumps(dict(parquet=mapping)), encoding="utf-8")


def validate(cli: Path, target: Path, scratch: Path) -> None:
    """Import a verified dbt target and exercise its test. The caller owns scratch."""
    try:
        if (ROOT / ".work").resolve() not in scratch.resolve().parents or any(scratch.iterdir()):
            raise ValueError("Use an empty private scratch directory under .work")
        project = scratch / "maine"
        project.mkdir(mode=0o700)
        _stage(project, target)
        report = _call(cli, project, "dbt", "--target", "target", "--file", "dbt.json")
        run = report.get("run")
        tasks = run.get("tasks") if isinstance(run, dict) else None
        if not isinstance(tasks, list) or not all(isinstance(t, dict) for t in tasks):
            raise ValueError("Missing datavibes import tasks")
        outputs = [(task.get("kind"), task.get("output")) for task in tasks]
        if (report.get("matchedRun") is not True or report.get("models") != 1 or report.get("tests") != 1
                or run.get("status") != "succeeded" or any(t.get("status") != "succeeded" for t in tasks)
                or ("dbt", MODEL) not in outputs or ("test", EXCEPTIONS) not in outputs):
            raise ValueError("datavibes did not run the expected Maine model and test")

        result = _call(cli, project, "validate")
        if result.get("checks") != [dict(name=TEST, passed=True)]:
            raise ValueError("The imported Maine check did not pass")

        # Change only the expected total in the isolated exceptions view.
        test = project / "dbt-import" / (EXCEPTIONS + ".sql")
        original = test.read_bytes()
        if original.count(b"6783996949") != 1:
            raise ValueError("Review the Maine revenue expectation before running the control")
        try:
            test.write_bytes(original.replace(b"6783996949", b"6783996950"))
            failed = _call(cli, project, "validate", passing=False)
            if failed.get("checks") != [dict(name=TEST, passed=False)]:
                raise ValueError("The one-dollar control did not fail the Maine check")
        finally:
            test.write_bytes(original)
    except OSError:
        raise ValueError("Could not prepare or restore the private datavibes import") from None
