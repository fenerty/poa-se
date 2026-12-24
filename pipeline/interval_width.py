"""Why did simulated mortality intervals improve while readmissions got worse?

Verify the same 12 cohorts and the same endpoints as both previous studies.
Only aggregate widths are added. CMS notebooks are inspected as bytes and
text, never loaded as R programs. The executable R files are our own.
"""
import argparse
import csv
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if __package__:
    from . import roster
else:
    import roster

base = roster.base
ROOT = roster.ROOT
MODEL = "pipeline/interval_width.R"
OUTPUT = "site/interval-width-data.js"
INPUTS = (*roster.INPUTS, roster.OUTPUT, MODEL, "pipeline/interval_width.py")
PREFIX = b"window.POA_WIDTHS = "
# The aggregate digest lives outside this script, so the edition can include
# the exact Python code, the R code, and all upstream input receipts.
RECEIPT = "config/interval-width.sha256"
WIDTHS = ("observed_tenths", "width_tenths", "absolute_tenths", "below", "above")
PACKS = {
    "Mortality-Complication_IQR": "cab84cc09f7dd182e43e565cc57c45699ae7d0f65a8531af4a19fcd588dd9e36",
    "Readmission": "f52f17c7883b4de4ca0d161ac1e58dfe59de5fe5004c8429c50e310c70cba19e",
}
NOTEBOOK = "0-overall_setup_varAssign_func/4_modeling_v2026_final.r"
NOTEBOOK_SHA = "ae3e498bf4469fbcbcbdb685a8382208d65ee93af8af105b09903da1377c9f88"


def check_code(paths):
    """Only read the named archive member after checking its parent hash."""
    for (folder, expected), path in zip(PACKS.items(), paths, strict=True):
        content = path.read_bytes()
        if sha256(content).hexdigest() != expected:
            raise ValueError("Review changed CMS archive " + path.name)
        with ZipFile(BytesIO(content)) as outer:
            payload = outer.read("R_codes_" + folder + ".zip")
        with ZipFile(BytesIO(payload)) as inner:
            notebook = inner.read(folder + "/" + NOTEBOOK)
        if sha256(notebook).hexdigest() != NOTEBOOK_SHA:
            raise ValueError("Review the shared model")
        print(folder, NOTEBOOK_SHA)


def edition(assets):
    return sha256(b"".join(assets[k] for k in INPUTS)).hexdigest()[:16]


def published(path):
    """Independent width check from the disclosed bounds in percentage points."""
    with path.open(newline="", encoding="utf-8") as stream:
        bounds = [(round(10 * float(row["lower"])), round(10 * float(row["upper"])))
                  for row in csv.DictReader(stream)]
    if not all(0 < lo < hi < 1000 for lo, hi in bounds):
        raise ValueError("Invalid published interval")
    # This descriptive cross-edition comparison uses the model's logit
    # scale. Neither the R fitting procedure nor cohort selection uses it.
    spans = [math.log(hi * (1000 - lo) / (lo * (1000 - hi))) for lo, hi in bounds]
    return len(bounds), sum(hi - lo for lo, hi in bounds), round(math.fsum(spans) / len(spans), 6)


def matched(may, august):
    """Hold the reporting IDs fixed within a measure. Patient cohorts can change."""
    def spans(panel):
        return {key: math.log(hi * (100 - lo) / (lo * (100 - hi)))
                for key, _, _, _, lo, hi in panel}

    left, right = spans(may), spans(august)
    shared = sorted(left.keys() & right.keys())
    if len(left) != len(may) or len(right) != len(august) or not shared:
        raise ValueError("Review matched facilities")
    def average(values):
        return round(math.fsum(values[k] for k in shared) / len(shared), 6)
    return dict(matched=len(shared), matched_may=average(left), matched_august=average(right))


