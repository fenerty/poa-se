"""Run the private, full catalog with python -B -m pipeline.local_workspace.

Open the printed loopback address in a browser on this computer. Ctrl+C ends
the session and removes its temporary database. Never publish this server,
its session URL, or the database. The normal static site needs none of them.
"""
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
from time import monotonic

import duckdb

ROOT = Path(__file__).resolve().parents[1]
MAX_POST = 98_304
TIMEOUT = 5
LIMIT = 200
ASSETS = frozenset("""
site/stack-guide.css site/stack-guide.js
site/catalog.html site/catalog.css site/catalog.js site/vendor/datavibes-editor.js site/vendor/datavibes-editor.css site/datavibes.css
site/theme.css site/theme.js site/launchpad.js site/medallion.js site/datavibes.svg
site/vendor/dm-sans-latin.woff2 site/vendor/dm-sans-license.md
site/vendor/dm-mono-latin.woff2 site/vendor/dm-mono-license.md
site/workspace.js site/workspace.css
site/maine-job.css site/maine-job.js site/maine-job-sql.js site/maine-job-record.js
site/favicon.svg site/mark.svg docs/catalog.md
""".split())
MIME = {".html": "text/html", ".js": "text/javascript", ".css": "text/css",
        ".svg": "image/svg+xml", ".md": "text/plain", ".woff2": "font/woff2"}

