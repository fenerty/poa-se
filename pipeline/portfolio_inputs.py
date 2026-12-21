"""Build the two small interface projections from selected local releases."""
import argparse
import ast
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def encode(name, value):
    body = json.dumps(value, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    return f"window.{name} = {body};\n".encode()


def opening(trace, national, atlas):
    rank = trace["ranking"]
    pair = rank["state_pair"]
    a, b = rank["entries"][:2]
    if not (trace["national"] == national["id"] and rank["atlas"] == national["inputs"]["atlas"] == atlas["id"]
            and a["ccn"] == "200033" and b["ccn"] == "200009"
            and (a["begin"], a["end"]) == (b["begin"], b["end"])
            and [a["net"], b["net"]] == [rank["first"], rank["second"]]
            and rank["alternative"] == pair["first"] and rank["repeated"] == national["maine"]["amount"]
            and pair["gap"] == pair["first"] - pair["second"]
            and pair["swing"] == a["net"] - b["net"] - pair["gap"]):
        raise ValueError("Opening comparison no longer reconciles")
    def metrics(row):
        return [row[i] for i in (0, 1, 4, 5)]
    # Preserve every observed group. Absence differs from a real zero.
    groups = [[year, kind, state, metrics(base), metrics(screened)]
              for year, kind, state, _, base, screened, *_ in national["map"]]
    if len({tuple(g[:3]) for g in groups}) != len(groups):
        raise ValueError("Repeated dashboard group")
    return dict(atlas=rank["atlas"], trace=trace["id"], national=national["id"],
                rank=[a["net"], b["net"]], state=[pair["first"], pair["second"]],
                repeated=rank["repeated"], swing=pair["swing"], groups=groups, years=national["years"])


def excerpt(manifest, path, function=None):
    """Quote the selected implementation itself, never a hand-copied illustration."""
    content = (ROOT / path).read_bytes()
    digest = sha256(content).hexdigest()
    if manifest["files"][path] != digest:
        raise ValueError("Code has changed since the selected build: " + path)
    source = content.decode("utf-8")
    start, end = 1, len(source.splitlines())
    if function:
        node, = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == function]
        start, end = node.lineno, node.end_lineno
    return dict(path=path, start=start, end=end, sha256=digest,
                text="\n".join(source.splitlines()[start-1:end]))


def lineage(warehouse, links, reconciliation, rows):
    w, p, r = [release["manifest"] for release in (warehouse, links, reconciliation)]
    if not (warehouse["id"] == p["warehouse"] == r["warehouse"]
            and links["id"] == r["parent"] == rows["parent"]
            and reconciliation["id"] == rows["id"] and r["counts"] == rows["counts"]
            and r["tables"]["wage_bridges"]["rows"] == len(rows["rows"])
            and sum(t["differ"] for t in p["wage"]["coverage"]) == len(rows["rows"])):
        raise ValueError("Lineage parents or populations disagree")
    return dict(warehouse=warehouse["id"], relationships=links["id"], reconciliation=rows["id"],
                coverage=p["wage"]["coverage"], code={
                    "load": excerpt(w, "pipeline/medicare.py", "populate"),
                    "fields": excerpt(w, "warehouse/medicare.sql"),
                    "period": excerpt(w, "warehouse/wage_comparison.sql"),
                    "link": excerpt(p, "pipeline/relationships.py", "resolve_wages"),
                    "stages": excerpt(r, "pipeline/wage_bridge.py", "stages"),
                    "changes": excerpt(r, "pipeline/wage_bridge.py", "components"),
                    "verify": excerpt(r, "pipeline/wage_bridge.py", "verify_effects"),
                    "release": excerpt(w, "pipeline/medicare.py", "select"),
                    "replay": excerpt(w, "pipeline/medicare.py", "run")
                })


def projections(read, national):
    trace = read("research-trace-data.js")
    implementation = lineage(read("medicare-release.js"), read("relationships-release.js"),
                             read("reconciliation-release.js"), read("reconciliation-data.js"))
    implementation["ranking"] = excerpt(trace["inputs"], "pipeline/research_trace.py", "match_ranking")
    return {
        "home-figures.js": encode("POA_HOME", opening(trace, national, read("release.js"))),
        "lineage-code.js": encode("POA_IMPLEMENTATION", implementation)
    }


def verify(assets, read, national):
    for path, expected in projections(read, national).items():
        if assets["site/" + path] != expected:
            raise ValueError("Stale portfolio extract: " + path)


if __name__ == "__main__":
    from pipeline import capture, portable
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--verify", action="store_true")
    build = parser.parse_args().build
    payload = (ROOT / "site/national-data.js").read_bytes().split(b"window.MOC_NATIONAL = ")[1]
    national = json.loads(payload.strip().rstrip(b";"))
    for name, output in projections(portable.assignment, national).items():
        path = ROOT / "site" / name
        if build and (not path.exists() or path.read_bytes() != output):
            capture.save(path, output, replace=True)
        if path.read_bytes() != output:
            raise ValueError("Outdated " + name)
        print(f"Verified {name} ({len(output):,} bytes)")
