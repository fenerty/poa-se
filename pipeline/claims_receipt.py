"""Authenticate the internal consistency of one claims edition, including its UI.

This dependency-free check runs during packaging. Private Parquet products
and original inputs are also verified by the full analytical builder.
"""
from hashlib import sha256
import json

PREFIX = b"window.POA_CLAIMS = "


def pack(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def fingerprint(value):
    return sha256(pack(value)).hexdigest()[:16]


def encode(manifest, view):
    bundle = dict(id=fingerprint(manifest), manifest=manifest, view=view)
    return PREFIX + pack(bundle).replace(b"<", b"\\u003c") + b";\n"


def decode(raw, parent=None):
    if not raw.startswith(PREFIX) or not raw.endswith(b";\n"):
        raise ValueError("Malformed claims selector")
    data = json.loads(raw[len(PREFIX):-2])
    info = data["manifest"]
    if info["schema"] != 1 or fingerprint(info) != data["id"]:
        raise ValueError("Changed claims manifest")
    if parent is not None and info["financial"] != parent:
        raise ValueError("Claims and financial versions disagree")
    if sha256(pack(data["view"])).hexdigest() != info["view_sha256"]:
        raise ValueError("Changed claims briefing")
    return data


def verify_portable(assets, parent):
    bundle = decode(assets["site/claims-release.js"], parent)
    for path, expected in bundle["manifest"]["files"].items():
        if sha256(assets[path]).hexdigest() != expected:
            raise ValueError("Changed claims implementation " + path)
    return bundle["id"]