# Reviewed grain and dependencies. Exclude the extra helper views installed
# by attach(), and never derive the set of published tables from SHOW TABLES.
# Edges include matching and selection as well as arithmetic inputs.
TABLES = {
    "medicare_enrollment": ("One month per national or state area. Part A and Part B overlap", ""),
    "medicare_geography": ("One year and residence area, all ages. Use state or national rows separately", ""),
    "quality_intervals": ("One hospital measure per archive. Check interval_status before using a comparison", ""),
    "quality_national": ("One national measure summary per edition. EDAC uses fewer, average, and more days. August labels withdrawn", ""),
    "inpatient_geo": ("One national or state MS-DRG per calendar year", ""),
    "outpatient_geo": ("One national or state APC total or procedure within an APC per year. Choose one level", ""),
    "outpatient_provider": ("One hospital and comprehensive APC per year. No procedure breakdown", ""),
    "joint_activity": ("One selected billing code per geography and year. Keep settings distinct",
                       "inpatient_geo outpatient_geo"),
    "claims_psps": ("One orthopedic surgery procedure and place group per year. Submitted professional services", ""),
    "financial_reports": ("One CMS summary per file year and report ID", ""),
    "financial_statements": ("One current statement per filing", ""),
    "financial_pairs": ("One matched period or unpaired record", "financial_reports financial_statements"),
    "financial_cells": ("One worksheet cell per edition, report, line, and column", ""),
    "financial_history": ("One historical G-3 cell in a study edition", ""),
    "financial_exhibit": ("One hospital in the published Exhibit 3", ""),
    "financial_research_editions": ("One FY2013 archive edition", ""),
    "financial_research_reports": ("One study report per edition", "financial_research_editions"),
    "financial_dashboard": ("One year, hospital type, and region. US overlaps the states",
                            "financial_reports financial_pairs"),
    "financial_comparisons": ("One fixed state, type, and year cohort", "financial_dashboard financial_pairs"),
    "financial_ranking": ("One published Maine rank", "financial_reports financial_pairs"),
    "financial_maine": ("One treatment of the Bangor filing", "financial_reports financial_pairs financial_cells"),
    "financial_replication": ("One exhibit position per archive edition",
                              "financial_exhibit financial_history financial_cells financial_research_reports"),
    "claims_provider": ("One provider in calendar 2024", ""),
    "claims_service": ("One disclosed MS-DRG per provider in 2024", ""),
    "claims_service_summary": ("One provider with disclosed groups", "claims_service"),
    "claims_utilization": ("One CMS cost report and fiscal period", "financial_reports"),
    "claims_periods": ("One overlap candidate per series, provider, and observation year",
                       "claims_provider claims_origins_summary claims_payment financial_reports"),
    "claims_finance": ("One 2024 hospital with period and coverage flags",
                       "claims_provider claims_service_summary claims_utilization claims_periods claims_origins_summary"),
    "claims_common": ("One shared diagnosis group per 2024 hospital pair", "claims_service"),
    "claims_mix": ("One 2024 comparison stage per pair", "claims_common claims_finance"),
    "claims_origins_zip": ("One provider and ZIP. Suppressed values remain null", ""),
    "claims_origins_counties": ("One county and calendar year", ""),
    "claims_origins_tracts": ("One tract and ZIP area intersection", ""),
    "claims_origins_weights": ("One ZIP area and county weight", "claims_origins_tracts"),
    "claims_origins_contributions": ("One provider ZIP allocation or mapping exception",
                                     "claims_origins_zip claims_origins_weights claims_origins_counties"),
    "claims_origins_summary": ("One provider and calendar year. Geography describes areas",
                               "claims_origins_zip claims_origins_contributions"),
    "claims_rates": ("One provider and FY2019 payment rule edition", ""),
    "claims_volume": ("One provider with FY2017 case volume", ""),
    "claims_rule": ("One FY2019 rate scenario specification", ""),
    "claims_payment": ("One Arizona provider with modeled eligibility", "claims_rates claims_volume claims_rule"),
    "claims_scenarios": ("One statewide base payment scenario", "claims_payment claims_rule"),
    "claims_volume_check": ("One modeled provider and alternative cost-report volume",
                            "claims_payment claims_utilization financial_reports"),
    "claims_legacy_national": ("One national MS-DRG per federal fiscal year", ""),
    "claims_legacy_service": ("One provider and disclosed MS-DRG per federal fiscal year", ""),
    "inpatient_provider": ("One hospital and calendar year", ""),
    "inpatient_service": ("One disclosed MS-DRG per hospital and calendar year", ""),
    "inpatient_finance": ("One hospital and calendar year with matching status",
                          "inpatient_provider inpatient_service financial_reports claims_utilization"),
    "inpatient_year": ("One year of Original Medicare inpatient totals", "inpatient_finance"),
    "inpatient_common": ("One shared MS-DRG per hospital pair and year", "inpatient_service"),
    "inpatient_mix": ("One comparison stage per pair and year", "inpatient_common inpatient_finance"),
    "inpatient_study": ("One provider reporting DRG 470 per 2014 period",
                        "claims_legacy_service inpatient_service financial_reports"),
    "inpatient_results": ("One volume group per period, cutoff, and cohort", "inpatient_study"),
    "inpatient_sensitivity": ("One weighting method per period, cutoff, and cohort", "inpatient_results"),
}
NOTES = {
    "revision": "CMS archive date. The dates of care are period_start through period_end.",
    "interval_status": "Historical comparisons marked withdrawn are unreliable. Do not rank hospitals.",
    "august_row": "August CSV record matched to September by facility, measure, and reporting dates.",
    "score": "Published rate in the measure’s original units. Never pool different measures.",
    "original_a": "Original Medicare Part A enrollment this month. Average 12 months for annual exposure.",
    "original_b": "Original Medicare Part B enrollment this month. Do not add it to Part A.",
    "ma_other_a": "Medicare Advantage and other plans with Part A.",
    "actual_pc": "Actual spending per eligible Original Medicare beneficiary, in dollars.",
    "standardized_pc": "CMS payment-standardized spending per eligible beneficiary. No risk adjustment.",
    "geo_level": "Use National OR State rows. They cover overlapping populations.",
    "service_level": "APC is the total. APC-HCPCS is the procedure detail. Never add both.",
    "apc": "Comprehensive ambulatory payment classification, not an individual surgery.",
    "hcpcs": "Procedure code. Blank for APC totals.",
    "services": "Outpatient facility services. Blank means undisclosed.",
    "service_payment": "Mean Medicare payment per outpatient service in dollars.",
    "service_charge": "Mean submitted charge per outpatient service in dollars.",
    "service_allowed": "Mean allowed amount per outpatient service in dollars.",
    "unit_payment": "Mean Medicare payment per stay (IP) or service (OP).",
    "units": "Stays for DRGs and services for outpatient procedures. No patient linkage.",
    "submitted": "Sum of disclosed submitted professional service counts. Includes denials.",
    "sensitivity": "Disclosed submissions after additional modifier and error filters.",
    "ccn": "CMS Certification Number. Retain leading zeros.",
    "report_id": "Cost report ID. Check the edition, provider, and fiscal dates.",
    "source_row": "Record locator within the source file or archive member.",
    "fiscal_status": "Only aligned reports cover the exact calendar year.",
    "detail_status": "Review indicates more disclosed stays than the provider total.",
    "suppressed": "Withheld measures are unknown. Do not replace them with zero.",
    "medicare": "Reported Original Medicare payments in dollars.",
    "visible_cases": "Disclosed diagnosis groups overlap published hospital totals.",
    "pooled_margin": "Total service income divided by total net patient revenue.",
    "revenue": "All-payer net patient revenue in dollars.",
    "service_income": "Net patient revenue less operating expenses in dollars.",
}


