"""Independent checks of published case data. No application or model imports."""
import csv
from datetime import date
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
from statistics import fmean, median
import unittest

import duckdb
from scipy.special import stdtr, stdtrit

ROOT = Path(__file__).resolve().parents[1]
# Independently reviewed year, report, line 27 and classification rule.
PEAKS = {
    "121300": (2015, "627251", 43_825_279, "HI", "CAH", "OTHER PATIENT REVENUES"),
    "370057": (2016, "664093", 33_180_850, "OK", "STH", "IHS TRANSFER"),
    "670102": (2023, "820416", 691_636_153, "TX", "STH", "RECONCILING ITEM"),
}
IDS = {v[1] for v in PEAKS.values()}


def read(path):
    return json.loads((ROOT / path).read_bytes())


def js(path):
    return json.loads((ROOT / path).read_bytes().split(b" = ", 1)[1].rstrip()[:-1])


def margin(row):
    return 100 * (1 - row["expense"] / row["revenue"])


def scenario(r, mode):
    """Rebuild each group from its members. Keep the pre-registered operating expense."""
    if r["report_id"] not in IDS or mode == "filed":
        return r
    if mode == "omit":
        return None
    ccn = r["ccn"]
    amount = PEAKS[ccn][2]
    net = r["revenue"] - amount
    return dict(r, revenue=net, service_income=net-r["expense"],
                net_income=r["net_income"] - (amount if ccn == "121300" else 0))


def screen(a, b):
    delta = margin(b) - margin(a)
    ratio = b["revenue"] / a["revenue"]
    stable = a["expense"] > 0 and .75 <= b["expense"] / a["expense"] <= 1.25
    return delta, abs(delta) >= 30, stable and (ratio >= 2 or ratio <= .5)


