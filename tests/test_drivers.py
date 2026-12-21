"""Rebuild the state-level reversal analysis from reports and independent input tables."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import unittest

import duckdb

from pipeline.drivers import drivers

ROOT = Path(__file__).resolve().parents[1]
FOCUS = {"subtotal", "operating", "offset", "twice", "bridge"}
LIMITS = (20, 30, 40, 50, 75, 100, None)


def payload(name):
    raw = (ROOT / f"site/{name}-data.js").read_bytes()
    return json.loads(raw.split(f"window.MOC_{name.upper()} = ".encode())[1][:-2])


def inputs(db, data):
    """The prior link is from the provider history. Do not use the published changes or map values."""
    atlas = data["inputs"]["atlas"]
    study = payload("watch")["inputs"]["study"]
    for name, path in (
            ("ledger", f"data/releases/{atlas}/reports.parquet"),
            ("timeline", f"data/studies/{study}/provider_history.parquet"),
            ("statements", "data/raw/national/reports.parquet"),
            ("earlier", "data/raw/revisions/archive.parquet")):
        db.read_parquet(str(ROOT / path)).create_view(name)
    path = ROOT / "data/national" / data["id"] / "evidence.csv"
    db.read_csv(str(path), header=True, all_varchar=True).create_view("signals")
    rows = db.sql("""
        WITH reports AS (SELECT * FROM ledger WHERE disposition='Included'),
        version AS (
            SELECT * FROM earlier QUALIFY count(*) OVER (PARTITION BY ccn, "begin","end")=1
        )
        SELECT f.state || '-' || f.kind || '-' || f.file_year AS group_id,
               f.report_id AS report, f.ccn, f.city, f.starts::VARCHAR AS "begin", f.ends::VARCHAR AS "end",
               f.beds, f.csv_record AS record, f.expense AS expenses, f.net_income AS income,
               f.revenue AS net, f.service_income AS service, n.name, n.report AS covered, s.signals,
               b.report_id AS prior, b.service_income AS previous_service, b.revenue AS previous_net,
               CASE WHEN f.file_year<=2021 AND v.net>0 AND v.net-v.expenses=v.service
                    AND v.income IS NOT NULL THEN v.service END AS archived
          FROM reports f
          LEFT JOIN statements n ON (f.report_id,f.file_year,f.ccn,f.starts,f.ends)
                                 = (n.report,n.year,n.ccn,n.begin,n.end)
          LEFT JOIN signals s ON s.report=n.report AND s.ccn=n.ccn
          LEFT JOIN timeline t ON f.report_id=t.report AND f.file_year=t.year AND t.prior_ok
          LEFT JOIN reports b ON b.report_id=(CASE WHEN n.report IS NOT NULL THEN t.previous END)
                             AND b.ccn=f.ccn AND b.file_year+1=f.file_year
                             AND b.ends+1=f.starts AND b.kind=f.kind
          LEFT JOIN version v ON n.ccn=v.ccn AND n.begin=v.begin AND n.end=v.end
    """)
    cols = rows.columns
    groups = defaultdict(dict)
    for raw in rows.fetchall():
        r = dict(zip(cols, raw, strict=True))
        group = groups[r.pop("group_id")]
        if r["report"] in group or r["net"] <= 0:
            raise ValueError("Duplicate report or invalid denominator")
        r["tags"] = set((r.pop("signals") or "").split("|")) - {""}
        r["before"] = r["delta"] = None
        if r["prior"] is not None:
            r["before"] = Fraction(100 * r["previous_service"], r["previous_net"])
            r["delta"] = Fraction(100 * r["service"], r["net"]) - r["before"]
        group[r["report"]] = r
    return groups


def vector(rows):
    return [len(rows), sum(r["service"] < 0 for r in rows), sum(r["income"] < 0 for r in rows),
            sum(r["service"] < 0 < r["income"] for r in rows),
            *(sum(r[k] for r in rows) for k in ("service", "net", "income"))]


def margin(v):
    return Fraction(100 * v[4], v[5]) if v[5] else None


def crossing(a, b):
    return b is not None and min(a, b) < 0 < max(a, b)


def scenarios(groups, remove):
    """Re-aggregate retained reports directly, independent of subtracting selected rows."""
    flips, removed = set(), 0
    for key, reports in groups.items():
        all_rows = list(reports.values())
        retained = [r for r in all_rows if not remove(r)]
        removed += len(all_rows) - len(retained)
        if crossing(margin(vector(all_rows)), margin(vector(retained))):
            flips.add(key)
    return flips, removed


@unittest.skipUnless((ROOT / "data/raw/national").is_dir(), "National report warehouse")
class TestDrivers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = payload("national")
        with duckdb.connect(config={"threads": "1"}) as db:
            cls.groups = inputs(db, p)
        with duckdb.connect(config={"threads": "1"}) as db:
            db.read_parquet(str(ROOT / "data/raw/national/reports.parquet")).create_view("raw")
            cls.result = drivers(db, p)
        cls.flips = {g["id"]: g for g in cls.result["flips"]}

    def test_baseline_groups_and_revision_pairs(self):
        stats = self.result["stats"]
        broad, _ = scenarios(self.groups, lambda r: r["tags"])
        self.assertEqual(set(self.flips), broad)
        self.assertEqual(len(self.result["flips"]), len(broad))
        self.assertEqual(stats["groups"], len(self.groups))
        self.assertEqual(stats["reversals"], len(broad))
        self.assertEqual(stats["states"], len({s.split("-")[0] for s in broad}))
        pairs, versions = set(), set()
        for key, group in self.groups.items():
            rows = list(group.values())
            self.assertNotIn("US-", key)
            matched = [r for r in rows if r["archived"] is not None]
            if matched:
                pairs.add(key)
                if crossing(sum(r["archived"] for r in matched), sum(r["service"] for r in matched)):
                    versions.add(key)
            if key in broad:
                g = self.flips[key]
                self.assertEqual(g["paired"], len(matched))
                self.assertEqual(g["coverage"], sum(r["covered"] is not None for r in rows))
                self.assertEqual(g["base"], vector(rows))
                self.assertEqual(g["focus"], vector([r for r in rows if not r["tags"] & FOCUS]))
                self.assertEqual(g["after"], vector([r for r in rows if not r["tags"]]))
                self.assertAlmostEqual(g["change"], float(margin(g["after"]) - margin(g["base"])), places=9)
        self.assertEqual((stats["pairCount"], stats["versions"], stats["overlap"]),
                         (len(pairs), len(versions), len(versions & broad)))
        self.assertEqual(stats["near"], sum(abs(margin(g["base"])) < 1 for g in self.flips.values()))
        self.assertEqual(stats["toSurplus"], sum(margin(g["after"]) > 0 for g in self.flips.values()))

    def test_thresholds_and_individual_signal_sets(self):
        stats = self.result["stats"]
        for reports in self.groups.values():
            for r in reports.values():
                self.assertEqual("jump" in r["tags"], r["delta"] is not None and abs(r["delta"]) >= 30, r["report"])
        selectors = dict(all=lambda r: r["tags"], narrow=lambda r: r["tags"] & FOCUS,
                         no_jump=lambda r: r["tags"] - {"jump"}, jump=lambda r: "jump" in r["tags"],
                         only_jump=lambda r: r["tags"] == {"jump"})
        outcomes = {key: scenarios(self.groups, selector)[0] for key, selector in selectors.items()}
        self.assertEqual(stats["counts"], {k: len(v) for k, v in outcomes.items()})
        baseline = outcomes["all"]
        totals = []
        for t in LIMITS:
            changed, excluded = scenarios(self.groups, lambda r: r["tags"] - {"jump"} or
                                         (t is not None and r["delta"] is not None and abs(r["delta"]) >= t))
            totals.append(dict(threshold=t, excluded=excluded, count=len(changed), remain=len(changed & baseline),
                               new=len(changed - baseline)))
        self.assertEqual(self.result["thresholds"], totals)
        self.assertEqual(stats["jumpNeeded"], len(baseline - outcomes["no_jump"]))
        self.assertEqual(stats["jumpSufficient"], len(baseline & outcomes["jump"]))

    def test_brute_force_minimum_subsets_and_contributions(self):
        stats = self.result["stats"]
        single = multiple = sole_flag = 0
        labels, ccns = Counter(), []
        for key, g in self.flips.items():
            rows = self.groups[key]
            flags = {rid: r["tags"] for rid, r in rows.items() if r["tags"]}
            before, after = margin(g["base"]), margin(g["after"])
            self.assertEqual({d["report"] for d in g["drivers"]}, flags.keys(), key)
            self.assertEqual(len(g["drivers"]), len(flags))
            def omit(ids):
                return vector([r for rid, r in rows.items() if rid not in ids])
            def flipped(ids):
                return crossing(before, margin(omit(ids)))
            # Exhaust all smaller subsets, including mixed signs and overlapping rule memberships.
            minimum = next(n for n in range(1, len(flags)+1)
                           if any(flipped(set(ids)) for ids in combinations(flags, n)))
            self.assertEqual(g["minimum"], minimum, key)
            alone = {rid for rid in flags if flipped({rid})}
            needed = {rid for rid in flags if not flipped(flags.keys() - {rid})}
            self.assertEqual(g["sole"], len(alone))
            for field, expected in (("alone", alone), ("needed", needed)):
                self.assertEqual({d["report"] for d in g["drivers"] if d[field]}, expected, key)
            tags = set.union(*flags.values())
            self.assertEqual(g["only"], sorted(tag for tag in tags if flipped(
                {rid for rid, ids in flags.items() if tag in ids})))
            self.assertEqual(g["required"], sorted(tag for tag in tags if not flipped(
                {rid for rid, ids in flags.items() if ids - {tag}})))
            single += minimum == 1
            multiple += len(alone) > 1
            sole_flag += len(flags) == 1
            total = Fraction(0)
            for d in g["drivers"]:
                rid = d["report"]
                row = rows[rid]
                labels.update(row["tags"])
                ccns.append(row["ccn"])
                self.assertEqual(set(d["rules"]), row["tags"])
                for k in ("ccn", "name", "city", "begin", "end", "net", "service", "income",
                          "expenses", "beds", "record", "prior"):
                    self.assertEqual(d[k], row[k], (key, rid, k))
                for k in ("before", "delta"):
                    if row[k] is None:
                        self.assertIsNone(d[k])
                    else:
                        self.assertAlmostEqual(d[k], float(row[k]), places=9)
                leave = omit({rid})
                self.assertAlmostEqual(d["without"], float(margin(leave)), places=9)
                # Rescale the direct leave-one-out change by the ratio of retained revenues.
                share = (margin(leave) - before) * Fraction(leave[5], g["after"][5])
                self.assertAlmostEqual(d["contribution"], float(share), places=9)
                total += share
            self.assertEqual(total, after - before)
        self.assertEqual(stats["labels"], labels)
        self.assertEqual((stats["reports"], stats["providers"]), (len(ccns), len(set(ccns))))
        self.assertEqual((stats["single"], stats["multiple"], stats["soleFlag"]), (single, multiple, sole_flag))


if __name__ == "__main__":
    unittest.main()
