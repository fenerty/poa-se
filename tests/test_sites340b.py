"""Source, entity and address checks on the selected December 2026 HRSA edition."""
import unittest
from collections import Counter
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from pipeline import sites340b as sites


@unittest.skipUnless((sites.ROOT / "data/raw/340b").is_dir(), "HRSA workbook and Medicare CSVs")
class Registrations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = sites.run(verify=True)
        cls.parents = {x["id"]: x for x in cls.data["parents"]}
        cls.children = cls.data["sites"]

    def test_source_and_direct_worksheet_locator(self):
        source = self.data["source"]
        self.assertEqual(source["rows"], 95180)
        self.assertEqual(source["as_of"], "2026-12-20")
        # Independent spot checks using physical row tags and only the first 24 cells.
        with ZipFile(sites.ROOT / source["path"]) as book, book.open(sites.SHEET) as stream:
            needle = b'<row r="56124">'
            previous = b""
            while chunk := stream.read(131072):
                buf = previous + chunk
                _, found, tail = buf.partition(needle)
                if found and b"</row>" in tail:
                    cells = ET.fromstring(needle + tail.split(b"</row>", 1)[0] + b"</row>")
                    values = ["".join(x.itertext()) for x in cells[:24]]
                    self.assertEqual(values[:4], ["DSH390006", "17106", "DSH", "TRUE"])
                    self.assertEqual(values[13], "390006")
                    self.assertEqual(values[17], "100 NORTH ACADEMY AVENUE")
                    return
                previous = buf[-8192:]
        self.fail("Parent not found at expected worksheet row")

    def test_entities_and_scope(self):
        self.assertEqual((len(self.parents), len(self.children)), (8, 396))
        self.assertEqual(Counter(r["ccn"] for r in self.children if r["active"]),
                         {"390006":112, "390270":120, "390048":44, "390001":5})
        for r in self.children:
            parent = self.parents[r["parent"]]
            self.assertEqual((r["ccn"], r["parent_ce_id"]), (parent["ccn"], parent["ce_id"]))
            self.assertFalse(any(k in r for k in ["billing", "npi", "phone", "contact"]))
        self.assertEqual(self.parents["SCH390048-00"]["active_children"], 0)
        self.assertEqual(self.parents["DSH390048"]["active_children"], 44)
        self.assertEqual(self.parents["RRC390001-00"]["future_ends"], 5)
        self.assertEqual(self.data["summary"]["future_ends"], 7)
        self.assertEqual(len(self.data["zips"]), 26)
        self.assertEqual(sum(z["count"] for z in self.data["zips"]), 281)
        self.assertFalse(next(x for x in self.data["providers"] if x["ccn"]=="390337")["parents"])

    def test_grouped_addresses(self):
        active = [r for r in self.children if r["parent"]=="DSH390006" and r["active"]]
        self.assertEqual(len({r["zip"] for r in active}), 11)
        self.assertEqual(len({r["address_key"] for r in active}), 21)
        self.assertEqual(len({(r["address_key"],r["zip"]) for r in active}), 22)
        self.assertEqual([r["id"] for r in active if r["same_address"]], ["DSH390006ES"])
        self.assertEqual(sum(r["address_key"]=="255 ROUTE 220 HWY, MUNCY, PA" for r in active), 28)
        self.assertNotEqual(sites.address_key(["225 Route 220 Highway"],"Muncy","PA"),
                            sites.address_key(["255 ROUTE 220 HWY"],"Muncy","PA"))

    def test_mismatched_parent_stops_build(self):
        parent = self.parents["DSH390006"]
        child = next(r for r in self.children if r["parent"] == parent["id"])
        for change in [{"ccn":"390270"}, {"parent_ce_id":"000"}, {"parent":"missing"}]:
            with self.assertRaises(ValueError):
                sites.link([parent, {**child, **change}])


if __name__ == "__main__":
    unittest.main()
