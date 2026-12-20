"""Build a dated PECOS and NPPES hospital identity bridge without selecting matches."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import tempfile
import urllib.request
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

if __package__:
    from .capture import digest, save
else:
    from capture import digest, save


ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("config/npi.lock.json")
RAW = Path("data/raw/npi")
OUTPUT = RAW / "providers.csv"
PECOS = "2024-12-05"
NPPES = "2026-12-14"
URLS = {
    "enrollments": "https://data.cms.gov/sites/default/files/2024-12/0b60b159-56e3-4c48-94e6-15d11eb3f1d0/Hospital_Enrollments_2024.12.05.csv",
    "additional": "https://data.cms.gov/sites/default/files/2024-12/Hospital_Additional_NPIs_2024.12.05.csv",
    "nppes": "https://download.cms.gov/nppes/NPPES_Data_Dissemination_December_2026_V2.zip",
}
# Select only the columns needed to verify Type 2 organization names and
# practice locations. The pinned header and source digest guard these positions.
SUBSETS = {
    "npidata": (0, 1, 2, 4, 11, 12, 28, 29, 30, 31, 32, 36, 37, 39, 40),
    "othername": (0, 1, 2, 3),
}
KINDS = {"3": "dba", "4": "former", "5": "other"}
FIELDS = ("ccn enrollment_id npi npi_role source name_kind name address address2 city state zip "
          "as_of enumerated updated source_record enrollment_record additional_record npi_record "
          "name_created shared_ccns").split()


def csv_data(data):
    return csv.DictReader(io.TextIOWrapper(io.BytesIO(data), encoding="cp1252", newline=""),
                          strict=True)


def pecos_links(enrollments, additional):
    """Keep each explicit edge, including additional NPIs and shared NPIs."""
    extra = defaultdict(list)
    for num, row in enumerate(csv_data(additional), 1):
        extra[row["ENROLLMENT ID"]].append((row["NPI"], "additional", num))
    seen = set()
    for num, row in enumerate(csv_data(enrollments), 1):
        eid = row["ENROLLMENT ID"]
        if not eid or eid in seen or not re.fullmatch("[0-9A-Z]{6,9}", row["CCN"]):
            raise ValueError(f"Invalid PECOS enrollment on data record {num}")
        seen.add(eid)
        others = extra.pop(eid, [])
        if row["MULTIPLE NPI FLAG"] != ("Y" if others else "N"):
            raise ValueError(f"Additional NPI flag mismatch for {eid}")
        for npi, role, aux in [(row["NPI"], "primary", ""), *others]:
            if not re.fullmatch("[0-9]{10}", npi):
                raise ValueError(f"Invalid NPI for {eid}")
            yield row, num, npi, role, aux
    if extra:
        raise ValueError("Additional NPI references missing enrollment")


def iso(value):
    return datetime.strptime(value, "%m/%d/%Y").date().isoformat() if value else ""


def csv_rows(data):
    return csv.reader(io.TextIOWrapper(io.BytesIO(data), encoding="utf-8", newline=""), strict=True)


def normalize(links, npidata, othername):
    """One row per source name and enrollment-to-NPI edge. No affiliation inference."""
    ccns = defaultdict(set)
    for row, _, npi, _, _ in links:
        ccns[npi].add(row["CCN"])
    registry = {}
    for data in csv_rows(npidata):
        num, npi = data[:2]
        if npi in registry or npi not in ccns or len(data) != 16:
            raise ValueError(f"Unexpected or duplicate registry record {num}")
        registry[npi] = data
    if set(registry) != set(ccns):
        raise ValueError("Registry coverage changed")
    names = defaultdict(list)
    for record, npi, name, code, created in csv_rows(othername):
        if npi not in registry or code not in KINDS:
            raise ValueError(f"Unexpected name record {record}")
        names[npi].append((record, name, KINDS[code], iso(created)))
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(FIELDS)
    stats = Counter()
    for row, enrollment, npi, role, extra in links:
        base = [row["CCN"], row["ENROLLMENT ID"], npi, role]
        addr = [row[k] for k in ("ADDRESS LINE 1", "ADDRESS LINE 2", "CITY", "STATE", "ZIP CODE")]
        for kind, key in (("legal", "ORGANIZATION NAME"), ("dba", "DOING BUSINESS AS NAME")):
            if row[key].strip():
                writer.writerow([*base, "PECOS", kind, row[key], *addr, PECOS, "", "", enrollment,
                                 enrollment, extra, "", "", len(ccns[npi])])
                stats["pecos_" + kind] += 1
        (record, _, entity, replaced, legal, _, _, street, line2, city, state, zipcode,
         enumerated, updated, deactivated, reactivated) = registry[npi]
        if entity != "2" or replaced or (deactivated and iso(reactivated) < iso(deactivated)):
            continue
        # NPPES supplies other names as a separate reference file. The primary
        # file contains a placeholder when this provider has additional names.
        for src, name, kind, created in [(record, legal, "legal", ""), *names[npi]]:
            if not name.strip() or name == "<UNAVAIL>":
                raise ValueError(f"Missing NPPES name for {npi}")
            writer.writerow([*base, "NPPES", kind, name, street, line2, city, state, zipcode,
                             NPPES, iso(enumerated), iso(updated), src, enrollment, extra,
                             record, created, len(ccns[npi])])
            stats["nppes_" + kind] += 1
    output = stream.getvalue().encode("utf-8")
    return output, {
        "rows": stats.total(), "by_name_kind": dict(stats),
        "enrollments": sum(role == "primary" for _, _, _, role, _ in links),
        "additional": sum(role == "additional" for _, _, _, role, _ in links),
        "unique_npis": len(ccns), "shared_npis": sum(len(ids) > 1 for ids in ccns.values()),
        "type2_npis": sum(r[2] == "2" for r in registry.values()),
        "deactivated_npis": sum(bool(r[14] and not r[15]) for r in registry.values()),
        "other_name_rows": sum(map(len, names.values())),
    }


def validate(lock):
    editions = lock["editions"]
    if len(editions) != len(URLS) or {s["id"] for s in editions} != set(URLS):
        raise ValueError("Unexpected CMS source set")
    for item in editions:
        url = URLS[item["id"]]
        expected_date = NPPES if item["id"] == "nppes" else PECOS
        if (item["url"] != url or item["edition"] != expected_date
                or item["path"] != (RAW / url.split("/")[-1]).as_posix()
                or not 0 < item["bytes"] <= 2_000_000_000
                or datetime.fromisoformat(item["captured_at"]).tzinfo is None):
            raise ValueError("Unexpected CMS source, path or edition")
    if set(lock["subsets"]) != set(SUBSETS):
        raise ValueError("Unexpected NPPES subset set")
    for key, item in lock["subsets"].items():
        if (item["member"] != key + "_pfile_20050523-20261213.csv"
                or item["path"] != (RAW / (key + "_pfile.subset.csv")).as_posix()):
            raise ValueError("Unexpected NPPES member or path")
    if lock["output"]["path"] != OUTPUT.as_posix() or lock["output"]["columns"] != FIELDS:
        raise ValueError("Unexpected provider bridge contract")


def check(artifact, size, sha):
    if size != artifact["bytes"] or sha != artifact["sha256"]:
        raise ValueError(f"Size or SHA-256 mismatch for {artifact['path']}")


def verify_file(path, artifact):
    with path.open("rb") as source:
        check(artifact, path.stat().st_size, hashlib.file_digest(source, "sha256").hexdigest())


def restore(item, path):
    """Stream the national ZIP to disk. Refuse redirects or changed bytes."""
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = None
    try:
        with urllib.request.urlopen(item["url"], timeout=120) as response:
            if response.status != 200 or response.geturl() != item["url"]:
                raise ValueError("Unexpected CMS response")
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
                tmp = Path(f.name)
                while block := response.read(4 * 1024 * 1024):
                    if f.tell() + len(block) > item["bytes"]:
                        raise ValueError("CMS response exceeds pinned length")
                    f.write(block)
        verify_file(tmp, item)
        if os.name == "nt":
            tmp.rename(path)
        else:
            os.link(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def subset(archive, key, meta, wanted):
    """Project the pinned ZIP member, filtering by exact quoted NPI before CSV parsing.

    These two pinned members contain one physical line per record. Validate
    that invariant for every line, failing closed on an unexpected layout.
    """
    if archive.getinfo(meta["member"]).file_size != meta["member_bytes"]:
        raise ValueError("Unexpected NPPES member size")
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    keep = SUBSETS[key]
    count = retained = 0
    with archive.open(meta["member"]) as source:
        if digest(source.readline()) != meta["header_sha256"]:
            raise ValueError("NPPES header changed")
        for count, line in enumerate(source, 1):
            if not line.startswith(b'"') or line[11:13] != b'",' or not line[1:11].isdigit():
                raise ValueError(f"Unexpected {key} layout at data record {count}")
            if line[1:11] in wanted:
                row = next(csv.reader([line.decode("utf-8")], strict=True))
                writer.writerow([count, *(row[i] for i in keep)])
                retained += 1
    if count != meta["rows"] or retained != meta["retained_rows"]:
        raise ValueError("NPPES source or filtered count changed")
    return out.getvalue().encode("utf-8")


def run(*, fetch=False, verify=False, replay=False):
    """Verify all hashes and reconstruct the bridge. Replay also re-scans the ZIP."""
    if verify and (fetch or replay):
        raise ValueError("--verify is offline and read-only")
    lock = json.loads((ROOT / LOCK).read_text(encoding="utf-8"))
    validate(lock)
    sources = {}
    for item in lock["editions"]:
        path = ROOT / item["path"]
        if fetch and not path.exists():
            restore(item, path)
        verify_file(path, item)
        sources[item["id"]] = path
    links = list(pecos_links(sources["enrollments"].read_bytes(),
                             sources["additional"].read_bytes()))
    selected = {npi.encode("ascii") for _, _, npi, _, _ in links}
    parts = {}
    with zipfile.ZipFile(sources["nppes"]) as archive:
        for key, item in lock["subsets"].items():
            path = ROOT / item["path"]
            if replay or (not verify and not path.exists()):
                data = subset(archive, key, item, selected)
                check(item, len(data), digest(data))
                save(path, data)
            parts[key] = path.read_bytes()
            check(item, len(parts[key]), digest(parts[key]))
    bridge, stats = normalize(links, **parts)
    if stats != lock["counts"]:
        raise ValueError("Provider evidence counts changed")
    check(lock["output"], len(bridge), digest(bridge))
    if not verify:
        save(ROOT / OUTPUT, bridge)
    verify_file(ROOT / OUTPUT, lock["output"])
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Restore missing pinned inputs from CMS")
    mode.add_argument("--verify", action="store_true", help="Verify files and bridge offline")
    mode.add_argument("--replay", action="store_true", help="Also re-scan the national NPPES ZIP")
    print(json.dumps(run(**vars(p.parse_args())), sort_keys=True))
