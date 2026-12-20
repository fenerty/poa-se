"""Recompute the site's CMS counts from the locked CSVs without the build engine."""

import csv
import hashlib
import io
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
YEARS = list(range(2011, 2025))
KINDS = ("STH", "CAH")
STATES = """AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI
MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY""".split()
AMOUNTS = ("Net Patient Revenue", "Less Total Operating Expense",
           "Net Income from Service to Patients", "Net Income")
BASELINE_2024 = "bde32414133a7b4ae0bb092654f805ad9d20335764cb4f91feeb4ca129c4e782"


def recompute(edition):
    raw = (ROOT / edition["path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != edition["sha256"]:
        raise ValueError(f"CMS {edition['year']} source hash mismatch")
    source = io.StringIO(raw.decode(edition.get("encoding", "utf-8-sig")), newline="")
    unique = {}
    for row in csv.DictReader(source, strict=True):
        kind = row["CCN Facility Type"].strip().upper()
        state = row["State Code"].strip().upper()
        if kind not in KINDS or state not in STATES:
            continue
        start = datetime.strptime(row["Fiscal Year Begin Date"], "%m/%d/%Y")
        end = datetime.strptime(row["Fiscal Year End Date"], "%m/%d/%Y")
        if (end - start).days + 1 not in (365, 366):
            continue
        # A second full-year report disqualifies the provider even if its amounts are missing.
        key = kind, row["Provider CCN"].strip().upper()
        unique[key] = None if key in unique else (state, [row[col].strip() for col in AMOUNTS])

    counts = {kind: {area: [0, 0, 0, 0] for area in ["US", *STATES]} for kind in KINDS}
    for (kind, _), item in unique.items():
        if item is None:
            continue
        state, amounts = item
        if not all(amounts):
            continue
        revenue, expense, service, net = map(Decimal, amounts)
        if revenue <= 0 or revenue - expense != service:
            continue
        for area in (state, "US"):
            cell = counts[kind][area]
            cell[0] += 1
            cell[1] += service < 0
            cell[2] += net < 0
            cell[3] += service < 0 < net
    if edition["year"] == 2024 and edition["sha256"] == BASELINE_2024:
        if counts["STH"]["US"] != [2936, 1548, 814, 755]:
            raise ValueError(f"Frozen 2024 STH baseline failed: {counts['STH']['US']}")
    return counts


def main():
    editions = json.loads((ROOT / "config/cms.lock.json").read_text("utf-8"))["editions"]
    script = (ROOT / "site/release.js").read_text("utf-8").strip()
    prefix = "window.MOC_RELEASE = "
    if not script.startswith(prefix) or not script.endswith(";"):
        raise ValueError("Unexpected release.js wrapper")
    release = json.loads(script[len(prefix):-1])
    if sorted(e["year"] for e in editions) != YEARS or release["years"] != YEARS:
        raise ValueError("Expected one CMS edition and one release period for each year 2011–2024")

    checked = 0
    for edition in editions:
        year = str(edition["year"])
        for kind, expected in recompute(edition).items():
            actual = release["series"][kind][year]
            if actual.keys() != expected.keys():
                raise ValueError(f"{year} {kind} unexpected or missing areas: {actual.keys() ^ expected.keys()}")
            for area, values in expected.items():
                found = actual[area]
                if found != values or any(type(n) is not int for n in found):
                    raise ValueError(f"{year} {kind} {area}: CSV {values}, release {found}")
                checked += 1
    print(f"Reconciled {checked:,} national and state groups ({checked * 4:,} counts) for STH and CAH.")


if __name__ == "__main__":
    main()