@unittest.skipUnless(any((ROOT / "data/studies").glob("*/provider_history.parquet")), "Study provider history and original inputs")
class Integrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = js("site/integrity-data.js")
        cls.inputs = cls.data["inputs"]
        cls.cases = {c["ccn"]: c for c in cls.data["cases"]}
        cls.atlas = js("site/release.js")
        cls.panel = js("site/panel-data.js")
        cls.mission = js("site/mission-data.js")
        cls.controls = {c["oid"]: c for c in cls.panel["controls"]}
        cls.fin = {}
        cls.folder = Path("site/data") / cls.atlas["id"]
        for y in cls.atlas["years"]:
            for item in js(cls.folder / f"{y}.js"):
                r = dict(zip(cls.atlas["columns"], item, strict=True), year=y)
                if r["disposition"] == "Included":
                    key = r["ccn"], r["report_id"]
                    if key in cls.fin:
                        raise AssertionError(f"Ambiguous report lookup {key}")
                    cls.fin[key] = r
        with duckdb.connect() as db:
            annual = ROOT / "data/panels" / cls.panel["id"] / "annual.parquet"
            history = ROOT / "data/studies" / cls.inputs["study"] / "provider_history.parquet"
            cls.priors = db.execute("SELECT ccn, year, report, previous FROM read_parquet(?) WHERE prior_ok",
                                    [str(history)]).fetchall()
            cls.annual = db.execute("SELECT ccn, report, year, file_year, hospital, oid, ein, person, valid "
                                    "FROM read_parquet(?)", [str(annual)]).fetchall()

    def close_dict(self, saved, actual):
        self.assertEqual(saved.keys(), actual.keys())
        for name, value in actual.items():
            if isinstance(value, float):
                self.assertAlmostEqual(saved[name], value, places=8, msg=name)
            elif isinstance(value, dict):
                self.close_dict(saved[name], value)
            else:
                self.assertEqual(saved[name], value, name)

    def test_release_and_source_scopes(self):
        inputs = self.inputs
        self.assertEqual(inputs["atlas"], self.atlas["id"])
        self.assertEqual(inputs["study"], js("site/study-data.js")["id"])
        self.assertEqual(inputs["mission"], self.mission["id"])
        self.assertEqual(inputs["panel"], self.panel["id"])
        self.assertEqual(inputs["watch"], js("site/watch-data.js")["id"])
        self.assertEqual(inputs["watch"], js("site/context-data.js")["id"])
        for path, digest in inputs["files"].items():
            self.assertEqual(sha256((ROOT / path).read_bytes()).hexdigest(), digest, path)
        manifest = read("data/integrity/" + self.data["id"] + "/manifest.json")
        self.assertEqual(manifest["id"], self.data["id"])
        self.assertEqual(manifest["inputs"], inputs)
        self.assertEqual(set(manifest["reports"]), IDS)
        self.assertEqual(manifest["timeline"], self.data["timeline"])
        self.assertEqual(manifest["reach"], self.data["reach"])
        self.assertEqual(manifest["files"]["integrity-data.js"]["sha256"],
                         sha256((ROOT / "site/integrity-data.js").read_bytes()).hexdigest())
        for dirname, source, name in (("studies", "study", "provider_history.parquet"),
                                      ("panels", "panel", "annual.parquet")):
            folder = Path("data") / dirname / inputs[source]
            expected = read(folder / "manifest.json")["files"][name]
            self.assertEqual(sha256((ROOT / folder / name).read_bytes()).hexdigest(), expected["sha256"])
        for filename, meta in read(self.folder / "manifest.json")["site"].items():
            path = Path("site/release.js") if filename == "release.js" else self.folder / filename
            self.assertEqual(sha256((ROOT / path).read_bytes()).hexdigest(), meta["sha256"])
        self.assertEqual(set(self.cases), set(PEAKS))
        for code, c in self.cases.items():
            ctx = c["context"]
            self.assertEqual(ctx["ccn"], code)
            self.assertEqual(ctx["sources"], read("config/" + c["slug"] + ".json")["sources"])
            for item in ctx["sources"]:
                self.assertTrue(item["scope"] and item["finding"] and item["locator"])
                self.assertTrue(item["url"].startswith("https://"))
                if item.get("path"):
                    raw = (ROOT / item["path"]).read_bytes()
                    self.assertEqual((len(raw), sha256(raw).hexdigest()), (item["bytes"], item["sha256"]))
        state = self.cases["670102"]["context"]["figures"]
        for ccn, gross, net in [("670102", 523450958, 123899416), ("670321", 100210071, 21776580)]:
            v = state[ccn]
            self.assertEqual((v["gross"], v["inpatient"] + v["outpatient"], v["net"], v["days_open"]),
                             (gross, gross, net, 365))
        hi = self.cases["121300"]["context"]["figures"]
        self.assertEqual(hi["operating"], hi["patient"] + hi["other"] - hi["expense"])
        self.assertEqual(hi["operating"] + hi["support"], hi["excess"])

    def test_periods_and_archive_locators(self):
        annual = [r for c in self.cases.values() for r in c["chain"]]
        secondary = self.data["secondary"]
        self.assertEqual([(r["ccn"], r["report"]) for r in secondary],
                         [("670321", "828782"), ("670321", "815200")])
        self.assertEqual((secondary[0]["begin"], secondary[0]["end"]), ("2023-07-18", "2023-12-31"))
        self.assertNotIn(("670321", "828782"), self.fin)
        self.assertEqual(secondary[0]["amount"], 164896228)
        self.assertEqual(secondary[0]["amount"], secondary[0]["other_expense"])
        reports = {r["report"]: r for r in annual + secondary}
        self.assertEqual(len(reports), 11)
        for source in self.data["worksheets"]:
            self.assertEqual(sha256((ROOT / source["projection"]).read_bytes()).hexdigest(),
                             source["projection_sha256"])
            with (ROOT / source["projection"]).open(encoding="utf8", newline="") as f:
                for row in csv.DictReader(f):
                    r = reports.get(row["report"])
                    if r and r["year"] == source["year"]:
                        self.assertEqual([row[k] for k in ("ccn", "start", "end", "total27", "total28", "label")],
                                         [r["ccn"], r["begin"], r["end"], str(r["amount"] or ""),
                                          str(r["gross"]), r["label"] or ""])
                        del reports[row["report"]]
        self.assertFalse(reports)
        self.assertEqual(self.data["archives"], read("config/case-archives.lock.json")["editions"])
        self.assertEqual({r["report"] for r in self.data["archive_rows"]}, {"627251", "664093"})
        for earlier in self.data["archive_rows"]:
            selected = self.cases[earlier["ccn"]]["chain"][1]
            self.assertEqual((earlier["report"], earlier["year"]), (selected["report"], selected["year"]))
            self.assertEqual({k: x["value"] for k, x in earlier["cells"].items()},
                             {k: x["value"] for k, x in selected["cells"].items()})

    def test_financial_bridges_and_atlas(self):
        for ccn, (year, report, amount, state, kind, label) in PEAKS.items():
            c = self.cases[ccn]
            r = c["chain"][1]
            self.assertEqual((r["year"], r["report"], r["amount"], r["state"], r["kind"], r["label"]),
                             PEAKS[ccn])
            cells = r["cells"]
            self.assertEqual(int(cells["G200000/02700/00300"]["value"]), amount)
            self.assertEqual(cells["G200000/02700/00000"]["value"], label)
            if ccn == "670102":
                self.assertEqual(int(cells["G300000/02702/00100"]["value"]), amount)
                self.assertEqual(r["other_expense"], amount)
                self.assertIsNone(r["allowances"])
            if ccn == "121300":
                self.assertEqual(int(cells["A000000/20000/00300"]["value"]), amount)
                self.assertEqual(r["expenses"], amount)
            for item in c["chain"]:
                orig = self.fin[ccn, item["report"]]
                self.assertEqual([item[k] for k in ("year", "csv_record", "begin", "end", "net", "expenses", "service", "income")],
                                 [orig[k] for k in ("year", "csv_record", "starts", "ends", "revenue", "expense", "service_income", "net_income")])
                self.assertEqual(item["gross"] - (item["allowances"] or 0), item["net"])
                self.assertEqual(item["service"] + (item["other_income"] or 0) - (item["other_expense"] or 0), item["income"])
            alt = scenario(self.fin[ccn, report], "test")
            self.close_dict(c["test"], dict(net=alt["revenue"], service=alt["service_income"],
                margin=margin(alt), income=alt["net_income"], other_expense=0,
                other_income=amount if ccn == "370057" else r["other_income"]))
            for region in ("state", "us"):
                for mode in ("filed", "test", "omit"):
                    group = [x for r in self.fin.values() if r["year"] == year and r["kind"] == kind
                             and (region == "us" or r["state"] == state) and (x := scenario(r, mode))]
                    loss = [r for r in group if r["service_income"] < 0]
                    dollars = sum(r["revenue"] for r in group)
                    service = sum(r["service_income"] for r in group)
                    self.close_dict(c[region][mode], dict(n=len(group), loss=len(loss),
                        recovery=sum(r["net_income"] > 0 for r in loss),
                        overall=sum(r["net_income"] < 0 for r in group),
                        income=sum(r["net_income"] for r in group), revenue=dollars, service=service,
                        pooled=100 * service / dollars, rate=100 * len(loss) / len(group)))

    def test_all_contiguous_pairs(self):
        timeline = self.data["timeline"]
        totals = {k: dict(n=0, jumps=0, divergent=0) for k in ("filed", "test", "omit")}
        affected = {}
        for ccn, y, rid, previous in self.priors:
            a, b = self.fin.get((ccn, previous)), self.fin.get((ccn, rid))
            if not a or not b or a["year"] != y-1 or b["year"] != y or a["kind"] != b["kind"]:
                continue
            if (date.fromisoformat(b["starts"]) - date.fromisoformat(a["ends"])).days != 1:
                continue
            for option, counts in totals.items():
                x, z = scenario(a, option), scenario(b, option)
                if not x or not z:
                    continue
                delta, jump, divergence = screen(x, z)
                counts["n"] += 1
                counts["jumps"] += jump
                counts["divergent"] += divergence
                if rid in IDS or previous in IDS:
                    rec = affected.setdefault((ccn, y), dict(ccn=ccn, year=y, report=rid, prior=previous))
                    if option == "filed":
                        rec.update(filed=delta, jump=jump, divergence=divergence)
                    else:
                        rec.update(test=delta, testJump=jump, testDivergence=divergence)
        self.assertEqual(len(affected), 6)
        self.assertEqual(len(timeline["pairs"]), 6)
        for actual, expected in zip(timeline["pairs"], sorted(affected), strict=True):
            self.close_dict(actual, affected[expected])
        for option, counts in totals.items():
            self.assertEqual(counts, timeline[option])
        self.assertEqual(totals["filed"], dict(n=50741, jumps=1619, divergent=186))
        # A displayed 30.0 can be below the threshold. Evaluate the unrounded margin.
        self.assertTrue(29.96 < affected["370057", 2016]["test"] < 30)
        self.assertFalse(affected["370057", 2016]["testJump"])
        self.assertTrue(affected["670102", 2024]["testJump"])

    def test_study_exposure(self):
        reach = self.data["reach"]
        history = [dict(zip(("ccn", "report", "year", "file_year", "hospital", "oid"), row[:6]))
                   for row in self.annual if row[0] in PEAKS]
        self.assertEqual(sorted(history, key=lambda x: x["year"]), reach["links"])
        self.assertEqual({(r["ccn"], r["year"]) for r in history}, {("370057", 2011), ("370057", 2012)})
        self.assertEqual(sum(r[1] in IDS for r in self.annual), reach["annual_hits"])
        self.assertEqual(reach["annual_hits"], 0)
        current = [r for r in js("site/study-data.js")["rows"] if r["eligible"]]
        county = js("site/context-data.js")["hospitals"]
        self.assertEqual(len(current), reach["current"])
        self.assertEqual(sum(bool(r["fips"]) for r in county), reach["county"])
        for row in current + county + self.mission["sites"]:
            self.assertNotIn(row["ccn"], PEAKS)
            self.assertNotIn(row.get("report"), IDS)
            self.assertNotIn(row.get("prior_report"), IDS)
        self.assertEqual({s["metric"] for s in reach["scope"]},
                         {"margin", "benefit", "issuer", "readmission", "mortality"})
        for row in reach["scope"]:
            key = row["metric"]
            exposed = [e for e in self.panel["events"] if key in e["values"]]
            peers = [self.controls[oid] for e in exposed for oid in e["values"][key].get("peers", [])]
            self.assertEqual(row["n"], len(exposed))
            self.assertEqual(row["peers"], len({c["ccn"] for c in peers}))
            for hospital in exposed + peers:
                self.assertNotIn(hospital["ccn"], PEAKS)
                for side in ("pre_report", "post_report"):
                    self.assertNotIn(hospital["values"][key].get(side), IDS)
            self.assertEqual(row["hits"], 0)

    def test_peer_sensitivity(self):
        people = {}
        for _, _, year, _, _, _, ein, person, valid in self.annual:
            if valid:
                people.setdefault((ein, year), []).append(person)

        def tags(record):
            ccn, ein, year = record["ccn"], record["ein"], record["t"]
            result = {("provider", ccn), ("filer", ein)}
            if systems := self.mission["systems"].get(ccn):
                result.add(("system", systems[0][0]))
            for y in (year-1, year):
                person, = people[ein, y]
                if person:
                    result.add(("officer", person))
            return result

        def observed(r):
            m = r["values"]["margin"]
            before, after = [self.fin[r["ccn"], m[k]] for k in ("pre_report", "post_report")]
            return margin(before), margin(after)

        for label, omit in [("baseline", set()), ("withoutThree", IDS), ("withoutFour", IDS | {"742827"})]:
            selected, contrasts, markers, peers = [], [], [], set()
            for e in self.panel["events"]:
                m = e["values"].get("margin")
                if not m or {m["pre_report"], m["post_report"]} & omit:
                    continue
                a, b = observed(e)
                selected.append((a, b, b-a))
                controls = [self.controls[k] for k in m.get("peers", [])]
                if not controls:
                    continue
                peers.update(c["ccn"] for c in controls)
                changes = []
                for c in controls:
                    obs = c["values"]["margin"]
                    self.assertFalse({obs["pre_report"], obs["post_report"]} & omit)
                    x, y = observed(c)
                    changes.append(y-x)
                contrasts.append((b-a, fmean(changes)))
                markers.append(set.union(*(tags(r) for r in [e, *controls])))

            # Compute connected sets afresh. Removing a bridge can split an existing group.
            pending = set(range(len(markers)))
            clusters = []
            while pending:
                seen = {pending.pop()}
                frontier = list(seen)
                while frontier:
                    i = frontier.pop()
                    adjacent = {j for j in pending if markers[i] & markers[j]}
                    pending -= adjacent
                    seen.update(adjacent)
                    frontier.extend(adjacent)
                clusters.append(seen)
            n, groups = len(contrasts), len(clusters)
            self.assertEqual((n, groups), (18, 12) if label == "withoutFour" else (19, 11))
            diffs = [x-y for x, y in contrasts]
            diff = fmean(diffs)
            scores = [sum(diffs[i] for i in group) - diff*len(group) for group in clusters]
            df = groups-1
            se = sqrt(sum(s*s for s in scores) * groups / df) / n
            half = float(stdtrit(df, .975)) * se
            matched = dict(n=n, groups=groups, controls=len(peers), difference=diff,
                           treated=fmean(x for x, _ in contrasts), comparison=fmean(y for _, y in contrasts),
                           lo=diff-half, hi=diff+half, se=se, p=float(2*stdtr(df, -abs(diff/se))), adj=None)
            pre, post, changes = zip(*selected)
            self.close_dict(self.data["reach"][label], dict(n=len(selected), before=fmean(pre),
                            after=fmean(post), change=fmean(changes), median=median(changes), matched=matched))


if __name__ == "__main__":
    unittest.main()
