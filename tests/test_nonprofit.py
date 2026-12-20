"""Small in-memory Schedule H examples. No external data or network is required."""

import csv
import hashlib
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline import nonprofit as study


def as_csv(*rows):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


class NonprofitTest(unittest.TestCase):
    def setUp(self):
        self.lock = json.loads((study.ROOT / study.LOCK).read_bytes())
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(study, "ROOT", self.root))
        self.fetch = self.enterContext(patch.object(study, "get", side_effect=lambda e: self.raw[e["id"]]))
        self.raw = {}
        self.header = {
            "OBJECTID": study.OID, "ORG_EIN": "012345678", "URL": study.SOURCES["lancaster"],
            "TAX_YEAR": "2024", "TAX_PERIOD_BEGIN_DATE": "2024-07-01",
            "TAX_PERIOD_END_DATE": "2025-06-30", "RETURN_TIME_STAMP": "2026-05-14T12:00:00-05:00",
        }
        self.listing = {
            **self.header, "TABLE_ID": "T1", "SH_05_HOSPITAL_FACILITY_NUM": "1",
            "SH_05_HOSPITAL_NAME_L1": "Example Hospital", "SH_05_HOSPITAL_ADDR_L1": "1 Main St",
            "SH_05_HOSPITAL_ADDR_CITY": "Example", "SH_05_HOSPITAL_ADDR_STATE": "MA",
            "SH_05_HOSPITAL_ADDR_ZIP": "01234", "SH_05_HOSPITAL_STATE_LIC_NUM": "123",
            "SH_05_HOSPITAL_FACILITY_GROUP": "A",
        }
        self.benefit = dict(self.header)
        detail = ""
        for prefix, tag, gross, offset in [
            ("TOT", "TotalCommunityBenefitsGrp", 60, 30),
            ("FA", "FinancialAssistanceAtCostTyp", 10, 0),
            ("MEDICAID", "UnreimbursedMedicaidGrp", 50, 30),
        ]:
            self.benefit.update({
                f"SH_01_{prefix}_EXP_TOT_COM_BEN": gross,
                f"SH_01_{prefix}_REV_DIRECT_OFFSET": offset,
                f"SH_01_{prefix}_EXP_NET_COM_BEN": gross - offset,
                f"SH_01_{prefix}_PCT_EXP_TOT": (gross - offset) / 100,
            })
            detail += f"""<{tag}>
                <TotalCommunityBenefitExpnsAmt>{gross}</TotalCommunityBenefitExpnsAmt>
                <DirectOffsettingRevenueAmt>{offset}</DirectOffsettingRevenueAmt>
                <NetCommunityBenefitExpnsAmt>{gross - offset}</NetCommunityBenefitExpnsAmt>
                <TotalExpensePct>{(gross - offset) / 100:.5f}</TotalExpensePct></{tag}>"""
        xml = f"""<Return xmlns="http://www.irs.gov/efile"><ReturnHeader>
            <Filer><EIN>012345678</EIN></Filer><ReturnTs>2026-05-14T12:00:00-05:00</ReturnTs>
            <TaxPeriodBeginDt>2024-07-01</TaxPeriodBeginDt><TaxPeriodEndDt>2025-06-30</TaxPeriodEndDt>
            <TaxYr>2024</TaxYr></ReturnHeader><ReturnData><IRS990><CYTotalExpensesAmt>100</CYTotalExpensesAmt>
            <CompCurrentOfcrDirectorsGrp><TotalAmt>5</TotalAmt></CompCurrentOfcrDirectorsGrp>
            <Form990PartVIISectionAGrp/></IRS990><IRS990ScheduleH>{detail}
            <HospitalFacilitiesGrp><FacilityNum>1</FacilityNum><BusinessName>
            <BusinessNameLine1Txt>Example Hospital</BusinessNameLine1Txt></BusinessName>
            <USAddress><AddressLine1Txt>1 Main St</AddressLine1Txt><CityNm>Example</CityNm>
            <StateAbbreviationCd>MA</StateAbbreviationCd><ZIPCd>01234</ZIPCd></USAddress>
            <StateLicenseNum>123</StateLicenseNum><FacilityReportingGroupCd>A</FacilityReportingGroupCd>
            </HospitalFacilitiesGrp></IRS990ScheduleH><IRS990ScheduleJ><RltdOrgOfficerTrstKeyEmplGrp>
            <TotalCompensationFilingOrgAmt>8</TotalCompensationFilingOrgAmt>
            <TotalCompensationRltdOrgsAmt>7</TotalCompensationRltdOrgsAmt>
            </RltdOrgOfficerTrstKeyEmplGrp></IRS990ScheduleJ></ReturnData></Return>"""
        self.pin("lancaster", xml.encode("utf-8-sig"))
        self.pin("benefits", as_csv(self.benefit))
        self.pin("facilities", as_csv(self.listing))
        self.pin("hospitals", as_csv({"Facility ID": "000001"}))
        self.lock["lancaster"] = dict(
            object_id=study.OID, ein="012345678", period_begin="2024-07-01", period_end="2025-06-30",
            return_timestamp=self.header["RETURN_TIME_STAMP"], facility_count=1, total_expenses=100,
            gross=60, offset=30, net=30, assistance=10, medicaid=20, part_ix_line_5=5,
            part_vii_rows=1, schedule_j_rows=1, schedule_j_organization=8, schedule_j_related=7,
        )

    def pin(self, key, data, rows=1):
        self.raw[key] = data
        entry = next(e for e in self.lock["editions"] if e["id"] == key)
        entry.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), rows=rows)

    def test_offline_check_and_restore_only_missing(self):
        with self.assertRaises(FileNotFoundError):
            study.verify(self.lock)
        self.fetch.assert_not_called()
        self.assertEqual(study.verify(self.lock, restore=True), self.lock["lancaster"])
        self.assertEqual(self.fetch.call_count, 4)
        self.fetch.reset_mock()
        study.verify(self.lock)
        self.fetch.assert_not_called()
        path = self.root / study.RAW / "hospitals.csv"
        path.unlink()
        study.verify(self.lock, restore=True)
        self.fetch.assert_called_once()
        self.assertEqual(path.read_bytes(), self.raw["hospitals"])

    def test_changed_publisher_bytes_are_never_installed(self):
        self.raw["hospitals"] += b"changed"
        with self.assertRaisesRegex(ValueError, "differs from lock"):
            study.verify(self.lock, restore=True)
        self.assertFalse((self.root / study.RAW).exists())

    def test_existing_corruption_is_not_replaced(self):
        study.verify(self.lock, restore=True)
        self.fetch.reset_mock()
        path = self.root / study.RAW / "benefits.csv"
        path.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "differs from lock"):
            study.verify(self.lock, restore=True)
        self.fetch.assert_not_called()
        self.assertEqual(path.read_bytes(), b"wrong")

    def test_rehashed_extract_still_has_to_reconcile_to_xml(self):
        for field, value, error in [
            ("ORG_EIN", "123456789", "header mismatch"),
            ("SH_01_MEDICAID_EXP_NET_COM_BEN", "21", "amount mismatch"),
            ("SH_01_TOT_PCT_EXP_TOT", "30", "amount mismatch"),
        ]:
            with self.subTest(field=field):
                self.pin("benefits", as_csv({**self.benefit, field: value}))
                with self.assertRaisesRegex(ValueError, error):
                    study.verify(self.lock, restore=True)

    def test_facility_id_and_address_evidence(self):
        self.pin("facilities", as_csv(self.listing, self.listing), rows=2)
        with self.assertRaisesRegex(ValueError, "repeated facilities key"):
            study.verify(self.lock, restore=True)
        self.pin("facilities", as_csv({**self.listing, "SH_05_HOSPITAL_ADDR_ZIP": "1234"}))
        with self.assertRaisesRegex(ValueError, "listings differ"):
            study.verify(self.lock, restore=True)

    def test_lock_cannot_redirect_downloads(self):
        for field, value in [("url", "https://example.com/"), ("path", "../other.csv")]:
            with self.subTest(field=field), patch.dict(self.lock["editions"][-1], {field: value}):
                with self.assertRaisesRegex(ValueError, "path or URL"):
                    study.verify(self.lock, restore=True)
        self.fetch.assert_not_called()
