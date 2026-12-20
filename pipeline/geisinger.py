"""Build or verify the separate, reviewed Geisinger timeline from locked atlas records."""
import argparse
import hashlib
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path("config/geisinger.json")
OUTPUT = Path("site/geisinger-data.js")


def digest(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def assignment(path, name):
    text = (ROOT / path).read_text(encoding="utf-8").strip()
    prefix = "window." + name + " = "
    if not text.startswith(prefix) or not text.endswith(";"):
        raise ValueError(f"Invalid browser data {path}")
    return json.loads(text[len(prefix):-1])


def periods(reports, effective):
    """Use the nearest eligible full periods strictly outside the stated date."""
    if not effective:
        return []
    result = []
    for side, field, direction in (("before", "ends", -1), ("after", "starts", 1)):
        choices = []
        for year, row in reports:
            days = (date.fromisoformat(row[field]) - date.fromisoformat(effective)).days * direction
            if row["disposition"] == "Included" and 0 < days <= 366:
                choices.append((days, year, row))
        if choices:
            distance, year, row = min(choices, key=lambda x: x[0])
            if sum(d == distance for d, _, _ in choices) != 1:
                raise ValueError("Ambiguous report period")
            result.append(dict(side=side, report=row["report_id"], first=row["starts"], last=row["ends"],
                               margin=100 * row["service_income"] / row["revenue"],
                               record=row["csv_record"], file_year=year))
    return result


def build():
    config = json.loads((ROOT / CONFIG).read_bytes())
    atlas = assignment("site/release.js", "MOC_RELEASE")
    watch = assignment("site/watch-data.js", "MOC_WATCH")
    if (config["atlas"] != atlas["id"] or config["watch"] != watch["id"]
            or watch["inputs"]["atlas"] != atlas["id"]):
        raise ValueError("Review the updated atlas or leadership register before rebuilding")
    directory = Path("site/data") / atlas["id"]
    manifest = json.loads((ROOT / directory / "manifest.json").read_bytes())
    inputs = dict(atlas=atlas["id"], watch=watch["id"], files={
        str(p.as_posix()): digest(p) for p in (CONFIG, Path("pipeline/geisinger.py"),
                                              directory / "manifest.json", Path("site/watch-data.js"))})
    if digest("site/release.js") != manifest["site"]["release.js"]["sha256"]:
        raise ValueError("Atlas metadata changed")
    by_ccn = {ccn: [] for ccn in config["hospitals"]}
    for year in atlas["years"]:
        file = f"{year}.js"
        if digest(directory / file) != manifest["site"][file]["sha256"]:
            raise ValueError(f"Atlas data changed for {year}")
        for values in assignment(directory / file, f"MOC_ROWS['{atlas['id']}-{year}']"):
            if values[0] in by_ccn:
                by_ccn[values[0]].append((year, dict(zip(atlas["columns"], values, strict=True))))

    events = []
    ids = {e["id"] for e in watch["events"]}
    checked = date.fromisoformat(config["checked"])
    for item in config["events"]:
        kind = item["event_type"]
        effective = item["effective"]
        if (item["id"] in ids or not item["id"].startswith("geisinger-")
                or date.fromisoformat(item["publication_date"]) > checked
                or urlsplit(item["url"]).scheme != "https" or not item["locator"]
                or (kind == "role_observation" and effective)):
            raise ValueError(f"Invalid event {item['id']}")
        if "reporting" in item:
            a=item["reporting"]
            if (urlsplit(a["url"]).scheme!="https" or not a["locator"] or
                    not a["publisher"] or date.fromisoformat(a["published"])>checked):
                raise ValueError("Invalid supplemental reporting source")
        ids.add(item["id"])
        records = []
        for loc in item.pop("records"):
            row, = [r for y, r in by_ccn[loc["ccn"]] if y == loc["year"] and r["csv_record"] == loc["record"]]
            if row["state"] != "PA" or "GEISINGER" not in row["hospital"]:
                raise ValueError(f"Recheck anchor {loc}")
            records.append(dict(**loc, name=row["hospital"], city=row["city"], state=row["state"]))
        ccn = records[0]["ccn"]
        basis = "undated" if not effective else "affiliation" if kind == "affiliation" else "scheduled"
        events.append(dict(**item, checked=config["checked"], ccn=ccn, hospital=config["hospitals"][ccn],
                           related_ccns=[r["ccn"] for r in records[1:]], cms_records=records,
                           date_basis=basis, changes_shared=None, reporting_year=None, source_type="public_notice",
                           periods=periods(by_ccn[ccn], effective)))
    payload = dict(inputs=inputs, checked=config["checked"], events=events)
    payload["id"] = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
    return payload


def run(verify=False):
    result = build()
    js = "window.MOC_GEISINGER = " + json.dumps(result, separators=(",", ":"), allow_nan=False) + ";\n"
    if verify:
        if (ROOT / OUTPUT).read_bytes() != js.encode():
            raise ValueError("Geisinger browser data differ from the reviewed release")
    else:
        (ROOT / OUTPUT).write_bytes(js.encode())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Compare the saved release without writing")
    release = run(parser.parse_args().verify)
    print(release["id"], len(release["events"]), "Geisinger notices")
