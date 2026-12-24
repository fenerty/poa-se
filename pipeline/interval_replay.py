"""Which comparisons could move under the earlier precision pattern?

A separate Gold sensitivity reuses three immutable dates on the same Silver
tables. Nothing is written back into the hospital or national archives.
Only the six aggregate comparisons leave the build connection.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "warehouse/interval_replay.sql"
INPUTS = ("config/benchmark.lock.json", MODEL)
OUTPUT = "site/interval-data.js"
PREFIX = b"window.POA_INTERVALS = "
REVIEWED_SHA = "5019b062b9fcfc844bc6e29e6dedeb54bc55bab61dcc7949031d4149790f4c3c"


def edition(assets):
    return sha256(b"".join(assets[k] for k in INPUTS)).hexdigest()[:16]


def project(db, assets):
    """Check both sides of every transition and never expose row-level flags."""
    db.execute(assets[MODEL].decode("utf8"))
    cursor = db.execute("SELECT * FROM interval_replay ORDER BY trial, rounded DESC")
    fields = [k[0] for k in cursor.description]
    rows = [dict(zip(fields, row, strict=True)) for row in cursor.fetchall()]
    if [(r["trial"], r["rounded"]) for r in rows] != [(t, v) for t in range(3) for v in (1, 0)]:
        raise ValueError("Incomplete interval scenarios")
    for r in rows:
        gained = r["gained_better"] + r["gained_worse"]
        flags = r["prior_better"] + r["prior_worse"]
        if (r["rule_misses"] or r["hospitals"] != (1655 if r["trial"] == 2 else 1706)
                or r["different"] != gained + r["lost"] + r["reversals"]
                or flags != r["lost"] + r["retained"] + r["reversals"]
                or r["new_better"] + r["new_worse"] != flags + gained - r["lost"]):
            raise ValueError("Unreconciled hospital classifications")
    payload = dict(id=edition(assets), rows=rows)
    return PREFIX + json.dumps(payload, separators=(",", ":"), default=float, allow_nan=False).encode() + b";\n"


def verify_public(assets):
    """Portable readers get an exact copy of the reviewed projection and SQL."""
    chart = assets[OUTPUT]
    if sha256(chart).hexdigest() != REVIEWED_SHA or json.loads(chart[len(PREFIX):-2])["id"] != edition(assets):
        raise ValueError("Review interval model or data")


def main():
    import duckdb
    from pipeline import benchmark
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Compare with the selected chart")
    args = parser.parse_args()
    assets = {p: (ROOT / p).read_bytes() for p in INPUTS}
    with duckdb.connect() as db:
        db.execute("SET threads=1")
        benchmark.quality(db)
        chart = project(db, assets)
    print(edition(assets), sha256(chart).hexdigest())
    verify_public({**assets, OUTPUT: chart})
    if args.verify:
        if (ROOT / OUTPUT).read_bytes() != chart:
            raise ValueError("Stale interval projection")
    else:
        (ROOT / OUTPUT).write_bytes(chart)


if __name__ == "__main__":
    main()
