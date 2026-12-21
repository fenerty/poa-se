"""Replay the wage analyses from pinned records. Browser files are delivery outputs only."""
import argparse
from functools import cached_property
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from pipeline.ancillary import serialize
from pipeline.investigations import ROOT, need

# The payment study and the wage studies share one provider file. Keep the
# release link for the portable audit, but extract the file from its source.
# Review these pins together when selecting a new payment study.
PAYMENT_EDITION = "70afea75f13c05e9"
IPSF_MEMBER = "2026Q4/IPSF/parquet/IPSF_INP_2026-11-19.parquet"
IPSF_SHA256 = "2faa7140701079f1f528b67480bcb9628b294d08ecc6c85eeacd04eceef6735e"


def ipsf27(path):
    """Use only the inpatient member of the already hash-checked CMS archive."""
    with ZipFile(path) as archive:
        members = [n for n in archive.namelist() if "/IPSF_INP_2" in n and n.endswith(".parquet")]
        need(members == [IPSF_MEMBER], "Unexpected FY27 inpatient file")
        data = archive.read(IPSF_MEMBER)
    need(sha256(data).hexdigest() == IPSF_SHA256, "Changed FY27 inpatient file")
    return data


class WageRun:
    """Evaluate each upstream study once. A new invocation gets a fresh cache."""

    @cached_property
    def wage(self):
        from pipeline import wage
        return wage.verify()

    @cached_property
    def connecticut(self):
        from pipeline import connecticut
        return connecticut.verify(self)

    @cached_property
    def retirement(self):
        from pipeline import retirement
        return retirement.verify(self)

    @cached_property
    def dempsey(self):
        from pipeline import dempsey_records
        return dempsey_records.verify(self)


def payloads(run):
    """Complete all calculations and lineage checks before touching a selected file."""
    parent = PAYMENT_EDITION
    results = {}
    for name, variable in (("wage", "WAGE"), ("connecticut", "CT"),
                           ("retirement", "RETIREMENT"), ("dempsey", "DEMPSEY")):
        result = getattr(run, name)
        need(result["parent"] == parent, f"Wrong parent for {name}")
        parent = result["id"]
        body = {k: v for k, v in result.items() if k != "id"}
        need(sha256(serialize(body)).hexdigest()[:16] == parent, f"Changed result for {name}")
        results[name] = f"window.POA_{variable} = ".encode() + serialize(result) + b";\n"
    return results


def replay(build=False, site=ROOT/"site"):
    run = WageRun()
    results = payloads(run)
    if build:
        with TemporaryDirectory(dir=site, prefix=".stage-wage-") as staging:
            for name, data in results.items():
                (Path(staging)/f"{name}-data.js").write_bytes(data)
            for path in Path(staging).iterdir():
                path.replace(site/path.name)
    for name, data in results.items():
        need((site/f"{name}-data.js").read_bytes() == data, f"Changed {name} delivery")
        print(name, getattr(run, name)["id"], len(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--verify", action="store_true")
    replay(build=parser.parse_args().build)
