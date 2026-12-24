"""How much do known gaps in the public provider order change the R replay?

Use the exact releases and 12 measures selected before this sensitivity test.
No identifiers or inferred facility values are part of the public output.
"""
import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from zipfile import ZipFile

import subprocess
from tempfile import TemporaryDirectory

if __package__:
    from . import benchmark, interval_join as base
else:
    import benchmark, interval_join as base

ROOT = base.ROOT
MODEL = "pipeline/roster.R"
OUTPUT = "site/roster-data.js"
PREFIX = b"window.POA_ROSTER = "
INPUTS = (*base.INPUTS, base.OUTPUT, MODEL)
CONTROLS = ("mixed", "moved", "own", "random")
REVIEWED = "3009628b6f032a134b5bae1aa57de868eb2c052d9866e076d9f8ed88c8117e11"
SMALL = "Number of Cases Too Small"
ABSENT = {"", "Not Available", "Not Applicable"}
EXPECTED = {base.MAY: (4792, 27695, 13653), base.AUG: (4790, 28514, 12636)}


def records(archive, spec):
    """Read an already locked member as data only."""
    raw = archive.read(spec["name"])
    if sha256(raw).hexdigest() != spec["sha256"]:
        raise ValueError("Review changed hospital member")
    return csv.DictReader(StringIO(raw.decode(spec["encoding"])))


def roster(rows, national, expected):
    """One measure and edition. Count the unplaced gap, never fill it."""
    status = []
    previous = ""
    for row in rows:
        key = row["Facility ID"]
        if not key or key <= previous or any(row[k] != national[k] for k in ("Measure ID", "Start Date", "End Date")):
            raise ValueError("Review provider order or measurement period")
        previous = key
        values = [row[k] for k in ("Denominator", "Score", "Lower Estimate", "Higher Estimate")]
        comparison = row["Compared to National"]
        # Some low-volume rows have multiple footnotes. Use the reporting
        # category itself. Ordinary unavailable records are never inserted.
        if comparison == SMALL or comparison in ABSENT:
            if any(x not in ABSENT for x in values):
                raise ValueError("Unexpected disclosure")
            status.append("small" if comparison == SMALL else "omit")
        elif any(x in ABSENT for x in values) or int(values[0]) < 25:
            raise ValueError("Incomplete scored hospital")
        else:
            status.append("shown")
    if len(status) != expected:
        raise ValueError("Changed panel size")
    visible = status.count("shown")
    small = status.count("small")
    total = sum(int(national["Number of Hospitals " + k]) for k in ("Better", "Same", "Worse"))
    other = int(national["Number of Hospitals Too Few"])
    if not 0 < visible <= total or not 0 < small <= other:
        raise ValueError("National counts need review")
    counts = dict(n=visible, small=small, gap=total-visible, small_gap=other-small,
                  excluded=status.count("omit"), rate=float(national["National Rate"]))
    return counts, [int(x == "shown") for x in status if x != "omit"]


def prepare(folder, check=False):
    """Export an ID-free mask aligned with the exact baseline inputs."""
    sizes = base.prepare(folder, check)
    panels = {}
    for release in benchmark.sources():
        date = release["revision"]
        if date not in EXPECTED:
            continue
        size, visible, small = EXPECTED[date]
        members = release["members"]
        with ZipFile(benchmark.archive(release)) as z:
            for source, reference in (("hospital", "national"), ("visits", "visits_national")):
                rows = {m: [] for m in base.MEASURES if m.startswith("READM") == (source == "visits")}
                for r in records(z, members[source]):
                    if r["Measure ID"] in rows:
                        rows[r["Measure ID"]].append(r)
                for r in records(z, members[reference]):
                    m = r["Measure ID"]
                    if m not in rows:
                        continue
                    item, mask = roster(rows[m], r, size)
                    if (date, m) in panels or item["n"] != sizes[date, m]:
                        raise ValueError("Repeated or inconsistent coverage")
                    panels[date, m] = item
                    # No synthetic count, rate, or hospital key is exported.
                    path = folder / f"{m}{date}.mask"
                    data = (str(item["rate"]) + "\n" + "\n".join(map(str, mask)) + "\n").encode()
                    if check:
                        if data != path.read_bytes():
                            raise ValueError("Check the position mask")
                    else:
                        with path.open("xb") as stream:
                            stream.write(data)
        totals = [sum(panels[date, m][k] for m in base.MEASURES) for k in ("n", "small")]
        if totals != [visible, small]:
            raise ValueError("Review total coverage")
    if len(panels) != 2 * len(base.MEASURES):
        raise ValueError("Missing panel")
    return panels


def edition(assets):
    return sha256(b"".join(assets[name] for name in INPUTS)).hexdigest()[:16]


def collect(directory, sizes, assets):
    """Join each aggregate to exactly one baseline with the same denominator."""
    base.verify_public(assets)
    baseline = json.loads(assets[base.OUTPUT][len(base.PREFIX):-2])
    keys = {(r["target"], r["measure"]): r["n"] for r in baseline["rows"]
            if r["measure"] in base.MEASURES}
    if {k: v["n"] for k, v in sizes.items()} != keys:
        raise ValueError("Coverage differs from the visible-only replay")
    rows = []
    for (date, measure), info in sorted(sizes.items()):
        prefix = measure + date
        controls = base.read_result(directory / f"{prefix}.matched0L.out", info["n"], CONTROLS)
        counts, placements = [], []
        if date == base.AUG:
            # Pool each relocation across measures first. The first pattern
            # must exactly reproduce the separately run control.
            for first in (1, 5, 9):
                methods = [f"p{k}" for k in range(first, first + 4)]
                block = base.read_result(directory / f"{prefix}.place{first}.out", info["n"], methods)
                placements.extend(block[k] for k in methods)
            if placements[0] != controls["moved"]:
                raise ValueError("First placement did not reproduce")

            for first in range(1, 25, 4):
                methods = [f"n{k}" for k in range(first, first + 4)]
                block = base.read_result(directory / f"{prefix}.count{first}.out", info["n"], methods)
                counts.extend(block[k] for k in methods)
        rows.append(dict(measure=measure, target=date, **info, **controls, counts=counts, placements=placements))
    payload = dict(id=edition(assets), draws=4500, rows=rows)
    return PREFIX + json.dumps(payload, sort_keys=True, allow_nan=False, separators=(",", ":")).encode() + b";\n"


def verify_public(assets):
    base.verify_public(assets)
    raw = assets[OUTPUT]
    if sha256(raw).hexdigest() != REVIEWED or json.loads(raw[len(PREFIX):-2])["id"] != edition(assets):
        raise ValueError("Review small-hospital replay or its sources")


def run(directory):
    """Regenerate the controls and complete grid using only local R code."""
    expression = ('source("pipeline/interval_join.R"); source("pipeline/roster.R"); '
                  'args <- commandArgs(TRUE); for (m in args[-1]) write_roster(args[1], m)')
    subprocess.run(["Rscript", "--vanilla", "-e", expression, str(directory.resolve()),
                    *base.MEASURES], cwd=ROOT, check=True)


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
