"""Independent read-only checks of published evidence, the cohort and the PA scenario."""
from hashlib import sha256
import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

import duckdb


ROOT = Path(__file__).resolve().parents[1]
VERDICTS = {
    "reconciled": {"800403", "605672", "639627", "663909"},
    "scenario": {"811195"},
    "corroborated": {"745084", "807878", "844075", "825229", "723678", "827554", "827946", "827716"},
    "scope": {"627616", "615357", "721860"},
}
EXPECTED = set.union(*VERDICTS.values())
FOCUS = {"subtotal", "operating", "offset", "twice", "bridge"}


def bundle(name, assignment):
    text = (ROOT / name).read_text(encoding="utf-8")
    if not text.startswith(assignment) or not text.endswith(";\n"):
        raise AssertionError(f"Invalid JavaScript assignment in {name}")
    return json.loads(text[len(assignment):-2])


def filing(meta):
    root = ET.parse(ROOT / meta["path"])
    for tag in root.iter():
        tag.tag = tag.tag.split("}")[-1]
    return root


@unittest.skipUnless((ROOT / "data/raw/national").is_dir(), "National report warehouse and supporting documents")
class ProofTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ROOT / "site/proof-data.js").exists():
            raise unittest.SkipTest("Local proof release has not been built")
        cls.proof = bundle("site/proof-data.js", "window.MOC_PROOF = ")
        cls.national = bundle("site/national-data.js", "window.MOC_PROFILES = {};\nwindow.MOC_NATIONAL = ")
        cls.review = cls.proof["review"]
        cls.rows = {r["report"]: r for r in cls.review["rows"]}
        cls.context = cls.proof["context"]
        cls.db = db = duckdb.connect(config={"threads": 2})
        cls.addClassCleanup(db.close)
        inputs = cls.national["inputs"]
        db.read_parquet(str(ROOT / "data/watch" / inputs["watch"] / "screen.parquet")).create_view("prior")
        db.read_parquet(str(ROOT / "data/releases" / inputs["atlas"] / "reports.parquet")).create_view("atlas")
        db.read_parquet(str(ROOT / "data/raw/national/reports.parquet")).create_view("raw")
        ids = sorted(EXPECTED | cls.context["figures"].keys())
        cur = db.execute("select * from raw where report in (select unnest(?))", [ids])
        names = [c[0] for c in cur.description]
        cls.raw = {r[names.index("report")]: dict(zip(names, r)) for r in cur.fetchall()}

    def check_capture(self, meta):
        data = (ROOT / meta["path"]).read_bytes()
        self.assertEqual(len(data), meta["bytes"], meta["path"])
        self.assertEqual(sha256(data).hexdigest(), meta["sha256"], meta["path"])
        return data

    def test_exact_cohort_from_amounts(self):
        # Re-evaluate the previous equality conditions, including the dollar floor.
        older = {r[0] for r in self.db.sql("""
            select report from prior where (ip27 >= 1000000 and ip27=ip_base)
              or (op27 >= 1000000 and op27=op_base)
              or (total27 >= 1000000 and (total27=expense or total27=other_expense))
        """).fetchall()}
        self.assertEqual(older, {"742827", "604592", "627251", "633753", "820416", "828782"})
        current = [r[2] for r in self.national["hits"] if FOCUS.intersection(r[8])]
        self.assertEqual(len(current), 22)
        self.assertEqual(set(current), EXPECTED | older)
        self.assertEqual(set(self.rows), set(current) - older)
        self.assertEqual(len(self.review["rows"]), 16)
        self.assertEqual(len({r["ccn"] for r in self.rows.values()}), self.review["ccns"])
        self.assertEqual((self.review["selected"], self.review["previous"], self.review["ccns"]), (22, 6, 14))
        self.assertEqual(self.review["counts"], {k: len(v) for k, v in VERDICTS.items()})
        for verdict, ids in VERDICTS.items():
            self.assertEqual({k for k, r in self.rows.items() if r["verdict"] == verdict}, ids)

    def test_release_and_document_fingerprints(self):
        data = self.proof
        self.assertEqual(data["inputs"]["national"], self.national["id"])
        dest = ROOT / "data/proof" / data["id"]
        manifest = json.loads((dest / "manifest.json").read_bytes())
        self.assertEqual(manifest["inputs"], data["inputs"])
        self.assertEqual(manifest["reviews"], self.review["counts"])
        for path, expected in data["inputs"]["files"].items():
            self.assertEqual(sha256((ROOT / path).read_bytes()).hexdigest(), expected, path)
        for path, meta in manifest["files"].items():
            self.check_capture(dict(meta, path=str(dest / path)))
        self.assertEqual((dest / "proof-data.js").read_bytes(), (ROOT / "site/proof-data.js").read_bytes())
        documents = set()
        for r in self.rows.values():
            self.assertTrue(r["sources"] and r["searched"] and r["limitation"])
            for meta in r["sources"]:
                self.assertTrue(meta["locator"] and meta["checked"] and meta["url"].startswith("https://"))
                if not meta.get("path"):
                    continue
                self.check_capture(meta)
                documents.add(meta["path"])
                if meta["path"].endswith(".xml"):
                    doc = filing(meta)
                    for part, field in (("Begin", "begin"), ("End", "end")):
                        base = ".//TaxPeriod" + part
                        self.assertEqual(doc.findtext(base + "Dt") or doc.findtext(base + "Date"), r[field])
        self.assertEqual(len(documents), self.review["documents"])
        self.assertEqual(len(documents), manifest["documents"])

    def test_original_report_finances_and_rule(self):
        for key, r in self.rows.items():
            with self.subTest(report=key):
                raw = self.raw[key]
                self.assertEqual((r["ccn"], r["year"]), (raw["ccn"], raw["year"]))
                for date in ("begin", "end"):
                    self.assertEqual(r[date], raw[date].isoformat())
                self.assertEqual(r["net"], raw["gross"] - raw["allowances"])
                self.assertEqual(r["net"], raw["net"])
                self.assertEqual(r["expense"], raw["expenses"])
                self.assertEqual(r["service"], r["net"] - r["expense"])
                self.assertAlmostEqual(r["margin"], 100 * r["service"] / r["net"])
                self.assertEqual(r["income"], raw["income"])
                self.assertIn(r["match"]["id"], FOCUS)
                self.assertEqual(r["amount"], r["match"]["cells"][0][1])
                self.assertGreaterEqual(r["amount"], 1_000_000)
                self.assertIn(r["amount"], [v[0] for k, v in json.loads(raw["cells"]).items()
                                            if k.startswith("G2/")])

    def test_verified_examples_and_two_line_scenario(self):
        r = self.rows["800403"]
        f = r["figures"]
        self.assertEqual(self.raw["800403"]["gross"] - r["amount"], f["gross"])
        self.assertEqual(f["gross"], f["inpatient"] + f["outpatient"])
        self.assertEqual(f["patient"] - (r["net"] - r["amount"]), 1)
        self.assertEqual(f["income"] - (r["income"] - r["amount"]), 3)
        for key in ("605672", "639627", "663909"):
            r, raw = self.rows[key], self.raw[key]
            f = r["figures"]
            self.assertEqual(f["transfer"], r["amount"])
            self.assertEqual(raw["gross"] - f["transfer"], f["gross_charges"])
            self.assertEqual(f["gross_charges"] - raw["allowances"], f["net_without_transfer"])
            self.assertEqual(f["net_without_transfer"] - r["expense"], f["service_without_transfer"])
        r = self.rows["811195"]
        f = r["figures"]
        tax = filing(next(s for s in r["sources"] if s["path"].endswith(".xml")))
        audited = int(tax.findtext(".//TotalRevEtcAuditedFinclStmtAmt")) - int(tax.findtext(".//TotExpnsEtcAuditedFinclStmtAmt"))
        self.assertEqual(audited, f["audited_excess"])
        self.assertEqual(f["inpatient"] + r["amount"], f["repeated_total"])
        removal = f["repeated_total"] + f["pharmacy"]
        self.assertEqual(r["net"] - removal, f["illustrative_patient_revenue"])
        self.assertEqual(r["income"] - removal, audited + 2)
        self.assertNotEqual(r["income"] - r["amount"], audited)

    def test_scope_and_partial_bridges(self):
        r = self.rows["745084"]
        doc = filing(r["sources"][0])
        patient, fee = [int(n.findtext("TotalRevenueColumnAmt"))
                        for n in doc.findall(".//ProgramServiceRevenueGrp")[:2]]
        bad_debt = int(doc.findtext(".//IRS990ScheduleH/BadDebtExpenseAmt"))
        self.assertEqual(r["net"] + r["amount"] - (patient - bad_debt), 1)
        cells = json.loads(self.raw["745084"]["cells"])
        self.assertEqual(cells["G3/02300/001"][0], fee)
        self.assertIn(cells["G3/02701/001"][0], [int(v.text) for v in doc.findall(".//RecipientTable/CashGrantAmt")])
        f = self.rows["844075"]["figures"]
        self.assertEqual(f["hospital_net"] + self.rows["844075"]["amount"] - f["nonhospital_adjustments"],
                         self.rows["844075"]["net"])
        self.assertEqual(self.raw["825229"]["gross"], sum(self.rows["825229"]["figures"][k]
                                                        for k in ("clinic_gross", "hospital_gross")))
        r = self.rows["807878"]
        self.assertEqual(r["figures"]["group_operating"] - r["net"] - r["amount"], 471530)
        self.assertEqual(self.raw["723678"]["gross"] - self.rows["723678"]["amount"]
                         - self.rows["723678"]["figures"]["district_gross"], 1736069)
        for key in ("827554", "827946", "827716"):
            f = self.rows[key]["figures"]
            self.assertEqual(f["audit_patient"] + f["audit_other_operating"] - f["audit_expenses"]
                             + f["audit_investment"], self.rows[key]["income"])
            self.assertEqual(self.rows[key]["income"], -7712606)
        self.assertEqual(self.raw["721860"]["gross"] - self.raw["721860"]["charges"], 1)

    def test_period_and_tax_return_scope(self):
        for t in self.context["tax"]:
            self.check_capture(t)
            doc = filing(t)
            self.assertEqual(t["ein"], doc.findtext(".//Filer/EIN"))
            self.assertEqual(t["begin"], doc.findtext(".//TaxPeriodBeginDt"))
            self.assertEqual(t["end"], doc.findtext(".//TaxPeriodEndDt"))
            self.assertEqual(t["program"], int(doc.findtext(".//CYProgramServiceRevenueAmt")))
            self.assertEqual(t["listings"], len(doc.findall(".//HospitalFacilitiesGrp")))
            if t["ein"] == "232720289":
                self.assertEqual(t["auditExpenses"], int(doc.findtext(".//TotExpnsEtcAuditedFinclStmtAmt")))
        for key, row in self.context["figures"].items():
            raw = self.raw[key]
            for field in ("gross", "net", "expenses", "service", "income", "ccn", "year"):
                self.assertEqual(row[field], raw[field])

    def test_pa_replacement_from_full_state_cohort(self):
        group, = [g for g in self.proof["flips"] if g["id"] == "PA-CAH-2024"]
        base = self.db.sql("""
            select report_id, service_income, revenue from atlas where file_year=2024
            and state='PA' and kind='CAH' and disposition='Included'
        """).fetchall()
        self.assertEqual(len(base), 16)
        self.assertEqual([d["report"] for d in group["drivers"]], ["837482"])
        retained = [row for row in base if row[0] != "837482"]
        for members, amounts in ((base, group["base"]), (retained, group["after"])):
            self.assertEqual([len(members), sum(r[1] for r in members), sum(r[2] for r in members)],
                             [amounts[0], *amounts[4:6]])
        pa = {e["year"]: e for e in self.context["pa"]}
        for year, source in pa.items():
            self.assertTrue(self.check_capture(source).startswith(b"%PDF"))
            tax, = [t for t in self.context["tax"] if t["ein"] == "232720289" and int(t["year"]) == year]
            self.assertEqual(source["expense"], tax["auditExpenses"])
        self.assertEqual((pa[2024]["patient"], pa[2024]["expense"]), (17731764, 24987508))
        self.assertEqual((pa[2023]["patient"], pa[2023]["expense"]), (20657451, 24053531))
        self.assertEqual({self.raw[k]["net"] for k in ("837482", "817617", "785482")}, {20081179})
        test = {"service": sum(r[1] for r in retained) + pa[2024]["patient"] - pa[2024]["expense"],
                "net": sum(r[2] for r in retained) + pa[2024]["patient"]}
        self.assertEqual(test, self.context["paTest"])
        self.assertEqual(test, {"service": -6339588, "net": 686598025})
        self.assertLess(group["base"][4], 0)
        self.assertGreater(group["after"][4], 0)


if __name__ == "__main__":
    unittest.main()
