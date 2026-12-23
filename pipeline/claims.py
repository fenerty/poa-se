"""Build Medicare claims and reimbursement products against a pinned financial release.

Each product retains its original grain. Consumers attach the selected
financial release plus claims tables together, with no new data downloads.
Selection is a single atomic replacement after a complete local build.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import json
import re
from tempfile import TemporaryDirectory

import duckdb
import numpy
import pypdf
import scipy

from pipeline import capture, financial, medicare, claims_view
from pipeline import claims_bridge, claims_origins, claims_payment, claims_service
from pipeline import claims_receipt as receipt
from pipeline.investigations import ROOT, checked, digest, need

HOME = ROOT / "data/claims"
SELECTOR = ROOT / "site/claims-release.js"
# Only the bridge consumes all preceding modules. The order below is also
# the build order. Each module declares all file locks and ordered products.
MODULES = dict(origins=claims_origins, payment=claims_payment,
               service=claims_service, bridge=claims_bridge)
ORDER = {table: order for module in MODULES.values() for table, order in module.ORDER.items()}
FILES = sorted({"pipeline/claims.py", "pipeline/claims_receipt.py", "pipeline/claims_view.py",
                "pipeline/medicare.py", "pipeline/financial.py", "pipeline/financial_receipt.py",
                "pipeline/capture.py", *(file for m in MODULES.values() for file in m.FILES)})


def _parent():
    """Verify the current selection and reject stale financial transformations."""
    data = financial.receipt.decode(financial.SELECTOR.read_bytes(), financial.parents())
    for path, expected in data["manifest"]["files"].items():
        need(digest(path) == expected, "Verify the financial parent before updating claims")
    return data["id"]


def inputs():
    """Include the archived materials, transformations and library versions."""
    sources = [s for module in MODULES.values() for s in module.sources()]
    need(len({r["id"] for r in sources}) == len(sources), "Duplicate claims source ID")
    for item in sources:
        checked(item)
    return dict(schema=1, financial=_parent(), sources=sources,
                software=dict(duckdb=duckdb.__version__, pypdf=pypdf.__version__,
                              scipy=scipy.__version__, numpy=numpy.__version__),
                files={p: digest(p) for p in FILES})


def validate(folder, key):
    """A release is complete only when all of its immutable products agree."""
    info = json.loads((folder / "manifest.json").read_bytes())
    need(info["schema"] == 1 and receipt.fingerprint(info) == key and set(info["tables"]) == set(ORDER),
         "Invalid claims manifest")
    for table, meta in info["tables"].items():
        path = folder / (table + ".parquet")
        need(path.stat().st_size == meta["bytes"] and digest(path) == meta["sha256"],
             "Changed claims table " + table)
    need(digest(folder / "briefing.json") == info["view_sha256"], "Changed claims view")
    return info


def attach(db, key=None):
    """Expose a complete edition in a fresh connection, retaining its own parents."""
    if key is None:
        key = receipt.decode(SELECTOR.read_bytes(), _parent())["id"]
    need(isinstance(key, str) and re.fullmatch("[a-f0-9]{16}", key), "Invalid claims release ID")
    folder = HOME / key
    info = validate(folder, key)
    financial.attach(db, info["financial"])
    for table in ORDER:
        db.read_parquet(str(folder / (table + ".parquet"))).create_view(table)
    return key, info


def _candidate(db, folder, config):
    """Reconcile each module and read every ordered Parquet export back.

    EXCEPT ALL runs in both directions inside medicare.export. A duplicated
    source row and an omitted row cannot cancel as they can in a simple count.
    """
    db.execute("SET threads=1")
    db.execute("SET TimeZone='UTC'")
    financial.attach(db, config["financial"])
    checks = {name: module.build(db) for name, module in MODULES.items()}
    view = claims_view.project(db)
    tables = {table: medicare.export(db, folder, table, order) for table, order in ORDER.items()}
    data = receipt.pack(view)
    manifest = dict(config, checks=checks, tables=tables, view_sha256=sha256(data).hexdigest())
    capture.save(folder / "briefing.json", data)
    capture.save(folder / "manifest.json", receipt.pack(manifest))
    return manifest, view


def publish_local(folder, manifest, view, select):
    """Expose one complete edition or keep serving the previous one on failure."""
    key = receipt.fingerprint(manifest)
    target = HOME / key
    validate(folder, key)
    payload = receipt.encode(manifest, view)
    receipt.decode(payload, _parent())
    if select and not target.exists():
        folder.rename(target)
    need(validate(target, key) == manifest, "Claims tables differ on replay")
    if select:
        capture.save(SELECTOR, payload, replace=True)
    else:
        need(SELECTOR.read_bytes() == payload, "Claims selector differs on replay")
    return key


def run(select):
    config = inputs()
    HOME.mkdir(parents=True, exist_ok=True)
    if select and SELECTOR.exists():
        prior = receipt.decode(SELECTOR.read_bytes())
        key = prior["id"]
        if (HOME / key).exists() and all(prior["manifest"][k] == v for k, v in config.items()):
            validate(HOME / key, key)
            financial.validate(financial.HOME / config["financial"], config["financial"])
            print("Reused claims release", key)
            return key
    with TemporaryDirectory(dir=HOME, prefix=".stage-") as temp:
        folder = Path(temp) / "candidate"
        folder.mkdir()
        with duckdb.connect() as db:
            manifest, view = _candidate(db, folder, config)
        need(inputs() == config, "Source change during claims build")
        key = publish_local(folder, manifest, view, select)
        print("Selected" if select else "Verified", key, manifest["checks"]["bridge"])
        return key


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--build", action="store_true", help="Build and atomically select a local release")
    modes.add_argument("--verify", action="store_true", help="Rebuild and compare without selecting")
    run(parser.parse_args().build)