def _number(value):
    """Keep large integers and high-precision decimals exact across JSON."""
    if isinstance(value, Decimal):
        n = float(value)
        return n if Decimal(str(n)) == value else str(value)
    return str(value) if abs(value) > 2**53 - 1 else value


def _result(relation, limit):
    # Apply LIMIT before transfer. COLUMNS(*) preserves duplicate user
    # headings and avoids interpolating any visitor-provided column names.
    # DuckDB renders dates and timestamps itself, including their offsets.
    fields = relation.columns
    if len(fields) > 50:
        raise ValueError("Select at most 50 columns.")
    encoded = relation.limit(limit + 1).project("to_json(COLUMNS(*))")
    rows, size = [], 0
    while (row := encoded.fetchone()) is not None:
        if len(rows) == limit:
            return dict(fields=fields, rows=rows, more=True)
        size += sum(len(v) for v in row if v is not None)
        if size > 2_000_000:
            raise ValueError("Select less text or fewer rows.")
        rows.append([None if v is None else json.loads(v, parse_float=lambda x: _number(Decimal(x)),
                                                       parse_int=lambda x: _number(int(x))) for v in row])
    return dict(fields=fields, rows=rows, more=False)


def materialize(path):
    """Freeze the selected releases and care setting inputs in a clean file."""
    from pipeline import benchmark, claims, financial, inpatient, outpatient

    if path.exists():
        raise FileExistsError(path)
    with duckdb.connect() as db:
        release, history = inpatient.attach(db)
        versions = [(history["financial"], financial), (history["claims"], claims), (release, inpatient)]
        products = {}
        for key, module in versions:
            manifest = history if module is inpatient else module.validate(module.HOME / key, key)
            for name, receipt in manifest["tables"].items():
                if name in products:
                    raise ValueError("Ambiguous warehouse table")
                products[name] = key, receipt
        for name, count in outpatient.attach(db).items():
            if name in products:
                raise ValueError("Duplicate setting table")
            products[name] = outpatient.edition(), {"rows": count}
        for name, count in benchmark.attach(db).items():
            if name in products:
                raise ValueError("Duplicate Medicare evidence table")
            products[name] = benchmark.edition(), {"rows": count}
        if set(products) != set(TABLES):
            raise ValueError("Review the changed set of warehouse tables before launching.")

        # attach() lives on the build connection only. Copy actual tables to
        # a second database, never views pointing back to the source Parquets.
        location = str(path.resolve()).replace("'", "''")
        db.execute(f"ATTACH '{location}' AS snapshot")
        db.execute("CREATE SCHEMA snapshot.warehouse")
        db.execute("SET TimeZone='UTC'")
        tables = []
        for name, (key, receipt) in sorted(products.items()):
            target = "snapshot.warehouse." + name
            db.execute(f"CREATE TABLE {target} AS SELECT * FROM {name}")
            count = db.sql(f"SELECT count(*) FROM {target}").fetchone()[0]
            if count != receipt["rows"]:
                raise ValueError("Row count changed for " + name)
            relation = db.sql(f"SELECT * FROM {target}")
            notes = NOTES if name != "claims_psps" else dict(NOTES, suppressed="Count of withheld cells.")
            columns = [[col, str(kind), notes.get(col, col.replace("_", " ").capitalize())]
                       for col, kind in zip(relation.columns, relation.types)]
            grain, parents = TABLES[name]
            tables.append(dict(schema="warehouse", name=name, columns=columns, count=count,
                               rows=_result(relation, 5)["rows"], description=grain + ".",
                               grain=grain, parents=["warehouse." + p for p in parents.split()],
                               source=f"Verified local release {key} · {name}.parquet",
                               href="../docs/catalog.md"))
        db.execute("DETACH snapshot")
    return dict(release=release, financial=history["financial"], claims=history["claims"], tables=tables)


