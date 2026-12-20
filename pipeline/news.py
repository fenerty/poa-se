"""Read dated public newsroom listings into a review queue. No changes to events."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
import gzip
from hashlib import sha256
from html import unescape
from io import BytesIO
import json
from pathlib import Path
import re
from time import perf_counter
from urllib.request import Request, HTTPRedirectHandler, build_opener
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VERSION = 1
LOCK = "config/news.lock.json"
NOTES = "config/news-notes.json"
ACTIVE = "data/monitor/news.json"
PENDING = "data/monitor/news-candidate.json"
SCRIPT = "site/news-data.js"
SOURCES = {
    "Geisinger": ("https://www.geisinger.org/sitemap.xml",
                  "https://www.geisinger.org/about-geisinger/news-and-media/news-releases/"),
    "Henry Ford Health": ("https://www.henryford.com/sitemap.xml", "https://www.henryford.com/news/"),
}
MAX_ARTICLES = 8
MIB = 1024 * 1024
ROLE = re.compile(r"(?:^|-)(?:ceo|cfo|coo|cmo|cno|president|chief|vp|leadership)(?:-|$)")
IGNORE = re.compile("award|editor-in-chief|academy|teamsters|officers-to-know|named-to-.*board")
EXIT = re.compile(r"(?:^|-)(?:retir(?:e|es|ing|ement)|resign(?:s|ation)?|leav(?:ing|es)|depart(?:s|ure)|step(?:s|ping)?-down)(?:-|$)")
NAME = r"([A-Z][A-Za-z’'.-]+(?: [A-Z][A-Za-z’'.-]+){1,3})"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def digest(raw):
    return sha256(raw).hexdigest()


def encode(d):
    return (json.dumps(d, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def read(path):
    return json.loads((ROOT / path).read_bytes())


def write(path, body):
    output = ROOT / path
    output.parent.mkdir(exist_ok=True, parents=True)
    temp = output.with_suffix(output.suffix + ".tmp")
    temp.write_bytes(body)
    temp.replace(output)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None  # A moved article needs review. Never follow an off-site link.


def fetch(url, limit):
    request = Request(url, headers={"User-Agent": "MarginOfCare/1.0 public newsroom metadata"})
    with build_opener(Direct).open(request, timeout=22) as response:
        raw = response.read(limit + 1)
    require(0 < len(raw) <= limit, "Response size")
    meta = dict(bytes=len(raw), sha256=digest(raw), captured_at=now())
    if raw.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:
            raw = stream.read(limit + 1)
        require(len(raw) <= limit, "Decompressed size")
    return raw, meta


def index(raw, publisher, asof):
    require(b"<!DOCTYPE" not in raw.upper(), "Unexpected DTD")
    xml = ET.fromstring(raw)
    require(xml.tag.endswith("urlset") and len(xml) <= 50000, "Unexpected sitemap")
    prefix = SOURCES[publisher][1]
    window = asof.year * 12 + asof.month
    rows = {}
    for item in xml.findall("{*}url"):
        url = item.findtext("{*}loc", "").strip().split("?")[0].split("#")[0].rstrip("/")
        if not url.startswith(prefix):
            continue
        # Month is a routing convention. It is never copied into the publication date.
        part = url[len(prefix):]
        m = re.fullmatch(r"(20\d\d)/(0[1-9]|1[012])/(?:\d\d/\d\d/\d\d/)?([a-zA-Z0-9-]{1,250})", part)
        if not m or not 0 <= window - int(m[1]) * 12 - int(m[2]) < 36:
            continue
        rows[url] = item.findtext("{*}lastmod", "")[:32]
    require(0 < len(rows) <= 2000, "Empty or oversized newsroom window")
    return [[k, rows[k]] for k in sorted(rows)]


def signal(url):
    slug = url.rsplit("/", 1)[-1].lower()
    if IGNORE.search(slug):
        return None
    if EXIT.search(slug) and ROLE.search(slug):
        return "Departure"
    if not ROLE.search(slug):
        return None
    if "interim" in slug:
        return "Interim"
    if re.search(r"(?:^|-)(?:appoints?|appointed|names?|named|new)(?:-|$)", slug):
        return "Appointment"
    return "Role mention"


def plain(fragment):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", fragment)).split())


def article(raw):
    """Extract only structured facts from Henry Ford's headline, date and opening paragraph."""
    html = raw.decode("utf-8")
    title = plain(re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I)[1])
    label = plain(re.search(r'class="news-date"[^>]*>(.*?)</div>', html, re.S)[1])
    pub = datetime.strptime(label, "%B %d, %Y").date()
    body = html.split('class="news-desc"', 1)[1]
    lead = plain(re.search(r"<p\b[^>]*>(.*?)</p>", body, re.S)[1])
    person = None
    for pattern, text in [(r"^" + NAME + r" (?:named|assumes|appointed|to retire|resigns|steps down)", title),
                          (r"\b(?:Appoint|Appoints|Names) " + NAME + " as ", title),
                          (r"(?:[–—] *|announced today that |strategist )" + NAME + r",", lead)]:
        hit = re.search(pattern, text)
        if hit:
            person = hit[1]
            break
    role = None
    for phrase in ("CEO", "Chief Strategy & Network Development Officer", "President", "Chief Medical Officer",
                   "Chief Financial Officer", "Chief Operating Officer"):
        if re.search(r"\b"+re.escape(phrase)+r"\b", title, re.I):
            role = phrase
            break
    hospital = re.search(r"Henry Ford (?:[A-Z][a-z]+ ){1,4}Hospital\b", title+" "+lead)
    if "Health Alliance Plan" in title:
        scope, organization = "Health plan", "Health Alliance Plan"
    elif hospital:
        scope, organization = "Hospital", hospital[0]
    elif title.startswith("Henry Ford Health ") and "health system" in lead:
        scope, organization = "System", "Henry Ford Health"
    else:
        scope, organization = "Unresolved", None
    effective = None
    found = re.search(r"\beffective ([A-Z][a-z]+ \d{1,2}, \d{4})", lead)
    if found:
        effective = datetime.strptime(found[1], "%B %d, %Y").date().isoformat()
    event = "Role mention"
    if re.search(r"resign|retir|steps down|depart", title, re.I):
        event = "Departure"
    elif re.search(r"\binterim\b", title, re.I):
        event = "Interim"
    elif re.search(r"\b(named|new|appoints?|assumes)\b", title, re.I):
        event = "Appointment"
    return dict(person=person, role=role, scope=scope, organization=organization, published=pub.isoformat(),
                effective=effective, signal=event, locator="Headline, news date and first paragraph")


