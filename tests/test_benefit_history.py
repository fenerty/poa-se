"""Return grain, revisions, early schemas and offline replay."""
import csv
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline import benefit_history as h


def filing(number=1, **updates):
    oid = f"OID-{number:018d}"
    row = dict(OBJECTID=oid, ORG_EIN="001234567", ORG_NAME_L1="Test, Inc", ORG_NAME_L2="",
               TAX_YEAR="2009", TAX_PERIOD_BEGIN_DATE="2009-01-01", TAX_PERIOD_END_DATE="2009-12-31",
               RETURN_PARTIAL_X="FALSE", RETURN_GROUP_X="FALSE", RETURN_AMENDED_X="FALSE",
               RETURN_TIME_STAMP="2011-01-15", RETURN_TYPE="990", RETURN_TAXPER_DAYS="365",
               URL="https://gt990datalake-rawdata.s3.amazonaws.com/EfileData/XmlFiles/" +
                   oid[4:] + "_public.xml",
               SH_01_TOT_EXP_NET_COM_BEN="80", SH_01_TOT_EXP_TOT_COM_BEN="100",
               SH_01_TOT_REV_DIRECT_OFFSET="20", SH_01_FA_EXP_NET_COM_BEN="10",
               SH_01_MEDICAID_EXP_NET_COM_BEN="40", SH_01_TOT_PCT_EXP_TOT="0.0800")
    return {**row, **updates}


def site(row, number=1, checked="X"):
    return dict(row, TABLE_ID=f"TID-000-000-{number:03d}", SH_05_HOSPITAL_LIC_X=checked,
                SH_05_HOSPITAL_NAME_L1="Sample", SH_05_HOSPITAL_NAME_L2="Hospital",
                SH_05_HOSPITAL_ADDR_L1="10 Main St", SH_05_HOSPITAL_ADDR_CITY="Town",
                SH_05_HOSPITAL_ADDR_STATE="ME", SH_05_HOSPITAL_ADDR_ZIP="01001")


def normalize(filings, sites):
    a, b = io.StringIO(), io.StringIO()
    stats = h.write_year(2009, enumerate(filings, 1), enumerate(sites, 1), csv.writer(a),
                         csv.writer(b), set(), set())
    return ([dict(zip(h.FILING_FIELDS, r, strict=True)) for r in csv.reader(io.StringIO(a.getvalue()))],
            [dict(zip(h.SITE_FIELDS, r, strict=True)) for r in csv.reader(io.StringIO(b.getvalue()))],
            stats)


class HistoryTest(unittest.TestCase):
    def test_early_schema_and_nonoverlapping_grains(self):
        r = filing()
        rows, sites, counts = normalize([r], [site(r), site(r, 2, ""), site(filing(2))])
        self.assertEqual((len(rows), len(sites)), (1, 3))
        self.assertEqual((rows[0]["listing_count"], rows[0]["licensed_count"]), ("2", "1"))
        self.assertEqual((sites[0]["number"], sites[0]["license"], sites[0]["zip"]), ("", "", "01001"))
        self.assertEqual((sites[-1]["has_filing"], counts["orphan_rows"]), ("0", 1))
        self.assertEqual(rows[0]["net"], "80")
        self.assertEqual(rows[0]["ein"], "001234567")

    def test_choose_exactly_one_amendment(self):
        r = filing()
        amended = filing(2, RETURN_AMENDED_X="TRUE")
        selected, _, _ = normalize([r, amended], [site(r), site(amended)])
        self.assertEqual([item["reason"] for item in selected], ["Superseded original", "Comparable"])
        for pair in ([r, filing(3)], [amended, filing(3, RETURN_AMENDED_X="TRUE")]):
            rows, _, _ = normalize(pair, list(map(site, pair)))
            self.assertEqual({item["reason"] for item in rows}, {"Unresolved revisions"})

    def test_peers_ignore_dollars_but_require_valid_period_and_listing(self):
        r = filing(SH_01_MEDICAID_EXP_NET_COM_BEN="")
        output, _, _ = normalize([r], [site(r)])
        self.assertEqual([output[0][key] for key in ("eligible", "total_eligible", "pay_eligible",
                                                     "medicaid")], ["0", "1", "1", ""])
        for x in [filing(RETURN_PARTIAL_X="TRUE"), filing(RETURN_GROUP_X="TRUE"),
                  filing(RETURN_TAXPER_DAYS="364")]:
            result = normalize([x], [site(x)])[0][0]
            self.assertEqual([result[k] for k in ("eligible", "total_eligible", "pay_eligible")],
                             ["0", "0", "0"])
        self.assertEqual(normalize([r], [])[0][0]["pay_eligible"], "0")

    def test_bad_identity_or_duplicate_rows(self):
        row = filing()
        for filings, sites in [([row], [site(row), site(row)]), ([row, row], [site(row)]),
                               ([row], [site(filing(ORG_EIN="000000002"))])]:
            with self.assertRaises(ValueError):
                normalize(filings, sites)

    def test_missing_percentage_does_not_change_original_rule(self):
        r = filing(SH_01_TOT_PCT_EXP_TOT="")
        result = normalize([r], [site(r)])[0][0]
        self.assertEqual((result["eligible"], result["total_eligible"]), ("1", "0"))

    def test_restore_and_verification(self):
        input_lock = json.loads((h.ROOT / h.LOCK).read_bytes())
        meta = input_lock["editions"][0]
        payload = b"OBJECTID,ORG_EIN,TAX_YEAR\nOID-123456789012345678,000000123,2009\n"
        meta.update(bytes=len(payload), sha256=h.digest(payload), rows=1,
                    header_sha256=h.digest(b"OBJECTID\nORG_EIN\nTAX_YEAR"))
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(h, "ROOT", root))
        with patch.object(h, "get", return_value=payload) as fetch:
            with self.assertRaises(FileNotFoundError):
                list(h.read_table(meta))
            self.assertEqual(list(h.read_table(meta, fetch=True))[0][1]["ORG_EIN"], "000000123")
            self.assertEqual(len(list(h.read_table(meta))), 1)
            fetch.assert_called_once_with(meta["url"])
            (root / meta["path"]).write_bytes(b"edited")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                list(h.read_table(meta))
        meta["url"] = "https://example.org/data"
        with self.assertRaisesRegex(ValueError, "source"):
            h.validate(input_lock)

    def test_pinned_2024_matches_current_study(self):
        if not (h.ROOT / h.OUTPUT).is_file():
            self.skipTest("Restore local filing tables first")
        with (h.ROOT / h.OUTPUT).open(encoding="utf-8", newline="") as stream:
            rows = [r for r in csv.DictReader(stream) if r["year"] == "2024"]
        self.assertEqual(len(rows), 2278)
        self.assertEqual(sum(int(r["eligible"]) for r in rows), 1333)
        self.assertEqual(sum(int(r["listing_count"]) for r in rows), 3787)
