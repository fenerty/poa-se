"""Audit Schedule H category floors and construct a separate comparison sensitivity."""
import argparse
import csv
import io
import json
from collections import Counter
from pathlib import Path

if __package__:
    from . import benefit_history as history
    from .capture import digest, save
else:
    import benefit_history as history
    from capture import digest, save


ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/benefit_floors.lock.json")
OUTPUT = history.RAW / "floor.csv"
FIELDS = ["oid", "year", "floor_tie", "amount", "alternate_eligible"]
CATEGORIES = ("FA", "MEDICAID", "MEAN", "H_SVC", "H_EDU", "H_SUBSID", "RSRCH", "CASH")
MEASURES = ("EXP_TOT_COM_BEN", "REV_DIRECT_OFFSET", "EXP_NET_COM_BEN")
START = 2015
MISMATCH = "Reported totals do not tie exactly"


def floor_test(row):
    """Use only line items with both source amounts and an explicit zero net.

    A positive gap must match the adjustment exactly. Sums of reported amounts
    in each of the three columns must independently reproduce the filed totals.
    """
    def values(prefix):
        return tuple(history.amount(row, prefix + "_" + key) for key in MEASURES)

    totals = values("TOT")
    parts = [values(k) for k in CATEGORIES]
    amount = sum(o - g for g, o, n in parts if g is not None and o is not None and o > g and n == 0)
    if not amount or None in totals:
        return False, amount
    gross, offsets, net = totals
    sums = tuple(sum(x for x in col if x is not None) for col in zip(*parts))
    return sums == totals and net - (gross - offsets) == amount, amount


def classify(row, filing):
    """Keep every baseline return. Relax only the net arithmetic test from 2015."""
    matched, amount = floor_test(row)
    tie = filing["reason"] == MISMATCH and matched
    eligible = filing["eligible"] == "1"
    if tie and int(filing["year"]) >= START:
        # The baseline's first failure was gross - offset != net. All earlier
        # gates already passed. Re-run every later component gate at filed net.
        net = int(filing["net"])
        assistance = history.amount(row, "FA_EXP_NET_COM_BEN")
        medicaid = history.amount(row, "MEDICAID_EXP_NET_COM_BEN")
        eligible = history.benefits_reason(net, int(filing["gross"]) + amount,
                                            int(filing["offsets"]), assistance, medicaid) == "Comparable"
    return int(tie), amount, int(eligible)


def build():
    lock = json.loads((ROOT / history.LOCK).read_bytes())
    history.validate(lock)
    history.check((ROOT / history.OUTPUT).read_bytes(), lock["output"])
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(FIELDS)
    annual = []
    with (ROOT / history.OUTPUT).open(encoding="utf-8", newline="") as fp:
        filings = csv.DictReader(fp, strict=True)
        for item in lock["editions"]:
            if item["table"] != "benefits":
                continue
            counts = Counter()
            for number, row in history.read_table(item):
                filing = next(filings, None)
                if (not filing or filing["oid"] != row["OBJECTID"] or filing["year"] != row["TAX_YEAR"]
                        or int(filing["record"]) != number):
                    raise ValueError(f"Part I filing mismatch at {item['id']} record {number}")
                tie, amount, alternate = classify(row, filing)
                writer.writerow([filing["oid"], filing["year"], tie, amount, alternate])
                baseline = int(filing["eligible"])
                counts.update({"rows": 1, "strict_mismatch": int(filing["reason"] == MISMATCH),
                               "floor_tie": tie, "baseline": baseline,
                               "added": alternate - baseline, "alternate_eligible": alternate})
            annual.append(dict(year=item["year"], **counts))
        if next(filings, None) is not None:
            raise ValueError("Unpaired normalized filings")
    totals = {k: sum(r[k] for r in annual) for k in annual[0] if k != "year"}
    return stream.getvalue().encode("utf-8"), totals, annual


def run(*, fetch=False, verify=False):
    if verify and fetch:
        raise ValueError("--verify is offline")
    if fetch:
        history.run(fetch=True)
    lock = json.loads((ROOT / LOCK).read_bytes())
    if (lock["history_lock_sha256"] != digest((ROOT / history.LOCK).read_bytes())
            or lock["output"]["path"] != OUTPUT.as_posix() or lock["output"]["columns"] != FIELDS
            or lock["start_year"] != START):
        raise ValueError("Unexpected panel or floor comparison contract")
    data, counts, annual = build()
    if counts != lock["counts"] or annual != lock["annual"] or counts["rows"] != lock["output"]["rows"]:
        raise ValueError("Category floor counts changed")
    history.check(data, lock["output"])
    if not verify:
        save(ROOT / OUTPUT, data)
    history.check((ROOT / OUTPUT).read_bytes(), lock["output"])
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Restore missing panel inputs first")
    mode.add_argument("--verify", action="store_true", help="Verify the diagnostic offline")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