def inspect(url):
    meta = {}
    try:
        raw, meta = fetch(url, MIB)
        return dict(method="Article parser", **meta, **article(raw))
    except Exception as e:
        return dict(method="URL only", error=type(e).__name__, **meta)


def observe(previous=None):
    start = perf_counter()
    recorded = now()
    notes = {r["url"]: r for r in read(NOTES)}
    old = {r["url"]: r for r in (previous or {}).get("leads", [])}
    sources, leads = [], []
    for publisher, (url, prefix) in SOURCES.items():
        s = dict(publisher=publisher, url=url, index=[])
        sources.append(s)
        try:
            raw, meta = fetch(url, 6*MIB)
            s.update(meta)
            s["index"] = index(raw, publisher, date.fromisoformat(recorded[:10]))
        except Exception as exc:
            s["error"] = type(exc).__name__
        for link, modified in s["index"]:
            hint = signal(link)
            if hint:
                leads.append(dict(id=digest(link.encode())[:16], url=link, publisher=publisher, modified=modified,
                                  path_month=link[len(prefix):len(prefix)+7].replace("/", "-"), signal=hint,
                                  first_seen=old.get(link, {}).get("first_seen", recorded), method="URL only"))
    # Prioritize fresh or revised paths. Round-robin older articles by last fetch time.
    queue = [r for r in leads if r["publisher"] == "Henry Ford Health"]
    def priority(row):
        earlier = old.get(row["url"], {})
        return (bool(earlier), earlier.get("modified") == row["modified"],
                earlier.get("captured_at", ""), row["url"])

    scheduled = sorted(queue, key=priority)
    for row in scheduled[MAX_ARTICLES:]:
        earlier = old.get(row["url"], {})
        if earlier.get("method") == "Article parser" and earlier["modified"] == row["modified"]:
            row.update(earlier, cached=True)
    queue = scheduled[:MAX_ARTICLES]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for row, result in zip(queue, pool.map(inspect, [r["url"] for r in queue])):
            row.update(result)
    for row in leads:
        if row["url"] in notes:
            row.update(notes[row["url"]], method="Manual reading")
    snapshot = dict(started_at=recorded, checked_at=now(), seconds=round(perf_counter()-start, 3),
                    parent=previous["id"] if previous else None, sources=sources, leads=leads,
                    version=VERSION, notes_sha256=digest((ROOT/NOTES).read_bytes()))
    snapshot["changes"] = compare(leads, old)
    snapshot["id"] = digest(encode(snapshot))[:16]
    return snapshot


