"""Offline financial sensitivity replay, plus deliberate stress cases for mask boundaries."""
import json
from pathlib import Path
from statistics import fmean, median
import unittest

import numpy as np

from pipeline import sensitivity

ROOT = Path(__file__).resolve().parents[1]


def data(name):
    return json.loads((ROOT / "site" / (name + "-data.js")).read_bytes().split(b" = ", 1)[1][:-2])


@unittest.skipUnless(any((ROOT / "data/panels").glob("*/annual.parquet")), "Annual panel warehouse")
class Sensitivity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = data("panel")
        cls.study = data("study")
        cls.county = data("context")
        # Real four cases. The second call deliberately flags an observed control report,
        # an intervening year and separate current/prior records, regardless of screen status.
        cls.cases = sensitivity.run({"742827", "627251", "664093", "820416"}, {"627251", "664093", "820416"})
        cls.stress = sensitivity.run({"811922", "818834", "820133", "799868"}, {"821183"})

    def same(self, actual, expected):
        if isinstance(expected, dict):
            self.assertEqual(set(actual), set(expected))
            for k in expected:
                self.same(actual[k], expected[k])
        elif isinstance(expected, list):
            for a, b in zip(actual, expected, strict=True):
                self.same(a, b)
        elif isinstance(expected, float):
            self.assertAlmostEqual(actual, expected, places=8)
        else:
            self.assertEqual(actual, expected)

    def test_full_replay(self):
        json.dumps(self.cases, allow_nan=False)
        base = self.cases["baseline"]
        for method in ("dependent", "complete"):
            self.same(base["study"][method], self.study["models"])
            self.same(base["county"][method], self.county["results"])
            for metric, item in base["leadership"][method].items():
                published = self.panel["results"][metric]
                self.same(item, {k: published[k] for k in item})
        self.assertEqual(base["mission"]["n"], 480)
        self.assertEqual(base["mission"]["dependent"]["net"]["loss"]["n"], 131)
        self.assertAlmostEqual(base["mission"]["dependent"]["service"]["loss"]["benefit"], 8.78)
        self.assertEqual(base["study"]["n"], 478)
        self.assertEqual(base["county"]["n"], 451)

    def test_four_reviewed_records(self):
        base, three, four = (self.cases[k] for k in ("baseline", "narrow", "broad"))
        for key in ("study", "county", "mission"):
            self.assertEqual(base[key], four[key])
        self.assertEqual(three["leadership"], base["leadership"])
        adjusted = four["leadership"]["dependent"]
        margin = adjusted["margin"]
        self.assertEqual((margin["n"], margin["matched"]["n"], margin["matched"]["groups"]), (19, 18, 12))
        self.assertAlmostEqual(margin["change"], -1.9577879588274127)
        self.assertAlmostEqual(margin["matched"]["difference"], -.5983408519234718)
        self.assertAlmostEqual(margin["matched"]["lo"], -4.521697154592565)
        for key in ("issuer", "benefit", "mortality", "readmission"):
            self.assertEqual(adjusted[key]["n"], self.panel["results"][key]["n"])
            self.assertEqual(four["leadership"]["scope"][key]["hits"], 0)
        self.assertEqual(four["leadership"]["complete"]["benefit"]["n"], 12)

    def test_peer_and_intervening_year(self):
        result = self.stress["broad"]["leadership"]
        scope = result["scope"]["margin"]
        self.assertEqual((scope["hits"], scope["peer_hits"], scope["linked_hits"]), (0, 1, 1))
        self.assertEqual(scope["peer_direct"], ["OID-201433189349304008"])
        self.assertEqual(result["dependent"]["margin"]["n"], 20)
        self.assertEqual(result["complete"]["margin"]["n"], 19)
        # Independently pool surviving sets, giving each switch equal weight.
        controls = {c["oid"]: c for c in self.panel["controls"]}
        contrasts = []
        for event in self.panel["events"]:
            row = event["values"].get("margin")
            if not row or not row.get("peers"):
                continue
            peers = [controls[k]["values"]["margin"] for k in row["peers"]]
            if any("820133" in (v["pre_report"], v["post_report"]) for v in peers):
                continue
            contrasts.append(row["after"] - row["before"] - fmean(v["after"]-v["before"] for v in peers))
        matched = result["dependent"]["margin"]["matched"]
        self.assertEqual(matched["n"], len(contrasts))
        self.assertAlmostEqual(matched["difference"], fmean(contrasts))

    def test_which_inputs_change(self):
        base, broad, prior = (self.stress[k] for k in ("baseline", "broad", "narrow"))
        self.assertEqual(prior["study"]["dependent"]["primary"], base["study"]["dependent"]["primary"])
        self.assertEqual(prior["study"]["followup_n"], 196)
        self.assertEqual(prior["mission"], base["mission"])
        self.assertEqual(prior["county"], base["county"])
        s = broad["study"]
        self.assertEqual((s["current_hits"], s["prior_hits"], s["complete_n"]), (1, 1, 476))
        for field in ("pay", "benefit", "assistance", "mortality", "readmission"):
            self.assertEqual((s["scope"][field]["current_hits"], s["scope"][field]["hits"]), (1, 0))
        for family in ("primary", "secondary"):
            for row, old in zip(s["dependent"][family], base["study"]["dependent"][family], strict=True):
                if "margin" not in (row["x"], row["y"]):
                    for key in ("n", "g", "beta", "p"):
                        self.assertEqual(row[key], old[key])
        self.assertEqual(s["dependent"]["primary"][0]["n"], 214)
        self.assertEqual(s["complete"]["primary"][0]["n"], 213)
        self.assertEqual(broad["county"]["dependent"], self.county["results"])
        self.assertEqual(broad["county"]["complete"][0]["n"], 450)
        self.assertEqual(broad["mission"]["hits"], 1)
        self.assertEqual(broad["mission"]["dependent"]["net"]["loss"]["n"], 130)
        self.assertEqual(broad["mission"]["pay_n"], 563)

    def test_independent_2024_coefficients(self):
        for method in ("dependent", "complete"):
            model = self.stress["broad"]["study"][method]["primary"][0]
            rows = [r for r in self.study["rows"] if r["eligible"] and r["pay"]
                    and r["report"] != "811922" and (method == "dependent" or r["prior_report"] != "818834")]
            regions = sorted({r["region"] for r in rows})
            x = np.array([[np.log2(r["pay"]), np.log2(r["beds"]), r["rural"], r["cah"],
                           *[r["region"] == k for k in regions]] for r in rows])
            y = np.array([r["margin"] for r in rows])
            self.assertAlmostEqual(np.linalg.solve(x.T @ x, x.T @ y)[0], model["beta"], places=7)
        firms = [r for r in self.study["rows"] if r["report"] != "811922" and r["margin"] < 0]
        actual = self.stress["broad"]["mission"]["complete"]["service"]["loss"]
        self.assertEqual(actual["n"], len(firms))
        self.assertAlmostEqual(actual["benefit"], median(r["benefit"] for r in firms))

    def test_strict_input_contract(self):
        for malformed in ([1], "742827", {742827}, {None}, {""}, {" 742827"}, {"2024.0"}):
            with self.assertRaises(ValueError):
                sensitivity.run(malformed, set())

    def test_exposed_report_fixture(self):
        # Only the linked records, so the standalone test has no dependency on a scratch list.
        current = {"812847", "818085", "826229", "832918", "835985"}
        prior = {"780183", "818771", "820719", "822786", "824155", "825229", "833127", "839482"}
        longitudinal = {"742827", "833121", "767133", "839111"}
        audit = sensitivity.run(current | prior | longitudinal, {"825229", "742827"})
        wide = audit["broad"]
        self.assertEqual(wide["study"]["complete_n"], 466)
        self.assertEqual(wide["county"]["hits"], 5)
        self.assertEqual(wide["mission"]["hits"], 5)
        self.assertEqual(audit["narrow"]["study"]["complete_n"], 477)
        self.assertEqual(audit["narrow"]["study"]["current_hits"], 0)
        measures = {(r["x"], r["y"]): r for r in wide["study"]["dependent"]["primary"]}
        self.assertAlmostEqual(measures["pay", "margin"]["beta"], 3.757162503826)
        self.assertAlmostEqual(measures["shared", "margin"]["beta"], 10.128512884953)
        self.assertAlmostEqual(measures["margin", "benefit"]["beta"], -.348612264406)
        self.assertEqual(wide["leadership"]["scope"]["margin"]["peer_hits"], 0)
        self.assertEqual(wide["leadership"]["scope"]["margin"]["linked_peer_hits"], 1)
        self.assertEqual(wide["leadership"]["scope"]["mortality"]["linked_peer_hits"], 2)
        self.assertEqual(wide["leadership"]["dependent"]["mortality"]["matched"]["n"], 9)
        self.assertEqual(wide["leadership"]["complete"]["mortality"]["matched"]["n"], 7)
        self.assertIsNone(wide["leadership"]["complete"]["mortality"]["matched"]["p"])


if __name__ == "__main__":
    unittest.main()
