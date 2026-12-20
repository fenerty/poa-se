"""Select tax year 2024 Schedule H, Part VI line 6 narratives without inferring ownership.

By default, build the CSV offline. --fetch restores missing original bytes.
--verify checks both files without network access or writes.
"""
import argparse
import csv
import io
import json
import re
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path

if __package__:
    from .capture import digest, save
else:
    from capture import digest, save

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/narratives.lock.json")
RAW = Path("data/raw/narratives/SH-P06-T99-SUPPLEMENTAL-INFO-2024.CSV")
OUTPUT = Path("data/raw/narratives/system-notes.csv")
URL = "https://nccs-efile.s3.us-east-1.amazonaws.com/public/efile_v3_1/" + RAW.name
MAX_BYTES = 200_000_000
FIELDS = ["oid", "reference", "description", "source_record"]
HEADER = ("EIN2 OBJECTID ORG_EIN ORG_NAME_L1 ORG_NAME_L2 RETURN_AMENDED_X "
          "RETURN_GROUP_X RETURN_PARTIAL_X RETURN_TAXPER_DAYS RETURN_TIME_STAMP "
          "RETURN_TYPE TAX_PERIOD_BEGIN_DATE TAX_PERIOD_END_DATE TAX_YEAR URL VERSION "
          "TABLE_ID SH_06_EXPLANATION_TEXT SH_06_RETURN_REFERENCE").split()

# Match the entire normalized heading, never fragments of the explanation.
# Filers also type AFFILATED and abbreviate continuations as CON'T or CONTD.
PART = r"(?:PART|PT) (?:VI|6)"
TITLE = r"AFFILI?ATED HEALTH ?CARE SYSTEMS?"
CONT = r"(?:CONT|CONTD|CONTINUED|CONTINUATION|END)"
LABEL = rf"(?:{TITLE}(?: INFORMATION)?|DESCRIPTION OF AFFILIATED (?:GROUP|SYSTEM)|AFFILIATION)"
LINE_SIX = re.compile(
    rf"{PART} (?:(?:LINE|LN|QUESTION|ITEM) )?0?6(?: {LABEL})?(?: {CONT})?"
)
HEADING = re.compile(rf"(?:{PART} )?(?:0?6 )?{TITLE}(?: {CONT})?")


def classify(reference):
    """Return a mutually exclusive reason from the reference column alone."""
    text = reference.upper().replace("'", "").replace("’", "")
    text = re.sub("[^A-Z0-9]+", " ", text).strip()
    text = re.sub(r"^(?:FORM 990 )?(?:SCHEDULE|SCH) H (?:FORM 990 )?", "", text)
    if LINE_SIX.fullmatch(text):
        return "part_vi_line_6"
    if HEADING.fullmatch(text):
        return "affiliation_heading"
    if re.fullmatch(rf"FORM 990 {PART} LINE 6", text):
        return "ambiguous_form"
    if re.match(rf"{PART} LINES? ", text) and re.search(r"\b6\b", text):
        return "unresolved_line_6"
    return "other_reference"


def normalize(data):
    rows = csv.DictReader(io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig", newline=""),
                          strict=True)
    if rows.fieldnames != HEADER:
        raise ValueError("Unexpected NCCS Part VI schema")
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    all_ids, included = set(), Counter()
    reasons = Counter()
    total = 0
    for total, row in enumerate(rows, 1):
        if None in row or None in row.values():
            raise ValueError(f"Wrong field count at data record {total}")
        oid = row["OBJECTID"]
        if not re.fullmatch(r"OID-[0-9]{18}", oid) or row["TAX_YEAR"] != "2024":
            raise ValueError(f"Unexpected object ID or year at data record {total}")
        all_ids.add(oid)
        ref, text = row["SH_06_RETURN_REFERENCE"], row["SH_06_EXPLANATION_TEXT"]
        reason = classify(ref)
        if reason in ("part_vi_line_6", "affiliation_heading"):
            if text.strip():
                writer.writerow([oid, ref, text, total])
                included[oid] += 1
            else:
                reason = "empty_description"
        reasons[reason] += 1
    if not total:
        raise ValueError("Empty Part VI file")
    return out.getvalue().encode("utf-8"), {
        "rows": total,
        "unique_oids": len(all_ids),
        "included_rows": included.total(),
        "included_oids": len(included),
        "multiple_rows_oids": sum(n > 1 for n in included.values()),
        "excluded_rows": total - included.total(),
        "reasons": dict(sorted(reasons.items())),
    }


def download(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        if response.status != 200 or response.geturl() != URL:
            raise ValueError("Unexpected NCCS response")
        if int(response.headers.get("Content-Length", 0)) > MAX_BYTES:
            raise ValueError("NCCS CSV exceeds 200 MB")
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("NCCS CSV exceeds 200 MB")
        return data


def verify_bytes(data, artifact):
    if len(data) != artifact["bytes"] or digest(data) != artifact["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch for {artifact['path']}")


def run(*, fetch=False, verify=False):
    if fetch and verify:
        raise ValueError("--verify is offline")
    lock = json.loads((ROOT / LOCK).read_text(encoding="utf-8"))
    if (lock["year"] != 2024 or lock["url"] != URL or lock["publisher_url"] != URL
            or lock["path"] != RAW.as_posix() or lock["output"]["path"] != OUTPUT.as_posix()
            or not 0 < lock["bytes"] <= MAX_BYTES
            or datetime.fromisoformat(lock["captured_at"]).tzinfo is None):
        raise ValueError("Unexpected Part VI source or edition")
    source = ROOT / RAW
    if fetch and not source.exists():
        data = download(lock["url"])
        verify_bytes(data, lock)
        save(source, data)
    data = source.read_bytes()
    verify_bytes(data, lock)
    result, counts = normalize(data)
    if counts != lock["counts"]:
        raise ValueError("Part VI coverage differs from the pinned edition")
    verify_bytes(result, lock["output"])
    if not verify:
        save(ROOT / OUTPUT, result)
    verify_bytes((ROOT / OUTPUT).read_bytes(), lock["output"])
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Restore a missing source")
    mode.add_argument("--verify", action="store_true", help="Check both files offline")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