def select(path, sql):
    """One bounded SQL statement on an isolated, read-only connection."""
    if not isinstance(sql, str) or len(sql) > 16_000 or "\0" in sql:
        raise ValueError("Use up to 16,000 characters of SQL.")
    settings = dict(enable_external_access=False, autoload_known_extensions=False,
                    autoinstall_known_extensions=False, allow_community_extensions=False,
                    allow_persistent_secrets=False, python_enable_replacements=False,
                    memory_limit="256MB", max_temp_directory_size="0B", threads=2, max_expression_depth=200)
    with duckdb.connect(str(path), read_only=True, config=settings) as db:
        db.execute("SET TimeZone='UTC'; SET schema='warehouse'; SET lock_configuration=true")
        parsed = db.extract_statements(sql)
        head = re.sub(r"^(?:\s+|--[^\n]*(?:\n|$)|/\*[\s\S]*?\*/)*", "", sql)
        if (len(parsed) != 1 or parsed[0].type != duckdb.StatementType.SELECT
                or not re.match(r"(?i)(SELECT|WITH)\b", head)):
            raise ValueError("Run one read-only SELECT or WITH query.")
        start = monotonic()
        result = _result(db.sql(sql), LIMIT)
        return dict(result, ms=round((monotonic() - start) * 1000))


def encode(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c").encode()


def run_query(path, sql):
    """A separate process gives Stop and expensive SQL a hard time ceiling."""
    try:
        result = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--worker", str(path)],
                                input=encode(sql), capture_output=True, timeout=TIMEOUT, cwd=path.parent)
        if result.returncode == 0:
            return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        return {"error": "Stopped after five seconds. Narrow the query and try again."}
    return {"error": "The local query could not complete. Try a smaller selection."}


def embedded_sources():
    """Download the exact browsed source bytes without exposing a directory."""
    from pipeline import workspace
    bundle = ROOT / workspace.OUTPUT
    if bundle.resolve() != bundle:
        raise ValueError("Unexpected source bundle path")
    raw = bundle.read_bytes()
    records = json.loads(raw[len(workspace.PREFIX):-2])
    assets = {item["path"]: item["text"].encode("utf-8") for item in records
              if item["path"] in workspace.FILES}
    assets[workspace.OUTPUT] = raw
    # Rebuilding from the embedded texts checks the complete allowlist,
    # order, metadata, and hashes without opening any source paths.
    workspace.verify_public(assets)
    return assets


