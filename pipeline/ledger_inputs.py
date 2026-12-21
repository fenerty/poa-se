"""Small guide and tracker inputs derived from the selected analytical releases."""
import argparse
import json


def projection(mission, study, panel, atlas_id):
    if not (mission["inputs"]["finance"] == study["inputs"]["atlas"] == atlas_id
            and study["inputs"]["mission"] == mission["id"]
            and panel["inputs"]["study"] == study["id"]):
        raise ValueError("Inconsistent ledger parents")

    def metadata(data):
        return {key: data[key] for key in ("id", "built", "inputs", "stats")}

    # The ledgers render edition receipts and counts. The analytical pages own
    # the complete filings, provider lists, pay records and study observations.
    return {
        "mission": dict(metadata(mission), pay={"stats": mission["pay"]["stats"]}),
        "study": dict(metadata(study), overlapCount=len(study["overlaps"])),
        "panel": dict(metadata(panel), sources=panel["sources"]),
    }


def encode(data):
    body = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    return b"window.POA_LEDGER_INPUTS = " + body.encode() + b";\n"


def verify(payload, mission, study, panel, atlas_id):
    if payload != encode(projection(mission, study, panel, atlas_id)):
        raise ValueError("Outdated ledger inputs. Run python -B -m pipeline.ledger_inputs --build")


def run(build):
    from pipeline import capture, portable

    names = ["mission-data.js", "study-data.js", "panel-data.js"]
    parents = [portable.assignment(name) for name in names]
    atlas_id = portable.assignment("release.js")["id"]
    site = portable.ROOT / "site"
    path = site / "ledger-inputs.js"
    if build:
        blob = encode(projection(*parents, atlas_id))
        if not path.exists() or path.read_bytes() != blob:
            capture.save(path, blob, replace=True)
    verify(path.read_bytes(), *parents, atlas_id)
    before = sum((site / name).stat().st_size for name in names)
    print(f"Verified {path.name} ({path.stat().st_size:,} bytes from {before:,} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--verify", action="store_true")
    run(parser.parse_args().build)
