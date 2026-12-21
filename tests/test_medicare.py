"""Exercise the filing grain, missing cells, temporal ambiguity and release gates."""
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import duckdb

from pipeline import medicare as m, medicare_identity, observatory
from pipeline.portable import assignment


class MedicareControls(unittest.TestCase):
    def test_conflicts_stay_unmatched(self):
        with duckdb.connect() as db:
            db.execute("""CREATE TABLE wage_reports AS
                SELECT * FROM (VALUES
                ('a','early',2023,'1','070036','2022-10-01','2023-09-30','1','2024-03-01',0),
                ('b','current',2023,'2','070036','2022-10-01','2023-09-30','1','2024-03-01',NULL),
                ('a','early',2023,'3','000003','2023-01-01','2023-12-31','1','2024-05-01',50),
                ('b','current',2023,'4','000003','2023-01-01','2023-12-31','1','2024-05-01',20),
                ('b','current',2023,'5','000003','2023-01-01','2023-12-31','1','2024-05-01',30),
                ('a','early',2023,'6','000004','2023-01-01','2023-06-30','1','2024-05-01',40),
                ('b','current',2023,'7','000004','2023-01-01','2023-12-31','1','2024-05-01',80)
                ) AS r(edition,vintage,year,report,ccn,first_day,last_day,status,receipt,benefits)""")
            db.execute((m.ROOT/"warehouse/wage_comparison.sql").read_text("utf8"))
            count = m.comparison_counts(db)
            self.assertEqual((count["ambiguous"], count["paired"], count["comparable"]), (3, 1, 0))
            self.assertEqual((count["early_only"], count["latest_only"]), (1, 1))
            self.assertEqual((count["early_total"], count["latest_total"]), (90, 130))
            self.assertEqual(db.execute("""SELECT early_amount,latest_amount,delta FROM wage_comparisons
                WHERE ccn='070036'""").fetchone(), (0, None, None))

    def test_duplicate_and_unlinked_cell_gate(self):
        with duckdb.connect() as db:
            db.execute("""CREATE TABLE filings AS SELECT 'a' AS edition, '1' AS report, 1 AS rpt_row;
                CREATE TABLE worksheet_cells AS SELECT 'a' AS edition, '1' AS report,
                    3 AS part, 500 AS line, 4 AS col, 10 AS nmrc""")
            m.validate_grain(db)
            db.execute("INSERT INTO worksheet_cells SELECT * REPLACE(11 AS nmrc) FROM worksheet_cells")
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                m.validate_grain(db)
            db.execute("UPDATE worksheet_cells SET report='9' WHERE nmrc=11")
            with self.assertRaisesRegex(ValueError, "Unlinked"):
                m.validate_grain(db)

    def test_cutoffs_never_fill_from_a_future_file(self):
        with duckdb.connect() as db:
            db.execute("""CREATE TABLE editions AS SELECT 'a' AS edition, 2023 AS year,
                TIMESTAMPTZ '2025-04-15 20:00:00+00' AS modified,
                TIMESTAMPTZ '2026-12-20 08:00:00+00' AS captured_at""")
            cutoff = datetime.fromisoformat("2025-06-30T12:00:00+00:00")
            self.assertEqual(m.edition_as_of(db, 2023, cutoff), "a")
            self.assertIsNone(m.edition_as_of(db, 2023, cutoff, "captured_at"))
            self.assertIsNone(m.edition_as_of(db, 2022, cutoff))
            with self.assertRaises(ValueError):
                m.edition_as_of(db, 2023, cutoff.replace(tzinfo=None))
            db.execute("INSERT INTO editions SELECT * REPLACE('b' AS edition) FROM editions")
            with self.assertRaisesRegex(ValueError, "Indistinguishable"):
                m.edition_as_of(db, 2023, cutoff)

    def test_bad_candidate_preserves_selected_edition(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            for n in range(2):
                folder = home/f"test-{n}"
                folder.mkdir()
                expected = str(n).encode()
                for table in m.ORDER:
                    (folder/(table+".parquet")).write_bytes(b"0")
                info = {"tables": {t: dict(bytes=1, sha256=sha256(expected).hexdigest()) for t in m.ORDER}}
                if n == 0:
                    key = m.select(folder, info, home)
                    self.assertEqual(m.select(folder, info, home), key)
                else:
                    with self.assertRaisesRegex(ValueError, "Changed Medicare table"):
                        m.select(folder, info, home)
                    self.assertEqual(m.release(home=home)[0], key)


class Observatory(unittest.TestCase):
    def test_release_chain(self):
        data = assignment("observatory-data.js")
        ledger = assignment("medicare-release.js")
        self.assertEqual(ledger["id"], m.fingerprint(ledger["manifest"]))
        self.assertEqual(data["warehouse"], ledger["id"])
        for study in ("connecticut", "retirement"):
            self.assertEqual(assignment(study+"-data.js")["warehouse"], ledger["id"])
        self.assertEqual(data["counts"], ledger["manifest"]["counts"])
        self.assertEqual(len(data["records"]), 6113)
        self.assertEqual(data["identity"]["shared_in_archive"], 16)

    @unittest.skipUnless((m.HOME/"selected.json").exists(), "Requires full local Medicare release")
    def test_direct_pecos_join_reproduces_simulation(self):
        paths = {r["id"]: m.checked(r) for r in medicare_identity.sources()
                 if r["id"] in ("enrollments", "additional")}
        links = medicare_identity._pecos(paths)
        with duckdb.connect() as db:
            m.attach(db)
            result = observatory.join_test(db)
            # Independently execute the unsafe join. A distinct report count still passes.
            db.execute("""CREATE TEMP TABLE links AS SELECT DISTINCT x.ccn,x.npi FROM
                unnest(?::STRUCT(ccn VARCHAR,npi VARCHAR)[]) t(x)""",
                       [[{"ccn": l["ccn"], "npi": l["npi"]} for l in links]])
            rows = db.execute("""SELECT count(*),count(distinct report),sum(benefits),
                    sum(benefits) FILTER(ccn='390006') FROM wage_reports LEFT JOIN links USING(ccn)
                    WHERE edition='hcris-2023'""").fetchone()
            self.assertEqual(rows, (result["rows"], result["reports"], result["repeated"], 4535762280))
            self.assertEqual(result["correct"], 113427666637)
            raw, _, _ = medicare_identity._puf(m.checked(next(
                s for s in medicare_identity.sources() if s["id"] == "w27")))
            fractional, = [r for r in raw if Decimal(r["puf_wages"]) % 1]
            self.assertEqual((fractional["ccn"], fractional["puf_row"], fractional["puf_wages"]),
                             ("390081", 2196, "8923123.52"))
            self.assertFalse(db.execute("SELECT * FROM identity_checks WHERE puf_row=2196").fetchall())
            self.assertIn(2196, {r["row"] for r in m.release()[1]["identity"]["puf_unmatched"]})

    @unittest.skipUnless((m.HOME/"selected.json").exists(), "Requires full local Medicare release")
    def test_money_survives_migration(self):
        a, b = [m.filing(*key) for key in (("ctearly", "793196"), ("hcris-2023", "830234"))]
        for k in ("ccn", "first_day", "last_day", "status", "receipt"):
            self.assertEqual(a[k], b[k])
        self.assertEqual((a["ccn"], a["row5"], b["row5"]), ("070036", 14382584, 12473181))
        self.assertEqual(b["benefits"]-a["benefits"], 37300166)
        self.assertEqual(b["pension"]-a["pension"], 29630474)
        with duckdb.connect() as db:
            _, info = m.attach(db)
            self.assertEqual(info["counts"]["large"], 220)
            self.assertEqual(db.execute("""SELECT count(*) FROM wage_comparisons
                WHERE same_metadata AND abs(delta)>=1000000""").fetchone()[0], 220)
            # Some releases reused report ids. Resolve only with the edition key.
            self.assertEqual(db.execute("""SELECT count(*) FROM wage_comparisons
                WHERE early_report=latest_report""").fetchone()[0], 931)
