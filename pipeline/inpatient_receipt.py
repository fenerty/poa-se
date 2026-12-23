"""Check browser history, year shards, and pinned transformations offline."""
from hashlib import sha256
import json

if __package__:
    from .financial_receipt import fingerprint, pack
else:
    from financial_receipt import fingerprint, pack

PREFIX = b"window.POA_INPATIENT = "


def script(prefix, value):
    """Only encode as data. Source text cannot close a script element."""
    return prefix + pack(value).replace(b"<", b"\\u003c") + b";\n"


def decode(data, parent=None):
    if not data.startswith(PREFIX) or not data.endswith(b";\n"):
        raise ValueError("Malformed inpatient selector")
    bundle = json.loads(data[len(PREFIX):-2])
    meta = bundle["manifest"]
    if (meta["schema"] != 1 or fingerprint(meta) != bundle["id"]
            or parent is not None and meta["claims"] != parent
            or sha256(pack(bundle["view"])).hexdigest() != meta["view_sha256"]):
        raise ValueError("Inconsistent history release or claims parent")
    return bundle


def shards(meta):
    """Read only immutable year files under the approved public directory."""
    for year, digest in meta["shards"].items():
        if year not in {str(y) for y in range(2013, 2024)} or len(digest)!=64 or not all(
                ch in "0123456789abcdef" for ch in digest):
            raise ValueError("Unexpected inpatient year or digest")
        yield "site/inpatient/" + year + "-" + digest[:16] + ".js", digest


def verify_portable(assets, parent):
    bundle = decode(assets["site/inpatient-release.js"], parent)
    meta = bundle["manifest"]
    if len(meta["shards"]) != 11:
        raise ValueError("Missing inpatient year")
    for path, digest in [*shards(meta), *meta["files"].items()]:
        if sha256(assets[path]).hexdigest() != digest:
            raise ValueError("Changed inpatient artifact " + path)
    return bundle["id"]
