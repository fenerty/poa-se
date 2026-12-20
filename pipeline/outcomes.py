"""Restore or verify two specific CMS Care Compare heart failure outcomes."""

import argparse
import csv
import io
import json
import re
import urllib.request
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

if __package__:
    from .capture import digest, save
else:
    from capture import digest, save

ROOT = Path(__file__).resolve().parents[1]
RAW = Path("data/raw/outcomes")
LOCK = Path("config/outcomes.lock.json")
OUTPUT = RAW / "measures.csv"
CMS = "https://data.cms.gov/provider-data/"
# A later publication can change one table without replacing the other.
MEASURES = {
    "ynj2-r877": ("MORT_30_HF", "2022-07-01", "2025-06-30", "2026-12-07",
                  "Complications_and_Deaths-Hospital.csv"),
    "632h-zaca": ("READM_30_HF", "2023-07-01", "2025-06-30", "2026-11-12",
                  "Unplanned_Hospital_Visits-Hospital.csv"),
}
FIELDS = ("ccn", "measure", "begin", "end", "score", "denominator", "lower", "higher",
          "footnote", "status", "source_record", "source", "name", "state", "comparison")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate(lock):
    require(tuple(e["id"] for e in lock["editions"]) == tuple(MEASURES), "Unexpected outcome editions")
    require(lock["output"]["path"] == OUTPUT.as_posix() and lock["output"]["columns"] == list(FIELDS),
            "Unexpected outcome output")
    for e in lock["editions"]:
        dataset = e["id"]
        measure, begin, end, release, filename = MEASURES[dataset]
        require((e["measure"], e["begin"], e["end"], e["publisher_date"]) == (measure, begin, end, release),
                f"Unexpected period or edition for {dataset}")
        require(e["path"] == (RAW / filename).as_posix() and e["encoding"] == "utf-8-sig"
                and e["url"].startswith(CMS + "sites/default/files/resources/")
                and e["url"].endswith("/" + filename) and 0 < e["bytes"] < 35_000_000
                and datetime.fromisoformat(e["captured_at"]).tzinfo == UTC,
                f"Unexpected input for {dataset}")
        # The CMS metadata API follows the latest release. Restore its original response from the lock.
        raw = e["metadata_json"].encode()
        require(e["metadata_path"] == (RAW / (dataset + ".json")).as_posix()
                and e["metadata_url"] == CMS + "api/1/metastore/schemas/dataset/items/" + dataset
                and len(raw) == e["metadata_bytes"] and digest(raw) == e["metadata_sha256"],
                f"Metadata hash or path mismatch for {dataset}")
        meta = json.loads(raw)
        require(meta["identifier"] == dataset and meta["released"] == release
                and meta["modified"] == e["modified"] and meta["landingPage"] == e["catalog"]
                and meta["distribution"][0]["downloadURL"] == e["url"], f"CMS edition mismatch for {dataset}")


def value(raw):
    if raw == "Not Available":
        return ""
    require(re.fullmatch(r"\d+(?:\.\d+)?", raw) and 0 <= Decimal(raw) <= 100,
            f"Unexpected CMS percentage {raw!r}")
    return raw


