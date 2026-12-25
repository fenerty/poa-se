"""Stage the static Pages edition, including the approved browser warehouse.

The offline ZIP and Pages share a reviewed base. Only a Pages build adds
the pinned DuckDB-Wasm runtime and the public Parquet exports. Never walk
the working data directories or copy the local analytical releases.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from pipeline import datavibes, dbt_replay, duckdb_wasm, inpatient_receipt, public_warehouse
from pipeline.portable import collect

# Treat GitHub's published site size in decimal bytes. Individual objects
# also have to fit in the Pages branch as ordinary Git files.
SITE_LIMIT = 1_000_000_000
FILE_LIMIT = 100 * 1024**2
WAREHOUSE = "site/warehouse/"
ENGINE = "site/duckdb/"
META = b'<meta name="poa-warehouse" content="warehouse/manifest.json">'
RUNTIME = frozenset(duckdb_wasm.PINS)
SNAPSHOT = [b"catalog-data.js", b"vendor/sql-wasm-inline.js", b"catalog-engine.js", b"offline-metrics.js"]
CLIENT = b'<script defer src="warehouse-client.js?v=rosters2"></script>'
DBT_SCRIPT = f'<script defer src="dbt-replay.js?v={dbt_replay.REVIEWED_SHA256[:8]}"></script>'.encode()


def hosted_catalog(template):
    """Ship one public SQL engine. The local review ZIP keeps its own scripts."""
    if template.count(b"<head>") != 1 or b'poa-warehouse' in template:
        raise ValueError("Unexpected catalog template")
    scripts = re.compile(rb'<script defer src="([^"?]+)(\?[^"]*)?"></script>')
    if [name for name, _ in scripts.findall(template) if name in SNAPSHOT] != SNAPSHOT:
        raise ValueError("Missing, duplicate, or reordered catalog scripts")

    def use_warehouse(match):
        if match[1] == b"catalog-data.js":
            return CLIENT
        if match[1] == b"offline-metrics.js":
            # Bind filters to the same Gold release the dashboard just used.
            return (b'<script defer src="financial-release.js"></script>\n  ' + DBT_SCRIPT + b'\n  '
                    b'<script defer src="warehouse-metrics.js?v=rosters2"></script>\n  '
                    b'<script defer src="national-metrics.js?v=workspace3"></script>')
        return b"" if match[1] in SNAPSHOT else match[0]

    return scripts.sub(use_warehouse, template).replace(b"<head>", b"<head>\n  " + META, 1)


def assemble(portable, warehouse, runtime):
    """Bind both query modes to the same release chain before writing anything.

    The two assets() selectors independently verify their reviewed SHA-256
    pins. Cross-check the delivery contract here so an old, valid projection
    cannot accidentally accompany a newer, equally valid briefing.
    """
    if any(path.startswith((WAREHOUSE, ENGINE)) or path.endswith((".parquet", ".wasm", ".wasm.gz"))
           for path in portable):
        raise ValueError("Hosted binaries in the portable selection")
    history = inpatient_receipt.decode(portable["site/inpatient-release.js"])
    manifest = json.loads(warehouse["manifest.json"])
    if (manifest["release"] != history["id"] or
            any(manifest[key] != history["manifest"][key] for key in ("financial", "claims"))):
        raise ValueError("Warehouse and briefing use different releases")
    parts = [part["name"] for table in manifest["tables"] for part in table["files"]]
    if (not parts or len(parts) != len(set(parts)) or set(warehouse) != {"manifest.json", *parts}
            or any(not re.fullmatch(r"[a-z_]+(?:-[0-9]{4})?-[a-f0-9]{16}\.parquet", name) for name in parts)):
        raise ValueError("Unexpected public warehouse filenames")
    if set(runtime) != RUNTIME:
        raise ValueError("Unexpected DuckDB-Wasm filenames")
    # The browser checks the same manifest and Wasm hashes before use. Catch
    # a stale application bundle here instead of failing visitors' downloads.
    if public_warehouse.MANIFEST_SHA256.encode() not in portable["site/warehouse-client.js"]:
        raise ValueError("Update the catalog's public warehouse digest")
    for name, digest in duckdb_wasm.PINS.items():
        if name.endswith((".wasm", ".wasm.gz")) and digest.encode() not in portable["site/duckdb.js"]:
            raise ValueError("Update the browser worker's digest for " + name)

    dbt_replay.verify_public(portable)
    files = portable.copy()
    files.update({WAREHOUSE + name: data for name, data in warehouse.items()})
    files.update({ENGINE + name: data for name, data in runtime.items()})
    files["site/catalog.html"] = hosted_catalog(portable["site/catalog.html"])
    # Retire the duplicate catalog, engine, and SQL dictionary from Pages.
    for name in [*SNAPSHOT, b"vendor/sql-js-license.md"]:
        files.pop("site/" + name.decode())
    home = files["site/financial.html"]
    # The homepage embeds the real editor at every width. Its only
    # warehouse dependency is the marker used for the hosted introduction.
    home = files["site/financial.html"]
    files["site/financial.html"] = home.replace(b"<head>", b"<head>\n  " + META, 1)
    for page in ("site/claims.html", "site/paired.html"):
        files[page] = files[page].replace(b"<head>", b"<head>\n  " + META, 1)
    for private in ('START.html','READ ME.txt'):
        files.pop(private)
    # Relative assets and interactive links keep working at the project URL.
    files['index.html'] = files['site/financial.html'].replace(
        b'<head>', b'<head><base href="./site/financial.html">', 1
    )
    files['.nojekyll'] = b''
    files['checksums.json'] = json.dumps(
        {path: hashlib.sha256(data).hexdigest() for path, data in sorted(files.items())},
        indent=2
    ).encode()
    if sum(map(len, files.values())) > SITE_LIMIT:
        raise ValueError("Exceeded the 1 GB Pages site limit")
    for path, data in files.items():
        if len(data) > FILE_LIMIT:
            raise ValueError("Exceeded the 100 MiB Git file limit for " + path)
        if (Path(path).is_absolute() or '..' in Path(path).parts or
                path.startswith(('.github/', '.work/', '.git/')) or
                path.startswith('data/raw/') and path != 'data/raw/cases/trace.json' or
                path in ('CNAME', 'AGENTS.md', 'IDENTITY.md')):
            raise ValueError('Unexpected publication path '+path)
    return files


def build(output):
    _, portable = collect()
    datavibes.check_local(json.loads(portable[datavibes.LOCK])["commit"])
    files = assemble(portable, public_warehouse.assets(), duckdb_wasm.assets())
    output.mkdir(parents=True, exist_ok=False)
    for path, data in files.items():
        target = output/path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        if target.read_bytes() != data:
            raise ValueError("Staged file did not round trip " + path)
    print(f"Wrote {len(files)} reviewed files ({sum(map(len, files.values())):,} bytes) to {output}")
    for folder in (WAREHOUSE, ENGINE):
        print(f"{folder} {sum(len(v) for k, v in files.items() if k.startswith(folder)):,} bytes")


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('destination', type=Path)
    cli.add_argument("--update-datavibes", action="store_true",
                     help="Refresh the editor from GitHub main before staging. Review and test before publishing.")
    args = cli.parse_args()
    if args.update_datavibes:
        datavibes.refresh()
    build(args.destination)
