"""Offline checks of county units, geography and source locators."""
import io
import json
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline import community as c


def insurance_archive(*rows):
    header = ("year,version,statefips,countyfips,geocat,agecat,racecat,sexcat,iprcat,"
              "NIPR,nipr_moe,NUI,nui_moe,NIC,nic_moe,PCTUI,pctui_moe,PCTIC,pctic_moe,"
              "PCTELIG,pctelig_moe,PCTLIIC,pctliic_moe,state_name,county_name,")
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("sahie_2013.csv", "\n".join(["Preamble", header, *rows]) + "\n")
    return data.getvalue()


class CommunityTest(unittest.TestCase):
    def test_insurance_scope_version_and_record_number(self):
        row = ("2013,Updated ,06,071,50,0,0,0,0,100,0,9,1,91,1,9.4,0.6,90.6,0.6,"
               "9.4,0.6,90.6,0.6,California,San Bernardino County,")
        data = insurance_archive(row.replace("071,50", "000,40"),
                                 row.replace(",50,0", ",50,1"),
                                 row.replace(",0,100", ",1,100"), row)
        table, meta = c.sahie(data, 2013)
        self.assertEqual(table, {(2013, "06071"): ("9.4", "0.6", 4, "San Bernardino County")})
        self.assertEqual(meta["header_line"], 2)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            c.sahie(insurance_archive(row, row), 2013)
        with self.assertRaisesRegex(ValueError, "version"):
            c.sahie(insurance_archive(row.replace("Updated ", "Original")), 2013)

    def test_poverty_fixed_width_including_aggregate_rows(self):
        def row(fips, rates):
            return (f"{fips:<34}{rates:<159}{'Example County':<46}CA est24all.txt 07JAN2026\n")
        data = row("06   0", "11.0 10.0 12.0") + row("06  71", "12.6 11.7 13.5")
        table, meta = c.saipe(data.encode(), 2024)
        self.assertEqual(table[2024, "06071"], ("CA", "Example County", "12.6", "11.7", "13.5", 2))
        self.assertEqual((meta["rows"], meta["county_rows"]), (2, 1))
        with self.assertRaisesRegex(ValueError, "interval"):
            c.saipe(data.replace("13.5", "10.5").encode(), 2024)
        with self.assertRaisesRegex(ValueError, "vintage"):
            c.saipe(data.encode(), 2023)

    def test_labor_unit_and_county_year(self):
        data = (b"FIPStxt,State,Area_Type,Year,Variable_Name,Value,Unit\n"
                b"06000,CA,040,2024,UnemploymentRate,6.1,Percent\n"
                b"06071,CA,050,2025,UnemploymentRate,6.0,Percent\n"
                b"06071,CA,050,2024,Unemployed,4000,Number of people\n"
                b"06071,CA,050,2024,UnemploymentRate,5.1,Percent\n")
        table, _ = c.laus(data)
        self.assertEqual(table, {(2024, "06071"): ("5.1", 4, "CA")})
        with self.assertRaisesRegex(ValueError, "unit"):
            c.laus(data.replace(b"Percent", b"Count"))

    def test_geography_and_missingness(self):
        areas = {(2014, "09001"): ("CT", "Fairfield County", "9.0", "8.4", "9.6", 2)}
        health = {(2014, "09001"): ("7.1", "0.3", 15, "Fairfield County")}
        labor = {(2014, "09110"): ("8.0", 24, "CT"), (2024, "09001"): ("1.0", 25, "CT")}
        row, = c.combine(areas, health, labor)
        self.assertEqual((row[6], row[-1]), ("", ""))
        with self.assertRaisesRegex(ValueError, "disagree"):
            c.combine(areas, {}, labor)
        with self.assertRaisesRegex(ValueError, "state mismatch"):
            c.combine(areas, health, {(2014, "09001"): ("1.0", 25, "CA")})
        self.assertEqual((c.pct("."), c.pct(" 0.0 ")), ("", "0.0"))
        with self.assertRaisesRegex(ValueError, "percent"):
            c.pct("101.0")

    def test_unique_state_county_file_year_only(self):
        counties = [
            (2024, "29189", "MO", "St. Louis County"), (2024, "29510", "MO", "St. Louis city"),
            (2024, "06071", "CA", "San Bernardino County"), (2024, "11001", "DC", "District of Columbia"),
            (2014, "09001", "CT", "Fairfield County"), (2024, "09110", "CT", "Capitol Planning Region"),
        ]
        reports = [(2024, "1", "010001", "MO", "SAINT LOUIS"),
                   (2024, "2", "010002", "MO", "St. Louis City"),
                   (2024, "3", "010003", "MO", "St Louis County"),
                   (2024, "4", "050327", "CA", "SAN BERNARDINO"),
                   (2024, "5", "050327", "CA", None),
                   (2024, "6", "010004", "CT", "FAIRFIELD"),
                   (2014, "7", "010004", "CT", "FAIRFIELD COUNTY"),
                   (2024, "8", "010005", "DC", "DC"),
                   (2024, "9", "010006", "PR", "SAN JUAN"),
                   (2024, "10", "010007", "MO", "SAN BERNARDINO"),
                   (2024, "11", "010008", "CA", "SAN BERNADINO")]
        links = c.crosswalk(counties, reports)
        self.assertEqual([r[6] for r in links],
                         ["", "29510", "29189", "06071", "", "", "09001", "11001", "", "", ""])
        self.assertEqual([r[-1] for r in links if r[-2] == "unmatched"],
                         ["ambiguous_county", "missing_county", "legacy_ct_county",
                          "outside_county_universe", "no_exact_county", "no_exact_county"])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            c.crosswalk(counties, reports + reports[:1])

    def test_fetch_checks_bytes_before_writing_and_refuses_drift(self):
        path, url = Path("sample.csv"), "https://example.test/data"
        item = {"path": path.as_posix(), "url": url, "bytes": 4, "sha256": c.digest(b"safe")}
        with TemporaryDirectory() as tmp, patch.object(c, "ROOT", Path(tmp)):
            with patch.object(c.urllib.request, "urlopen", return_value=io.BytesIO(b"fake")):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    c.load(item, path, url, True)
            self.assertFalse((Path(tmp) / path).exists())
            with patch.object(c.urllib.request, "urlopen", return_value=io.BytesIO(b"safe")):
                self.assertEqual(c.load(item, path, url, True), b"safe")
            with patch.object(c.urllib.request, "urlopen", side_effect=AssertionError):
                self.assertEqual(c.load(item, path, url, False), b"safe")
                with self.assertRaisesRegex(ValueError, "location"):
                    c.load(item, path, url + "?other", True)
        with self.assertRaisesRegex(ValueError, "offline"):
            c.run(fetch=True, verify=True)

    def test_pinned_coverage_and_resources(self):
        cfg = json.loads((c.ROOT / c.LOCK).read_bytes())
        self.assertEqual([(i["series"], i["year"], Path(i["path"]), i["url"]) for i in cfg["editions"]],
                         list(c.resources()))
        annual = cfg["counts"]["annual"]
        self.assertEqual(len(annual), len(c.YEARS))
        self.assertEqual(cfg["output"]["columns"], c.COUNTY_FIELDS)
        self.assertEqual(cfg["providers"]["columns"], c.PROVIDER_FIELDS)
        self.assertEqual(cfg["output"]["rows"], sum(row["counties"] for row in annual.values()))
        self.assertEqual(cfg["providers"]["rows"], sum(row["reports"] for row in annual.values()))
        self.assertEqual(annual["2024"]["reasons"]["legacy_ct_county"], 36)
        for row in annual.values():
            self.assertEqual(sum(row["reasons"].values()), row["reports"])


if __name__ == "__main__":
    unittest.main()