def normalize(entry, data):
    measure, expected_begin, expected_end, _, _ = MEASURES[entry["id"]]
    rows = csv.DictReader(io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig", newline=""), strict=True)
    fields = {"Facility ID", "Facility Name", "State", "Measure ID", "Measure Name", "Start Date", "End Date",
              "Denominator", "Score", "Lower Estimate", "Higher Estimate", "Footnote", "Compared to National"}
    require(fields.issubset(rows.fieldnames or []) and len(set(rows.fieldnames)) == len(rows.fieldnames),
            "Unexpected CMS column layout")
    selected = {}
    n = 0
    for n, row in enumerate(rows, 1):
        require(None not in row and None not in row.values(), f"Malformed CSV record {n}")
        if row["Measure ID"] != measure:
            continue
        ccn = row["Facility ID"]
        require(re.fullmatch("[0-9A-Z]{6}", ccn) and ccn not in selected, f"Invalid or duplicate CCN {ccn}")
        begin, end = [datetime.strptime(row[key], "%m/%d/%Y").date().isoformat()
                      for key in ("Start Date", "End Date")]
        require((begin, end) == (expected_begin, expected_end), f"Unexpected {measure} period for {ccn}")
        require(row["Measure Name"] == entry["measure_name"], f"Unexpected CMS label for {measure}")
        score, lower, higher = [value(row[key]) for key in ("Score", "Lower Estimate", "Higher Estimate")]
        denominator = row["Denominator"]
        if denominator == "Not Available":
            denominator = ""
        note = row["Footnote"]
        # Conditions specific to these editions. Review new codes and newly released intervals explicitly.
        if score:
            require(denominator.isdigit() and int(denominator) >= 25 and note in ("", "23", "29"),
                    f"Review {measure} denominator or numeric footnote at {ccn}")
        else:
            require(not denominator and note in ("1", "5", "7", "19"),
                    f"Review {measure} suppression at {ccn}")
        require(not lower and not higher and row["Compared to National"] == "Not Available",
                f"Revisit CMS interval and national comparison guidance for {measure}")
        selected[ccn] = dict(ccn=ccn, measure=measure, begin=begin, end=end, score=score,
                             denominator=denominator, lower=lower, higher=higher, footnote=note,
                             status="reported" if score else "unavailable", source_record=n,
                             source=entry["id"], name=row["Facility Name"], state=row["State"],
                             comparison=row["Compared to National"])
    require(n == entry["rows"] and selected, f"Unexpected row count or missing measure {measure}")
    return list(selected.values())


def export(batches):
    text = io.StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    counts = {"rows": 0, "measures": {}}
    for e, data in batches:
        require(len(data) == e["bytes"] and digest(data) == e["sha256"], f"CSV mismatch for {e['id']}")
        selected = normalize(e, data)
        writer.writerows(selected)
        counts["rows"] += len(selected)
        reported = sum(row["status"] == "reported" for row in selected)
        notes = Counter(row["footnote"] or "none" for row in selected)
        counts["measures"][e["measure"]] = dict(rows=len(selected), reported=reported,
            unflagged=notes["none"], unavailable=len(selected) - reported, footnotes=dict(sorted(notes.items())))
    return text.getvalue().encode(), counts


def download(entry):
    with urllib.request.urlopen(entry["url"], timeout=90) as response:
        require(response.status == 200 and response.geturl() == entry["url"], "Unexpected CMS response")
        return response.read(entry["bytes"] + 1)


def run(*, fetch=False, verify=False):
    require(not (fetch and verify), "--verify is offline")
    lock = json.loads((ROOT / LOCK).read_bytes())
    validate(lock)
    pending, batches = {}, []
    for entry in lock["editions"]:
        raw, meta = ROOT / entry["path"], ROOT / entry["metadata_path"]
        if fetch and not raw.exists():
            data = pending[raw] = download(entry)
        else:
            data = raw.read_bytes()
        if verify or meta.exists():
            require(meta.read_bytes() == entry["metadata_json"].encode(), "CMS metadata differs from lock")
        else:
            pending[meta] = entry["metadata_json"].encode()
        batches.append((entry, data))
    output, counts = export(batches)
    require(counts == lock["counts"] and counts["rows"] == lock["output"]["rows"], "Outcome counts differ")
    require(len(output) == lock["output"]["bytes"] and digest(output) == lock["output"]["sha256"],
            "Outcome extract differs from lock")
    path = ROOT / OUTPUT
    if verify or path.exists():
        require(path.read_bytes() == output, "Outcome extract mismatch")
    else:
        pending[path] = output
    for path, data in pending.items():
        save(path, data)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="verify all local files offline without writing")
    mode.add_argument("--fetch", action="store_true", help="restore missing CSVs at pinned URLs")
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True))
