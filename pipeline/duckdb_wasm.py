"""Verify the browser database runtime for Pages. No network access by default.

Build the engine and notices using tools/duckdb-wasm/build.cjs, then run
python -B -m pipeline.duckdb_wasm --fetch-extensions once. The official
DuckDB extensions are specific to both the core version and the Wasm ABI.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import urllib.request


HOME = Path(__file__).resolve().parents[1] / "data/duckdb-wasm"
REPOSITORY = "https://extensions.duckdb.org/v1.4.3/wasm_eh/"
PINS = {
    "bindings.js": "c152705387f2dfabdf270060af161cf65068ee3efb984031a6565a0a1ec10dcc",
    "duckdb-eh.wasm.gz": "6e5d91c7c54373ea6a1c2f94b0e43bd77df1aff63b375e9f75df53fa0ae6d2b6",
    "json.wasm": "b997276c8e15cc3ebdeda340d73d15dc1c4f4755ad281280451cb0a2f79302e9",
    "parquet.wasm": "22765c8f7dc741cda2b571a66ac7bb355295d7d69a6c37e5315b265672984f55",
    "licenses.txt": "74bede6420d8e54062c1ee1ad0873762cb6ca58b4ee15b1ffff5a0145588ebbd",
}


def checked(name, data):
    """Refuse redirects on disk, version drift, or corrupted downloads."""
    path = HOME / name
    if path.resolve() != path or sha256(data).hexdigest() != PINS[name]:
        raise ValueError("Unexpected DuckDB runtime asset " + name)
    return data


def assets():
    """Publish only reviewed bytes. The npm installation stays in the build."""
    return {name: checked(name, (HOME / name).read_bytes()) for name in PINS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-extensions", action="store_true")
    if parser.parse_args().fetch_extensions:
        HOME.mkdir(exist_ok=True)
        for extension in ("parquet", "json"):
            name = extension + ".wasm"
            with urllib.request.urlopen(REPOSITORY + extension + ".duckdb_extension.wasm", timeout=60) as response:
                payload = checked(name, response.read(4_000_000))
            (HOME / name).write_bytes(payload)
    print("Verified DuckDB-Wasm runtime and notices,", sum(map(len, assets().values())), "bytes")


if __name__ == "__main__":
    main()
