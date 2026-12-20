"""Keep riskier matches outside the hospital financial comparison."""
import unittest

from pipeline.enrich import enhance, crosscheck, validate


def entity(**fields):
    return dict(dict(name="Valley Hospital",address="10 Hill Street",city="Valley",
                     state="AL",zip="35000",ccn="010001"),**fields)


def filing(**fields):
    return entity(**dict(dict(ccn=None,oid="OID1",listing="T1",record=1,status="review",
                              begin="2024-01-01",end="2024-12-31",options=[0]),**fields))


def report(**fields):
    return entity(**dict(dict(name="Valley Health System",basis="cost",idx=0,
                              begin="2024-01-01",end="2024-12-31"),**fields))


def enrollment(**fields):
    return entity(**dict(dict(source="PECOS",as_of="2024-12-05",npi="1000000000",
                              npi_role="primary",enrollment_id="E1",source_record="10"),**fields))


def registry(**fields):
    return enrollment(**dict(dict(source="NPPES",as_of="2026-12-14",shared_ccns="1",
                                  enumerated="2008-01-01",name_created="2021-01-01",
                                  updated="2025-05-06",name_kind="dba"),**fields))


class TestEvidence(unittest.TestCase):
    def link(self,s,*proof,provider=None):
        enhance([s],[provider or report()],proof)
        return s

    def test_alternate_name_and_number_as_text(self):
        s=self.link(filing(),enrollment())
        self.assertEqual((s["ccn"],s["rule"]),("010001","address"))

    def test_same_address_and_number_do_not_prove_identity(self):
        for p in (enrollment(name="Rehab Center"),enrollment(city="East Valley"),
                  enrollment(ccn="01T001"),enrollment(as_of="2025-01-01")):
            self.assertIsNone(self.link(filing(),p)["ccn"])
        for a in ("10 Church Street","10 Hill Avenue","11 Hill Street"):
            self.assertIsNone(self.link(filing(),enrollment(),provider=report(name="Valley Hospital",address=a))["ccn"])

    def test_missing_street_suffix_needs_name_and_zip(self):
        p=report(name="Valley Hospital",address="10 Hill")
        self.assertEqual(self.link(filing(),enrollment(),provider=p)["rule"],"name")
        self.assertIsNone(self.link(filing(zip="35111"),enrollment(),provider=p)["ccn"])

    def test_exact_period_and_unique_ccn(self):
        s=self.link(filing(end="2024-12-29"),enrollment())
        self.assertEqual((s["ccn"],s["identity_ccn"]),(None,"010001"))
        self.assertIsNone(self.link(filing(),enrollment(),enrollment(ccn="010002"))["ccn"])
        s=filing()
        enhance([s],[report(),report(idx=1)],[enrollment()])
        self.assertEqual(s["gate"],"Multiple reports for the period")

    def test_competing_listings_on_one_return(self):
        sites=[filing(),filing(listing="T2",record=2)]
        enhance(sites,[report()],[enrollment()])
        self.assertTrue(all(s["ccn"] is None for s in sites))

    def test_npi_is_never_sufficient(self):
        p=enrollment(name="Holding Company")
        self.assertEqual(self.link(filing(),p,registry())["rule"],"nppes")
        self.assertIsNone(self.link(filing(),registry())["ccn"])
        for bad in (dict(shared_ccns="2"),dict(name_kind="former"),dict(npi_role="additional"),
                    dict(enumerated="2025-01-01"),dict(name_created="2025-01-01"),
                    dict(name_kind="legal"),dict(npi="1999999999"),dict(enrollment_id="E2"),
                    dict(address="20 Hill St")):
            with self.subTest(bad=bad):
                self.assertIsNone(self.link(filing(),p,registry(**bad))["ccn"])

    def test_validation_cannot_create_or_retract_matches(self):
        a=self.link(filing(),enrollment())
        b=self.link(filing(),enrollment(name="Different"))
        check=validate([a,b],[entity(source="QIES",as_of="2024-12-02",name="Other",address="55 Main St")])
        self.assertEqual((a["ccn"],b["ccn"],check["added"]["agree"]),("010001",None,0))

    def test_provisional_never_changes_financial_identity(self):
        a=self.link(filing(begin="2024-10-01",end="2025-09-30"),enrollment())
        p=report(begin=a["begin"],end=a["end"])
        self.assertEqual(crosscheck([a],[p]),1)
        self.assertIsNone(a["ccn"])
        self.assertEqual(crosscheck([a],[p,p]),0)
        self.assertIsNone(a["provisional"])

    def test_conflicting_later_ccn_goes_to_review(self):
        s=filing()
        enhance([s],[report(),entity(basis="directory",record=2,ccn="010002")],[enrollment()])
        self.assertEqual((s["ccn"],s["audit"],s["status"]),(None,"other identity","review"))
