"""Independent, offline Schedule H audit. Run with --compute-only before the site build."""

import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "window.MOC_MISSION = "


def read_input(lock, name):
    item, = (row for row in lock["editions"] if row["id"] == name)
    data = (ROOT / item["path"]).read_bytes()
    if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
        raise ValueError(f"{name} failed the source lock check")
    rows = list(csv.DictReader(io.StringIO(data.decode(item["encoding"]), newline=""), strict=True))
    if len(rows) != item["rows"] or any(None in row or None in row.values() for row in rows):
        raise ValueError(f"{name} has an unexpected record or column count")
    return rows


def key(row):
    return row["ORG_EIN"], row["TAX_PERIOD_BEGIN_DATE"], row["TAX_PERIOD_END_DATE"]


def totals(returns, listings):
    # Count listings by exact filing, without joining one dollar amount to many facilities.
    facilities = Counter((row["OBJECTID"], key(row)) for row in listings)
    groups = defaultdict(list)
    for row in returns:
        if row["RETURN_TYPE"] == "990":
            groups[key(row)].append(row)

    out = {scope: dict(n=0, net=0, assistance=0, medicaid=0) for scope in ("all", "single")}
    unresolved = amended = 0
    for (_, begin, end), rows in groups.items():
        if len(rows) > 1:
            rows = [row for row in rows if row["RETURN_AMENDED_X"] == "TRUE"]
            if len(rows) != 1:
                unresolved += 1
                continue
            amended += 1
        row, = rows
        if row["RETURN_PARTIAL_X"] != "FALSE" or row["RETURN_GROUP_X"] != "FALSE":
            continue
        days = (date.fromisoformat(end) - date.fromisoformat(begin)).days + 1
        if days not in (365, 366) or days != int(row["RETURN_TAXPER_DAYS"]):
            continue
        count = facilities[row["OBJECTID"], key(row)]
        if not count:
            continue
        amounts = [row["SH_01_" + col].strip() for col in (
            "TOT_EXP_TOT_COM_BEN", "TOT_REV_DIRECT_OFFSET", "TOT_EXP_NET_COM_BEN",
            "FA_EXP_NET_COM_BEN", "MEDICAID_EXP_NET_COM_BEN"
        )]
        if not all(amounts):
            continue
        gross, offset, net, fa, medicaid = map(int, amounts)
        if gross - offset != net or net <= 0 or min(fa, medicaid) < 0 or fa + medicaid > net:
            continue
        for scope in ("all", "single") if count == 1 else ("all",):
            out[scope]["n"] += 1
            out[scope]["net"] += net
            out[scope]["assistance"] += fa
            out[scope]["medicaid"] += medicaid
    print(f"Verified {len(returns):,} Part I rows and {len(listings):,} Part V listings. "
          f"{len(groups):,} Form 990 filer-periods, {amended} resolved by amendment, "
          f"{unresolved} unresolved.")
    return out


def compare(expected, script):
    text = script.strip()
    if not text.startswith(PREFIX) or not text.endswith(";"):
        raise ValueError("Unexpected mission data wrapper")
    actual = json.loads(text[len(PREFIX):-1])["stats"]
    for scope, counters in expected.items():
        for field, value in counters.items():
            shown = actual[scope][field]
            if type(shown) is not int or shown != value:
                raise ValueError(f"{scope}.{field} expected {value}, site shows {shown!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compute-only", action="store_true", help="skip the website comparison")
    args = parser.parse_args()
    lock = json.loads((ROOT / "config/nonprofit.lock.json").read_bytes())
    expected = totals(read_input(lock, "benefits"), read_input(lock, "facilities"))
    print(json.dumps(expected, indent=2))
    if not args.compute_only:
        compare(expected, (ROOT / "site/mission-data.js").read_text(encoding="utf-8"))
        print("Both filing counts and all six national dollar totals match the site.")


if __name__ == "__main__":
    main()
