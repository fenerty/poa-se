"""The one-file selector shared by the offline briefing and Python clients.

Keep the receipt validator standard-library only. A reviewer with a portable
copy can verify the displayed values without installing DuckDB or opening a ZIP.
The manifest identifies the actual analytical products, including the hash of
the compact browser view. The release identifier itself lives outside that view.
"""
from hashlib import sha256
import json

PREFIX = b"window.POA_FINANCE = "


def pack(value):
    """Canonical JSON also makes a projection with an embedded '<' safe to serve."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def fingerprint(manifest):
    return sha256(pack(manifest)).hexdigest()[:16]


def encode(manifest, view):
    bundle = dict(id=fingerprint(manifest), manifest=manifest, view=view)
    return PREFIX + pack(bundle).replace(b"<", b"\\u003c") + b";\n"


def decode(blob, parents=None):
    """Parse a data assignment, never execute it. Reject a swapped projection."""
    if not blob.startswith(PREFIX) or not blob.endswith(b";\n"):
        raise ValueError("Malformed financial selector")
    bundle = json.loads(blob[len(PREFIX):-2])
    info, view = bundle["manifest"], bundle["view"]
    if info["schema"] != 1 or fingerprint(info) != bundle["id"]:
        raise ValueError("Changed financial manifest")
    if sha256(pack(view)).hexdigest() != info["view_sha256"]:
        raise ValueError("Financial projection does not match its release")
    if parents is not None and info["parents"] != parents:
        raise ValueError("Mixed financial parent releases")
    return bundle


def verify_portable(assets, parents):
    """Prove that the review bundle includes the exact code used by this view."""
    bundle = decode(assets["site/financial-release.js"], parents)
    for path, digest in bundle["manifest"]["files"].items():
        if sha256(assets[path]).hexdigest() != digest:
            raise ValueError("Changed financial transformation " + path)
    return bundle["id"]
