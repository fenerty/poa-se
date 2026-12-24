"""How much did the population behind the Medicare claims change?

Keep one CMS beneficiary-residence record per month and geography. The
national rows already include the states. Part A and Part B overlap, and
only Part A fits the inpatient counts. See docs/enrollment.md for rates.
"""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from shutil import copyfileobj
from tempfile import TemporaryFile
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "data/enrollment"
LOCK = ROOT / "config/enrollment.lock.json"
LOCK_SHA256 = "f444dea746a3c5c9f84efb0fc01ae08e2b4bd898046b8fcdf5284ba70b8b1c56"
MONTHS = ("January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December")
# CMS puts both parts first in the CSV. Select by name so neither the
# physical order nor an accidental lexical sort can swap the denominators.
FIELDS = tuple(part + plan for part in ("", "A_", "B_", "A_B_")
               for plan in ("TOT_BENES", "ORGNL_MDCR_BENES", "MA_AND_OTH_BENES"))


def sources():
    """Pin one cumulative edition. Appending recent editions repeats prior months."""
    raw = LOCK.read_bytes()
    if sha256(raw).hexdigest() != LOCK_SHA256:
        raise ValueError("Changed enrollment lock. Review the new edition before use.")
    return json.loads(raw)["files"]


def _verify(stream, source, staged=None):
    """Hash a bounded stream, keeping the 217 MB source out of memory."""
    digest = sha256()
    size = 0
    while chunk := stream.read(1024 * 1024):
        size += len(chunk)
        if size > source["bytes"]:
            raise ValueError("Oversized CMS enrollment source")
        digest.update(chunk)
        if staged is not None:
            staged.write(chunk)
    if size != source["bytes"] or digest.hexdigest() != source["sha256"]:
        raise ValueError("Changed CMS enrollment source")


def _retained(source, fetch):
    """Only restore missing files and verify before writing the retained copy."""
    path = HOME / f"medicare-{source['edition']}.csv"
    if path.resolve() != path:
        raise ValueError("Unexpected enrollment source path")
    if fetch and not path.exists():
        HOME.mkdir(parents=True, exist_ok=True)
        with TemporaryFile(dir=HOME) as staged:
            with urlopen(source["url"], timeout=180) as response:
                _verify(response, source, staged)
            staged.seek(0)
            with path.open("xb") as output:
                copyfileobj(staged, output)
    else:
        with path.open("rb") as retained:
            _verify(retained, source)
    return path


def _count(value):
    """Keep primary and complementary suppressions NULL, even when inferable."""
    if value == "*":
        return None
    if not re.fullmatch(r"[0-9]+(?:\.0+)?", value):
        raise ValueError("Unexpected enrollment count")
    count = int(value.partition(".")[0])
    if 0 < count < 11:
        raise ValueError("Check CMS enrollment suppression")
    return count


def _check_counts(values, line):
    """Reconcile disclosed plans and the overlap between Parts A and B."""
    for i in range(0, 12, 3):
        total, original, other = values[i:i+3]
        if None not in (total, original, other) and total != original + other:
            raise ValueError(f"Enrollment plans disagree at source row {line}")
    for i in range(3):
        total, a, b, both = values[i::3]
        if None not in (total, a, b, both) and (total != a + b - both or both > min(a, b)):
            raise ValueError(f"Medicare parts disagree at source row {line}")


def _extract(stream, expected_records):
    """Read only national and state-level monthly rows, preserving CSV locators."""
    reader = csv.reader(stream)
    header = next(reader)
    indexes = [header.index(field) for field in FIELDS]
    monthly = {}
    annual = {}
    line = 1
    for line, record in enumerate(reader, 2):
        if record[2] == "County":
            continue
        year_text, label, level, state, name, county, fips = record[:7]
        fips = fips.strip()  # Five spaces in the national and foreign rows.
        year = int(year_text)
        if (level != ("National" if state == "US" else "State")
                or county != ("Unknown" if state == "UK" else "Total")
                or not re.fullmatch(r"[A-Z]{2}", state)
                or not re.fullmatch("" if state in ("US", "FO") else r"[0-9]{2}", fips)):
            raise ValueError(f"Unexpected enrollment geography at source row {line}")
        if label == "Year":
            # These rows are rounded annual means. Use the national figures
            # as a cross-check, never as extra months in the denominator.
            if state == "US":
                annual[year] = tuple(_count(record[i]) for i in indexes)
            continue
        month = MONTHS.index(label) + 1
        key = year, month, state
        if key in monthly:
            raise ValueError(f"Duplicate enrollment month at source row {line}")
        counts = tuple(_count(record[i]) for i in indexes)
        _check_counts(counts, line)
        monthly[key] = (year, month, level, state, fips or None, name, *counts, line)
    if line - 1 != expected_records:
        raise ValueError("Incomplete enrollment edition")
    _reconcile(monthly, annual)
    return list(monthly.values())


def _reconcile(monthly, annual):
    """Require all published months, including the eight months of 2026."""
    states = {state for _, _, state in monthly}
    periods = [(year, month) for year in range(2013, 2027)
               for month in range(1, 9 if year == 2026 else 13)]
    expected = {(year, month, state) for year, month in periods for state in states}
    if len(states) != 59 or monthly.keys() != expected or annual.keys() != set(range(2013, 2026)):
        raise ValueError("Incomplete Medicare enrollment calendar")
    if sum(row[6:-1].count(None) for row in monthly.values()) != 2456:
        raise ValueError("Unexpected enrollment suppression count")
    for year, controls in annual.items():
        months = [monthly[year, month, "US"][6:-1] for month in range(1, 13)]
        # Integer arithmetic reproduces CMS rounding, including half-years.
        if any(None in values or (sum(values) + 6) // 12 != control
               for values, control in zip(zip(*months), controls)):
            raise ValueError(f"Annual enrollment controls disagree in {year}")


def rows(fetch=False):
    """Read the reviewed snapshot, offline by default."""
    source, = sources()
    path = _retained(source, fetch)
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return _extract(stream, source["rows"])


def attach(db):
    """Expose monthly exposures to the public warehouse without county rows."""
    data = rows()
    db.execute("""CREATE TEMP TABLE medicare_enrollment (
        year INTEGER, month INTEGER, geo_level VARCHAR, state VARCHAR,
        fips VARCHAR, geography VARCHAR,
        total BIGINT, original BIGINT, ma_other BIGINT,
        total_a BIGINT, original_a BIGINT, ma_other_a BIGINT,
        total_b BIGINT, original_b BIGINT, ma_other_b BIGINT,
        total_ab BIGINT, original_ab BIGINT, ma_other_ab BIGINT,
        source_row INTEGER, PRIMARY KEY (year, month, state)
    )""")
    # DuckDB expands the columns in parallel, preserving each source record.
    columns = list(zip(*data))
    db.execute("INSERT INTO medicare_enrollment SELECT " + ", ".join(["unnest(?)"] * len(columns)),
               columns)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true", help="Verify the retained CMS file offline")
    mode.add_argument("--fetch", action="store_true", help="Restore the missing pinned edition")
    args = parser.parse_args()
    data = rows(fetch=args.fetch)
    print(f"Verified {len(data):,} enrollment records across {sum(r[3] == 'US' for r in data)} months.")


if __name__ == "__main__":
    main()
