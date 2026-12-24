"""Can we match both published endpoints with either hospital join?

Export only four numeric fields per disclosed row. R never sees identifiers,
state, or facility names. Only aggregate accuracy measures enter the site.
"""
import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
MODEL = "pipeline/interval_join.R"
OUTPUT = "site/interval-join-data.js"
PREFIX = b"window.POA_INTERVAL_JOIN = "
REVIEWED = "1ebf829452df26f6fa8799a2ca6053c1d30ba49b0e240c4fe07fa5dcd14cc028"
INPUTS = (MODEL, "config/benchmark.lock.json", "pipeline/withdrawal_order.py")
APR, MAY, AUG = "2025-04-30", "2026-05-13", "2026-08-13"
PERIODS = ((APR, MAY), (MAY, AUG))
# Freeze the 12 named in the earlier order study before assessing endpoints.
# Keep stroke as an extra check. The hybrid uses a different bootstrap.
MEASURES = ("COMP_HIP_KNEE", "MORT_30_AMI", "MORT_30_CABG", "MORT_30_COPD",
            "MORT_30_HF", "MORT_30_PN", "READM_30_AMI", "READM_30_CABG",
            "READM_30_COPD", "READM_30_HF", "READM_30_HIP_KNEE", "READM_30_PN")
CONTROL = "MORT_30_STK"
METHODS = ("earlier", "revised", "descending", "random")
FIELDS = ("n", "lower", "upper", "both", "error_tenths", "width_r")


def edition(assets):
    return sha256(b"".join(assets[name] for name in INPUTS)).hexdigest()[:16]


def prepare(directory, check=False):
    """Preserve the order of the pinned CMS files and refuse missing panels."""
    from pipeline.withdrawal_order import _panels

    panels = _panels()
    sizes = {}
    for measure in (*MEASURES, CONTROL):
        for date in (APR, MAY, AUG):
            buf = StringIO()
            writer = csv.writer(buf)
            writer.writerow(("cases", "score", "lower", "upper"))
            rows = panels[date, measure]
            for _, _, cases, score, low, high in rows:
                if cases < 25 or not (0 < low < high < 100 and 0 < score < 100):
                    raise ValueError("Invalid logistic input")
                writer.writerow((cases, score, low, high))
            sizes[date, measure] = len(rows)
            path = directory / f"{measure}{date}.csv"
            raw = buf.getvalue().encode()
            if check:
                if path.read_bytes() != raw:
                    raise ValueError("Source changed " + path.name)
            else:
                with path.open("xb") as stream:
                    stream.write(raw)
    return sizes


def read_result(path, size, methods=METHODS):
    """Validate exact-pair counts against both marginal counts and coverage."""
    results = {}
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ["", *FIELDS]:
            raise ValueError("Unexpected output fields")
        for row in reader:
            key = row.pop("")
            if key in results or key not in methods or None in row or int(row.pop("n")) != size:
                raise ValueError("Check assignment and count in " + path.name)
            r = float(row.pop("width_r"))
            metrics = {k: int(v) for k, v in row.items()}
            low, high, both = (metrics[k] for k in ("lower", "upper", "both"))
            if not (0 <= both <= min(low, high) and low + high - both <= size
                    and metrics["error_tenths"] >= 2 * size - low - high
                    and math.isfinite(r) and -1 <= r <= 1):
                raise ValueError("Inconsistent interval totals")
            results[key] = {**metrics, "width_r": r}
    if set(results) != set(methods):
        raise ValueError("Missing comparison")
    return results


def collect(directory, sizes, assets):
    rows = []
    for measure in (*MEASURES, CONTROL):
        for train, target in PERIODS:
            n = sizes[target, measure]
            comparison = read_result(directory / f"{measure}{target}.out", n)
            rows.append(dict(measure=measure, training=train, target=target, n=n, **comparison))
    payload = dict(id=edition(assets), draws=4500, control=CONTROL, rows=rows)
    return PREFIX + json.dumps(payload, sort_keys=True, allow_nan=False, separators=(",", ":")).encode() + b";\n"


def verify_public(assets):
    raw = assets[OUTPUT]
    if sha256(raw).hexdigest() != REVIEWED or json.loads(raw[len(PREFIX):-2])["id"] != edition(assets):
        raise ValueError("Review endpoint experiment or its sources")


def run(directory):
    """Run only this project's clean-room R implementation, never publisher code."""
    expression = ('source("pipeline/interval_join.R"); args <- commandArgs(TRUE); '
                  'for (m in args[-1]) { for (j in 1:2) { '
                  'dates <- c("2025-04-30", "2026-05-13", "2026-08-13"); '
                  'run_file(args[1], m, dates[j], dates[j+1]) } }')
    subprocess.run(["Rscript", "--vanilla", "-e", expression, str(directory.resolve()),
                    *MEASURES, CONTROL], cwd=ROOT, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--export", type=Path, help="Write inputs for a separate base R runtime.")
    group.add_argument("--collect", type=Path, help="Validate exported inputs and collect R results.")
    group.add_argument("--run", action="store_true", help="Recompute with Rscript on PATH.")
    group.add_argument("--verify", action="store_true", help="Verify the selected aggregate and sources.")
    args = parser.parse_args()
    assets = {k: (ROOT / k).read_bytes() for k in INPUTS}
    if args.export:
        args.export.mkdir(exist_ok=False)
        prepare(args.export)
    else:
        if args.verify:
            raw = (ROOT / OUTPUT).read_bytes()
        else:
            with TemporaryDirectory() as tmp:
                directory = args.collect or Path(tmp)
                sizes = prepare(directory, check=bool(args.collect))
                if args.run:
                    run(directory)
                raw = collect(directory, sizes, assets)
        print(edition(assets), sha256(raw).hexdigest())
        verify_public({**assets, OUTPUT: raw})
        if not args.verify:
            (ROOT / OUTPUT).write_bytes(raw)
