"""Where did surgeons submit Medicare bills for hip and knee replacements?

Read the 16 reviewed CMS Physician/Supplier Procedure Summary extracts.
Only national counts leave this module. Part B professional submissions
and facility admissions are separate measures and must never be added.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "data/psps"
LOCK = ROOT / "config/psps.lock.json"
LOCK_SHA256 = "f2c2ce1b86a038112a7054beeb8f8c2e74697ae5ddc549561343b07759ff7d2a"
YEARS = range(2017, 2025)
PROCEDURES = ("27130", "27447")
SETTINGS = {"21": "IP", "19": "OP", "22": "OP", "24": "ASC"}
# The first eight dimensions identify a billing cell within an edition,
# except that 2020 and 2022 also separate cells by the CMS error indicator.
DIMENSIONS = (
    "HCPCS_CD", "HCPCS_INITIAL_MODIFIER_CD", "PROVIDER_SPEC_CD", "CARRIER_NUM",
    "PRICING_LOCALITY_CD", "TYPE_OF_SERVICE_CD", "PLACE_OF_SERVICE_CD",
    "HCPCS_SECOND_MODIFIER_CD",
)
TEAM = {"62", "66", "80", "81", "82", "AS"}


def sources():
    """Pin the edition, procedure, and single-page response before any I/O to CMS."""
    raw = LOCK.read_bytes()
    if sha256(raw).hexdigest() != LOCK_SHA256:
        raise ValueError("Changed PSPS lock. Review any new source edition separately.")
    files = json.loads(raw)["files"]
    pairs = [(e["year"], e["hcpcs"]) for e in files]
    if pairs != [(y, c) for y in YEARS for c in PROCEDURES]:
        raise ValueError("Unexpected PSPS editions")
    for e in files:
        # A full page could hide additional cells. Never use an incomplete
        # response, and never let publisher labels choose local filenames.
        pattern = (r"https://data\.cms\.gov/data-api/v1/dataset/[a-f0-9-]{36}/data"
                   r"\?size=5000&filter%5BHCPCS_CD%5D=" + e["hcpcs"]
                   + r"&filter%5BTYPE_OF_SERVICE_CD%5D=2&filter%5BPROVIDER_SPEC_CD%5D=20")
        if not 0 < e["rows"] < 5000 or not re.fullmatch(pattern, e["url"]):
            raise ValueError("Check PSPS page size or filters")
    return files


def _read(e, fetch):
    """Accept only the exact CMS response. Never replace an existing snapshot."""
    path = HOME / f"psps-{e['year']}-{e['hcpcs']}.json"
    if path.resolve() != path:
        raise ValueError("Unexpected PSPS source path")
    missing = not path.exists()
    if missing and fetch:
        with urlopen(e["url"], timeout=120) as response:
            raw = response.read(e["bytes"] + 1)
    else:
        raw = path.read_bytes()
    if len(raw) != e["bytes"] or sha256(raw).hexdigest() != e["sha256"]:
        raise ValueError("Changed PSPS response for " + path.name)
    if missing:
        HOME.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as output:
            output.write(raw)
    return json.loads(raw)


def _count(value, year):
    """The older extracts use empty strings. The newer ones use asterisks."""
    if value == ("" if year <= 2020 else "*"):
        return None
    if not re.fullmatch(r"[0-9]+", value) or int(value) < 11:
        raise ValueError("Unexpected PSPS count")
    return int(value)


def _sum(values):
    """Keep an entirely suppressed group NULL, matching SQL SUM."""
    visible = [n for n in values if n is not None]
    return sum(visible) if visible else None


def _aggregate(e, records):
    """Group a single procedure and calendar year with no facility join."""
    year, hcpcs = e["year"], e["hcpcs"]
    if len(records) != e["rows"]:
        raise ValueError("Incomplete PSPS response")
    prefix = "" if year < 2020 else "PSPS_"
    groups = {}
    seen = set()
    for ordinal, row in enumerate(records, 1):
        # The lock identifies the source bytes and the one-based array
        # position locates any rejected source cell in the original JSON.
        flag = row[prefix + "ERROR_IND_CD"]
        pos = row["PLACE_OF_SERVICE_CD"]
        key = tuple(row[k] for k in DIMENSIONS) + (flag,)
        if (row["HCPCS_CD"] != hcpcs or row["PROVIDER_SPEC_CD"] != "20"
                or row["TYPE_OF_SERVICE_CD"] != "2" or not re.fullmatch(r"[0-9]{2}", pos)
                or flag not in {"0", "4"} or key in seen):
            raise ValueError(f"Check PSPS {year} {hcpcs} cell {ordinal}")
        seen.add(key)
        submitted = _count(row[prefix + "SUBMITTED_SERVICE_CNT"], year)
        denied = _count(row[prefix + "DENIED_SERVICES_CNT"], year)
        if denied is not None and (submitted is None or denied > submitted):
            raise ValueError(f"Check PSPS {year} {hcpcs} denials at cell {ordinal}")
        # Count all disclosed submissions first. Separately test the effect
        # of dropping flagged cells and explicit team or assistant modifiers.
        modifiers = {row["HCPCS_INITIAL_MODIFIER_CD"], row["HCPCS_SECOND_MODIFIER_CD"]}
        sensitivity = submitted if flag == "0" and not modifiers & TEAM else None
        groups.setdefault(SETTINGS.get(pos, "OTHER"), []).append((submitted, denied, sensitivity))

    output = []
    for setting, cells in sorted(groups.items()):
        submitted, denied, sensitivity = zip(*cells)
        output.append((year, hcpcs, setting, _sum(submitted), len(cells),
                       submitted.count(None), _sum(denied), denied.count(None),
                       _sum(sensitivity), e["sha256"]))
    return output


def rows(fetch=False):
    """Verify all raw bytes and reconcile before exposing a single table."""
    data = [r for e in sources() for r in _aggregate(e, _read(e, fetch))]
    # Reported counts and suppressed-cell counts are independent controls.
    # Each setting has at least one source cell for both procedures each year.
    totals = tuple(sum(r[i] or 0 for r in data) for i in (3, 4, 5, 6, 7))
    if len(data) != 64 or totals != (3584443, 62917, 45639, 70942, 60338):
        raise ValueError("PSPS national totals do not reconcile")
    return data


def attach(db):
    """Make 64 national aggregates available on the caller's DuckDB connection."""
    data = rows()
    db.execute("""CREATE TEMP TABLE claims_psps (
        year INTEGER, hcpcs VARCHAR, setting VARCHAR, submitted BIGINT,
        cells BIGINT, suppressed BIGINT, denied BIGINT, denied_suppressed BIGINT,
        sensitivity BIGINT, source_sha VARCHAR, PRIMARY KEY (year, hcpcs, setting)
    )""")
    db.executemany("INSERT INTO claims_psps VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true", help="Validate all retained files offline")
    mode.add_argument("--fetch", action="store_true", help="Fetch only missing, pinned CMS responses")
    args = parser.parse_args()
    data = rows(fetch=args.fetch)
    print(f"Verified {sum(r[4] for r in data):,} PSPS cells and {len(data)} national rows.")


if __name__ == "__main__":
    main()