class Handler(BaseHTTPRequestHandler):
    """Loopback only. The random path is a session secret, never a file path."""
    def log_message(self, *args):
        pass  # No URLs, queries, or access logs.

    def setup(self):
        super().setup()
        self.connection.settimeout(6)

    def send(self, code, body=b"", mime="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", mime if mime.startswith("font/") else mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; "
                         "style-src 'self' 'unsafe-inline'; img-src 'self'; font-src 'self'; connect-src 'self'; "
                         "base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def route(self):
        host = self.server.host
        if self.headers.get_all("Host") != [host] or not self.path.startswith(self.server.prefix):
            return None
        if self.headers.get_all("Origin", []) not in ([], ["http://" + host]):
            return None
        return self.path[len(self.server.prefix):].partition("?")[0]

    def do_GET(self):
        name = self.route()
        if name == "site/local-meta.js":
            return self.send(200, self.server.metadata, "text/javascript")
        if name in self.server.sources:
            mime = "text/javascript" if name.endswith(".js") else "text/plain"
            return self.send(200, self.server.sources[name], mime)
        if name not in ASSETS:
            return self.send(404)
        file = ROOT / name
        if file.resolve() != file or not file.is_file():
            return self.send(404)
        data = file.read_bytes()
        if name == "site/catalog.html":
            # This session uses DuckDB. Leave the public data projection,
            # in-browser SQLite runtime, and its Web Worker off the wire.
            data = re.sub(rb'<script defer src="(?:catalog-data|vendor/sql-wasm-inline|catalog-engine|state-mix|offline-metrics)'
                          rb'\.js(?:\?[^"]*)?"></script>', b"", data)
            data = data.replace(b"<head>", b'<head>\n  <script defer src="local-meta.js"></script>', 1)
        self.send(200, data, MIME[file.suffix])

    def do_POST(self):
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or len(lengths) != 1
                or not re.fullmatch(r"[0-9]{1,6}", lengths[0])):
            return self.send(400)
        # Consume a bounded body before replying so closing the socket with
        # unread bytes does not discard a rejection on Windows.
        body = self.rfile.read(min(int(lengths[0]), MAX_POST + 1))
        if self.route() != "site/query" or self.headers.get("Origin") != "http://" + self.server.host:
            return self.send(403)
        if (self.headers.get_content_type() != "application/json" or len(body) != int(lengths[0])
                or not 0 < len(body) <= MAX_POST):
            return self.send(400)
        try:
            sql = json.loads(body)["sql"]
            if not isinstance(sql, str) or len(sql) > 16_000:
                raise ValueError
        except (KeyError, TypeError, ValueError, RecursionError):
            return self.send(400, encode({"error": "Expected one SQL string."}), "application/json")
        if not self.server.capacity.acquire(blocking=False):
            return self.send(429, encode({"error": "Another query is running."}), "application/json")
        try:
            body = encode(run_query(self.server.database, sql))
        finally:
            self.server.capacity.release()
        self.send(200, body, "application/json")


def server(path, metadata):
    sources = embedded_sources()
    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    http.daemon_threads = False  # Finish any bounded query before removing the database.
    http.host = "127.0.0.1:" + str(http.server_port)
    http.prefix = "/" + secrets.token_urlsafe(32) + "/"
    http.database = path
    http.sources = sources
    http.capacity = BoundedSemaphore(1)
    http.metadata = b"window.POA_LOCAL = " + encode(metadata) + b";\n"
    return http


def main():
    import argparse
    import webbrowser
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--open", action="store_true", help="Open the private session in your default browser.")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="poa-se-") as folder:
        path = Path(folder) / "session.duckdb"
        print("Checking the selected releases and building a temporary local snapshot…", flush=True)
        data = materialize(path)
        with server(path, data) as http:
            print("Private session. Keep this address on this computer. Press Ctrl+C to stop.")
            address = "http://" + http.host + http.prefix + "site/catalog.html"
            print(address, flush=True)
            if args.open:
                webbrowser.open(address)
            try:
                http.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        try:
            response = encode(select(Path(sys.argv[2]), json.loads(sys.stdin.buffer.read())))
        except (ValueError, duckdb.Error) as exc:
            response = encode({"error": str(exc)[:1200]})
        sys.stdout.buffer.write(response)
    else:
        main()
