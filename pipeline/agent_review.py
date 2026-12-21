"""Read-only Phase 2 review for a coding agent. Run as python -B -m pipeline.agent_review."""
from hashlib import file_digest
import json
from pathlib import Path
import re

from pipeline import news_triage, portable

ROOT = Path(__file__).resolve().parents[1]
LOCKS = {"origins": "origins.lock", "phc4": "phc4.lock",
         "340b": "340b.lock", "research-trace": "research-trace",
         "investigations": "investigations.lock", "labor": "labor.lock",
         "pe-staffing": "pe-staffing.lock", "publication": "publication.lock",
         "retained": "retained.lock", "ancillary": "ancillary.lock",
         "payments": "payments.lock", "aspirus-proof": "aspirus-proof.lock",
         "dsh-years": "dsh-years.lock", "rates": "rates.lock",
         **{k:k+".lock" for k in ("dempsey","retirement","connecticut","wage","wage-case","wage-floor","wage-precedents")}}
REVIEW = "data/monitor/"


def check_group(group, root=ROOT):
    lock = json.loads((root / ("config/" + LOCKS[group] + ".json")).read_bytes())
    items = list(lock["files"] if group == "research-trace" else lock["editions"])
    if group == "phc4":
        items.append(lock["filing"])
    base = root / "data/raw" / group
    seen, issues, size = set(), [], 0
    if not items or base.resolve() != base:
        raise ValueError("Unexpected input group")
    for n, source in enumerate(items, 1):
        key = source["path"]
        if (not re.fullmatch("data/raw/" + re.escape(group) + r"/[a-zA-Z0-9][a-zA-Z0-9_.-]*", key)
                or key in seen):
            raise ValueError("Invalid input identity")
        seen.add(key)
        path = root / key
        if path.resolve() != path or not path.is_file():
            issues.append(dict(row=n, state="missing_or_indirect"))
            continue
        with path.open("rb") as f:
            digest = file_digest(f, "sha256").hexdigest()
        count = path.stat().st_size
        size += count
        if digest != source["sha256"] or count != source["bytes"]:
            issues.append(dict(row=n, state="changed"))
    return dict(inputs=len(items), bytes=size, issues=issues)


def review_packets(assets):
    for mode, name in (("replay", "triage"), ("simulation", "triage-simulation")):
        if news_triage.render(mode) != json.loads(assets[REVIEW+name+".json"]):
            raise ValueError("Stale review packet")
    receipt = news_triage.render("replay", assets[REVIEW+"agent-suggestion.json"])
    if receipt != json.loads(assets[REVIEW+"agent-receipt.json"]) or receipt["applied"]:
        raise ValueError("Invalid receipt")
    return dict(snapshot=receipt["snapshot"], task=receipt["task"], decision=receipt["decision"])


def report():
    result = dict(version=1, groups={}, blocked=[], published=False, applied=False,
                  scope="New source bytes, selected portable dependencies, inbox replays and recommendation")
    failures = (KeyError, IndexError, OSError, ValueError, TypeError, AttributeError)
    for group in LOCKS:
        try:
            check = check_group(group)
            result["groups"][group] = check
            if check["issues"]:
                result["blocked"].append(group)
        except failures:
            result["blocked"].append(group)
    try:
        _, assets = portable.collect()
        result["review_assets"] = len(assets)
        result["selected_site_bytes"] = sum(len(v) for k, v in assets.items() if k.startswith("site/"))
    except failures:
        result["blocked"].append("portable")
    else:
        try:
            result["news"] = review_packets(assets)
        except failures:
            result["blocked"].append("news_review")
    result["status"] = "blocked" if result["blocked"] else "await_human_review"
    return result


if __name__ == "__main__":
    data = report()
    print(json.dumps(data, indent=2))
    raise SystemExit(int(bool(data["blocked"])))