def compare(leads, old):
    current = {r["url"]: r for r in leads}
    keys = ("modified", "signal", "person", "role", "organization", "scope", "published", "effective", "method")
    changed = [url for url in old.keys() & current.keys() if any(old[url].get(k) != current[url].get(k) for k in keys)]
    return dict(added=sorted(current.keys()-old.keys()), missing=sorted(old.keys()-current.keys()), changed=sorted(changed))


def validate(d):
    require(d["version"] == VERSION and d["id"] == digest(encode({k:v for k,v in d.items() if k != "id"}))[:16],
            "Snapshot checksum")
    require(d["notes_sha256"] == digest((ROOT/NOTES).read_bytes()), "Notes changed")
    require([s["publisher"] for s in d["sources"]] == list(SOURCES), "Publisher set")
    candidates = {}
    for source in d["sources"]:
        pub = source["publisher"]
        require(source["url"] == SOURCES[pub][0] and source["index"] and not source.get("error"), "Source unavailable")
        for url, modified in source["index"]:
            require(url.startswith(SOURCES[pub][1]), "Unexpected link")
            if signal(url):
                candidates[url] = (pub, modified)
    require(len(d["leads"]) == len(candidates), "Duplicate or missing lead")
    notes = {r["url"]: r for r in read(NOTES)}
    for r in d["leads"]:
        require(not r.get("error"), "Incomplete article check")
        require(candidates.pop(r["url"], None) == (r["publisher"], r["modified"]), "URL mismatch")
        require(digest(r["url"].encode())[:16] == r["id"], "Lead identifier")
        if r["method"] == "Manual reading":
            require(all(r.get(k) == v for k,v in notes[r["url"]].items()), "Annotation mismatch")
        elif r["method"] == "Article parser":
            require(r["bytes"] > 0 and len(r["sha256"]) == 64 and r["published"], "Missing article evidence")
        else:
            require(r["method"] == "URL only" and not r.get("person") and not r.get("published"), "Unverified article")


def outputs(d):
    validate(d)
    sources = [{k:v for k,v in s.items() if k != "index"} | {"links":len(s["index"])} for s in d["sources"]]
    view = {k:v for k,v in d.items() if k not in ("changes", "sources")}
    view.update(sources=sources, urls=sum(s["links"] for s in sources),
                bytes=sum(x.get("bytes",0) for x in sources+d["leads"] if not x.get("cached")),
                parsed=sum(r["method"]=="Article parser" for r in d["leads"]),
                manual=sum(r["method"]=="Manual reading" for r in d["leads"]))
    bundle = b"window.MOC_NEWS = " + encode(view).rstrip().replace(b"<",b"\\u003c") + b";\n"
    manifest = dict(id=d["id"], checked_at=d["checked_at"], sources=sources,
                    files={k:dict(bytes=len(v),sha256=digest(v)) for k,v in
                           [(NOTES,(ROOT/NOTES).read_bytes()),(SCRIPT,bundle),(ACTIVE,encode(d))]})
    return bundle, encode(manifest)


def verify():
    snapshot = read(ACTIVE)
    script, lock = outputs(snapshot)
    for name,data in [(SCRIPT,script),(LOCK,lock),(ACTIVE,encode(snapshot))]:
        require((ROOT/name).read_bytes() == data, "Pinned output changed "+name)
    return snapshot


def select(key):
    snapshot = read(PENDING)
    require(key == snapshot["id"], "Mismatched candidate")
    require(snapshot["parent"] == (read(LOCK)["id"] if (ROOT/LOCK).exists() else None), "Stale parent")
    script, lock = outputs(snapshot)
    write(SCRIPT,script)
    write(ACTIVE,encode(snapshot))
    write(LOCK,lock)
    verify()


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--poll", action="store_true", help="Observe public sites and save a review candidate only")
    group.add_argument("--select", metavar="ID", help="Explicitly select a reviewed inbox snapshot")
    group.add_argument("--verify", action="store_true", help="Replay the local index and check its pins")
    args = parser.parse_args()
    if args.poll:
        old = read(ACTIVE) if (ROOT/ACTIVE).exists() else None
        require(bool(old) == (ROOT/LOCK).exists(), "Pinned index and lock must both be present")
        if old:
            require(digest((ROOT/ACTIVE).read_bytes()) == read(LOCK)["files"][ACTIVE]["sha256"], "Changed baseline")
        d = observe(old)
        write(PENDING,encode(d))
        print("Candidate", d["id"], {k:len(v) for k,v in d["changes"].items()})
        if any(s.get("error") for s in d["sources"]+d["leads"]):
            print("Incomplete check. Inspect the review artifact.")
            return 1
    else:
        if args.select:
            select(args.select)
        d = verify()
        print("Verified inbox",d["id"],len(d["leads"]),"leads")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