def compare(path, size, observed, references):
    """Refuse missing simulations, changed donors, and inconsistent widths."""
    results = {}
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["", *base.FIELDS, *WIDTHS]:
            raise ValueError("Unexpected fields in width output")
        for row in reader:
            method = row.pop("")
            if method in results or method not in references or None in row or int(row.pop("n")) != size:
                raise ValueError("Review simulation and denominator")
            prior = {k: float(row.pop(k)) for k in base.FIELDS[1:]}
            if prior != references[method]:
                raise ValueError("Prior endpoint results changed")
            stats = {k: int(row[k]) for k in WIDTHS}
            truth, width, error, below, above = (stats[k] for k in WIDTHS)
            # A change in width cannot exceed the combined absolute endpoint
            # error. Matched pairs necessarily have the same width.
            if not (truth == observed and 0 < width < 1000 * size
                    and min(below, above) >= 0 and below + above <= size - prior["both"]
                    and max(abs(width - truth), below + above) <= error <= prior["error_tenths"]
                    and (width - truth - error) % 2 == 0):
                raise ValueError("Inconsistent widths")
            results[method] = stats
    if results.keys() != references.keys():
        raise ValueError("Incomplete comparison")
    return results


def collect(directory, panels, assets):
    from pipeline.withdrawal_order import _panels

    roster.verify_public(assets)
    by_id = _panels()

    def august(module):
        data = json.loads(assets[module.OUTPUT][len(module.PREFIX):-2])
        return {r["measure"]: r for r in data["rows"] if r["target"] == base.AUG}

    before, mixed = august(base), august(roster)
    rows = []
    for m in base.MEASURES:
        count, observed, aug = published(directory / f"{m}{base.AUG}.csv")
        n_may, _, may = published(directory / f"{m}{base.MAY}.csv")
        if not (count == panels[base.AUG, m]["n"] == before[m]["n"] == mixed[m]["n"]
                and n_may == panels[base.MAY, m]["n"]):
            raise ValueError("Check the public comparison cohort")
        methods = compare(directory / f"{m}{base.AUG}.width.out", count, observed,
                          {"earlier": before[m]["earlier"], "mixed": mixed[m]["mixed"]})
        same = matched(by_id[base.MAY, m], by_id[base.AUG, m])
        rows.append(dict(measure=m, n=count, may_logit=may, august_logit=aug, **same, **methods))
    payload = dict(id=edition(assets), rows=rows)
    return PREFIX + json.dumps(payload, separators=(",", ":"), sort_keys=True, allow_nan=False).encode() + b";\n"


def verify_public(assets):
    roster.verify_public(assets)
    raw = assets[OUTPUT]
    if (sha256(raw).hexdigest() != assets[RECEIPT].decode().strip()
            or json.loads(raw[len(PREFIX):-2])["id"] != edition(assets)):
        raise ValueError("Review the interval width results or pinned inputs")


def run(directory):
    """Run only the project's independent reconstruction."""
    code = ('source("pipeline/interval_join.R"); source("pipeline/roster.R"); '
            'source("pipeline/interval_width.R"); args <- commandArgs(TRUE); '
            'for (m in args[-1]) write_widths(args[1], m)')
    subprocess.run(["Rscript", "--vanilla", "-e", code, str(directory.resolve()),
                    *base.MEASURES], cwd=ROOT, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check-code", type=Path, nargs=2, metavar=("IQR", "READMISSION"))
    action.add_argument("--collect", type=Path)
    action.add_argument("--run", action="store_true")
    action.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.check_code:
        check_code(args.check_code)
    else:
        assets = {k: (ROOT / k).read_bytes() for k in INPUTS}
        if args.verify:
            raw = (ROOT / OUTPUT).read_bytes()
        else:
            with TemporaryDirectory() as tmp:
                folder = args.collect or Path(tmp)
                sizes = roster.prepare(folder, check=bool(args.collect))
                if args.run:
                    run(folder)
                raw = collect(folder, sizes, assets)
        print(edition(assets), sha256(raw).hexdigest())
        assets[RECEIPT] = (ROOT / RECEIPT).read_bytes()
        verify_public({**assets, OUTPUT: raw})
        if not args.verify:
            (ROOT / OUTPUT).write_bytes(raw)
