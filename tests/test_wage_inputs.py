"""Regression gates for the warehouse-to-wage replay and its presentation boundary."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from pipeline import dempsey, wage_inputs
from pipeline.portable import assignment


def result(parent, value):
    item = dict(parent=parent, value=value)
    item["id"] = sha256(wage_inputs.serialize(item)).hexdigest()[:16]
    return item


class WageInputTests(TestCase):
    def test_pin_matches_published_payment_evidence(self):
        # This is a delivery check only. No analytical step needs this file.
        evidence = assignment("payments-data.js")
        self.assertEqual(evidence["id"], wage_inputs.PAYMENT_EDITION)
        members = {(r["member"], r["sha256"]) for r in evidence["psf"] if r["source"] == "ipsf27"}
        self.assertEqual(members, {(wage_inputs.IPSF_MEMBER, wage_inputs.IPSF_SHA256)})

    def test_provider_member_rejects_wrong_hash_or_multiple_candidates(self):
        for names in ([wage_inputs.IPSF_MEMBER], [wage_inputs.IPSF_MEMBER, "other/IPSF_INP_2026.parquet"]):
            data = BytesIO()
            with ZipFile(data, "w") as archive:
                for name in names:
                    archive.writestr(name, b"wrong")
            with self.assertRaises(ValueError):
                wage_inputs.ipsf27(data)

    def test_filing_requires_exact_identity_period_amount_and_row(self):
        raw = dict(report="793196", status="1", received="2024-11-25", row=4531,
                   cells={"IIIWG5":[91915407, 14382584], "IIIWG6":[356145108, 14382588],
                          "IVWG4":[22213836, 14382596]})
        record = dict(report="793196", ccn="070036", status="1", receipt="2024-11-25", rpt_row=4531,
                      first_day="2023-07-01", last_day="2024-06-30",
                      benefits=91915407, wages=356145108, pension=22213836,
                      row5=14382584, row6=14382588, row4=14382596)
        dempsey._check_filing(raw, record)
        for field, wrong in (("ccn", "70036"), ("report", "830234"), ("first_day", "2024-01-01"),
                             ("last_day", "2024-07-01"), ("row4", 14382584), ("row6", None),
                             ("pension", 0), ("benefits", 91915408), ("receipt", None)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                dempsey._check_filing(raw, dict(record, **{field: wrong}))

    def test_run_scoped_cache(self):
        with patch("pipeline.wage.verify", return_value={}) as upstream:
            first = wage_inputs.WageRun()
            self.assertIs(first.wage, first.wage)
            upstream.assert_called_once()
            wage_inputs.WageRun().wage
            self.assertEqual(upstream.call_count, 2)

    def test_empty_site_and_failed_preflight(self):
        run = SimpleNamespace()
        parent = wage_inputs.PAYMENT_EDITION
        for stage in ("wage", "connecticut", "retirement", "dempsey"):
            obj = result(parent, stage)
            setattr(run, stage, obj)
            parent = obj["id"]
        with TemporaryDirectory() as folder, patch.object(wage_inputs, "WageRun", return_value=run), \
                patch("builtins.print"):
            site = Path(folder)
            wage_inputs.replay(build=True, site=site)
            before = {path: path.read_bytes() for path in site.iterdir()}
            self.assertEqual(len(before), 4)
            wage_inputs.replay(site=site)
            run.dempsey["value"] = "unverified"
            with self.assertRaisesRegex(ValueError, "Changed result"):
                wage_inputs.replay(build=True, site=site)
            run.dempsey = result(run.wage["id"], "old parent")
            with self.assertRaisesRegex(ValueError, "Wrong parent"):
                wage_inputs.replay(build=True, site=site)
            self.assertEqual(before, {path: path.read_bytes() for path in site.iterdir()})
