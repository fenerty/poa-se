"""Assemble, reconcile and atomically select a shared financial warehouse.

Run from the repository root with python -B -m pipeline.financial --build.
Use --verify for a full independent rebuild, including original source checks.
No network calls. See docs/financial.md for the data contract and recovery.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import duckdb
import pypdf

from pipeline import capture, financial_gold, financial_research, financial_silver, medicare
from pipeline import financial_receipt as receipt
from pipeline import financial_view
from pipeline.investigations import ROOT, digest, load, need

HOME = ROOT / "data/financial"
SELECTOR = ROOT / "site/financial-release.js"
# Any change to a contract, input lock, transformation or public projection
# invalidates reuse. Medicare has its own checked, immutable dependency manifest.
FILES = (
    "pipeline/financial.py", "pipeline/financial_receipt.py", "pipeline/financial_view.py",
    "pipeline/financial_silver.py", "pipeline/financial_gold.py", "pipeline/financial_research.py",
    "pipeline/investigations.py", "pipeline/research_trace.py", "pipeline/capture.py",
    "warehouse/financial_coverage.sql", "warehouse/financial_silver.sql",
    "warehouse/financial_gold.sql", "warehouse/financial_research.sql", "warehouse/financial_views.sql",
    "config/investigations.lock.json", "config/revisions.lock.json", "config/worksheet.lock.json",
    "config/cms.lock.json", "config/retirement.lock.json", "config/research-trace.json",
    "config/eastern-maine.json",
)
ORDER = {**financial_silver.ORDER, **financial_gold.ORDER, **financial_research.ORDER}


def _key(value):
    need(isinstance(value, str) and re.fullmatch("[a-f0-9]{16}", value), "Invalid financial release ID")
    return value


def _selection(path, marker):
    """Read the ID from a checked-in pointer without evaluating browser code."""
    payload = path.read_bytes().split(marker, 1)[1].strip().removesuffix(b";")
    return _key(json.loads(payload)["id"])


def parents():
    return dict(atlas=_selection(ROOT / "site/release.js", b"window.MOC_RELEASE = "),
                national=_selection(ROOT / "site/national-data.js", b"window.MOC_NATIONAL = "),
                medicare=medicare.selected_id())


def _parent_manifest(path, key):
    # These two older releases fingerprint their inputs in insertion order.
    manifest = load(path)
    compact = json.dumps(manifest["inputs"], separators=(",", ":"), ensure_ascii=False).encode()
    need(manifest["id"] == key == sha256(compact).hexdigest()[:16], "Invalid parent " + key)
    return manifest


def _verify_files(records):
    """Hash each source once. Two locks referencing one file must agree."""
    seen = {}
    for row in records:
        relative = row["path"]
        path = ROOT / relative
        need(path.resolve() == path and path.is_relative_to(ROOT), "Nonlocal source " + relative)
        if relative not in seen:
            seen[relative] = digest(path)
        need(seen[relative] == row["sha256"] and path.stat().st_size == row.get("bytes", path.stat().st_size),
             "Changed financial input " + relative)


def inputs():
    """Fail closed on mixed parents *before* joining any records.

    The Atlas and national manifests anchor their IDs in the original locks.
    The national projection must also be the one used by Medicare's filing
    index. Merely finding Parquet files in three directories is insufficient.
    """
    selected = parents()
    atlas, national = selected["atlas"], selected["national"]
    a = _parent_manifest(f"site/data/{atlas}/manifest.json", atlas)
    n = _parent_manifest(f"data/national/{national}/manifest.json", national)
    need(n["inputs"]["atlas"] == atlas, "National screen uses another Atlas")
    need(a["inputs"]["cms"] == load("config/cms.lock.json"), "Stale Atlas source lock")
    for name, expected in a["inputs"]["model"].items():
        need(sha256((ROOT / name).read_text("utf-8").encode()).hexdigest() == expected,
             "Stale Atlas dependency " + name)
    for name, expected in n["inputs"]["files"].items():
        need(digest(name) == expected, "Stale national dependency " + name)
    projected = load("config/revisions.lock.json")["current"]
    need(projected == load("config/retirement.lock.json")["reports"], "Statement projection mismatch")
    summaries = dict(path=f"data/releases/{atlas}/reports.parquet", **a["warehouse"]["reports.parquet"])
    receipts = [dict(path="site/release.js", **a["site"]["release.js"]),
                dict(path="site/national-data.js", **n["files"][f"data/national/{national}/national-data.js"])]
    archives = load("config/worksheet.lock.json")["editions"]
    _, parent = medicare.release(selected["medicare"])
    current = {s["id"]: s["sha256"] for s in parent["sources"] if s["vintage"] == "current"}
    need(current == {s["id"]: s["sha256"] for s in archives}, "Mismatched Medicare editions")
    sources = [*a["inputs"]["cms"]["editions"], *archives,
               *financial_gold.sources(), *financial_research.sources()]
    _verify_files([summaries, projected, *receipts, *sources])
    # The ranking and Atlas both cite the 2022 summary. Count one source once.
    sources = list({s["path"]: s for s in sources if s["path"].startswith("data/")}.values())
    return dict(schema=1, engine=duckdb.__version__, pypdf=pypdf.__version__, parents=selected,
                summaries=summaries, statements=projected, sources=sources,
                files={path: digest(path) for path in sorted(FILES)})


def _views(db, info):
    """Run reviewed project SQL only, never code taken from a data manifest."""
    name = "warehouse/financial_views.sql"
    sql = (ROOT / name).read_bytes()
    need(sha256(sql).hexdigest() == info["files"][name], "Use the matching financial view definitions")
    db.execute(sql.decode("utf-8"))


def build(db, info):
    """Materialize only in a private connection. Staging never mutates a parent."""
    db.execute("SET threads=1")
    db.execute("SET TimeZone='UTC'")
    medicare.attach(db, info["parents"]["medicare"])
    for view, key in (("atlas_reports", "summaries"), ("statement_reports", "statements")):
        db.read_parquet(str(ROOT / info[key]["path"])).create_view(view)
    # Each projected summary must point back to its own CSV edition. Verifying
    # the two files independently does not establish this relationship.
    observed = db.execute("""
        SELECT file_year, source_sha, count(*) FROM atlas_reports
        GROUP BY file_year, source_sha ORDER BY file_year""").fetchall()
    expected = sorted((e["year"], e["sha256"], e["rows"])
                      for e in load("config/cms.lock.json")["editions"])
    need(observed == expected, "Atlas lineage differs from the selected CSV editions")
    checks = dict(silver=financial_silver.build(db), gold=financial_gold.build(db),
                  research=financial_research.build(db))
    _views(db, info)
    view = financial_view.build(db)
    return dict(info, checks=checks, view_sha256=sha256(receipt.pack(view)).hexdigest()), view


def validate(folder, key):
    """Require every product from the selected manifest, including the view."""
    manifest = json.loads((folder / "manifest.json").read_bytes())
    need(receipt.fingerprint(manifest) == _key(key) and manifest["schema"] == 1
         and set(manifest["tables"]) == set(ORDER), "Invalid financial warehouse manifest")
    for name, meta in manifest["tables"].items():
        path = folder / (name + ".parquet")
        need(path.stat().st_size == meta["bytes"] and digest(path) == meta["sha256"],
             "Changed financial table " + name)
    need(digest(folder / "briefing.json") == manifest["view_sha256"], "Changed briefing")
    return manifest


def attach(db, key=None):
    """Open read-only Parquet views in a fresh connection.

    An explicit ID resolves its historical Medicare parent. The default also
    checks the currently selected parents, preventing a silent mixed snapshot.
    """
    if key is None:
        key = receipt.decode(SELECTOR.read_bytes(), parents())["id"]
    folder = HOME / _key(key)
    info = validate(folder, key)
    medicare.attach(db, info["parents"]["medicare"])
    for name in ORDER:
        db.read_parquet(str(folder / (name + ".parquet"))).create_view(name)
    _views(db, info)
    return key, info


def _commit(candidate, manifest, view, select):
    """A directory is never overwritten. Swap a single selector as the last write.

    A failed swap can leave an unselected, complete edition available for replay.
    The existing reader and the Python client still open their previous edition.
    """
    key = receipt.fingerprint(manifest)
    target = HOME / key
    validate(candidate, key)
    payload = receipt.encode(manifest, view)
    receipt.decode(payload, parents())
    if select and not target.exists():
        candidate.rename(target)
    need(validate(target, key) == manifest, "Financial product differs from selected build")
    if select:
        capture.save(SELECTOR, payload, replace=True)
    else:
        need(SELECTOR.read_bytes() == payload, "Financial selector differs from rebuilt release")
    return key


def run(select):
    """Reuse unchanged inputs only on --build. Verification always recomputes."""
    info = inputs()
    if select and SELECTOR.exists():
        active = receipt.decode(SELECTOR.read_bytes())
        if (HOME / active["id"]).exists() and all(active["manifest"].get(k) == v for k, v in info.items()):
            key = active["id"]
            validate(HOME / key, key)
            print("Reused financial release", key)
            return key
    HOME.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=HOME, prefix=".stage-") as tmp:
        candidate = Path(tmp) / "candidate"
        candidate.mkdir()
        with duckdb.connect() as db:
            manifest, view = build(db, info)
            # Every sorted export gets two EXCEPT ALL checks, so duplicates,
            # missing amounts and dropped rows cannot pass a count-only test.
            manifest["tables"] = {name: medicare.export(db, candidate, name, order)
                                  for name, order in ORDER.items()}
        capture.save(candidate / "manifest.json", receipt.pack(manifest))
        capture.save(candidate / "briefing.json", receipt.pack(view))
        need(inputs() == info, "Financial inputs changed during the build")
        key = _commit(candidate, manifest, view, select)
        print("Selected" if select else "Verified", key,
              {n: t["rows"] for n, t in manifest["tables"].items()})
        return key


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--build", action="store_true", help="Build and select a verified local release")
    modes.add_argument("--verify", action="store_true", help="Rebuild and compare without selecting")
    run(parser.parse_args().build)
