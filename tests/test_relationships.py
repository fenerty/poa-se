"""Identity checks independent of browser display and the production join strategy."""
from collections import defaultdict
from decimal import Decimal
from itertools import combinations
import unittest

import duckdb

from pipeline import medicare, npi, provider_sources, relationships, wage_floor
from pipeline.portable import assignment


class Boundaries(unittest.TestCase):
    def test_address_is_candidate_evidence_only(self):
        key=provider_sources.address_key
        self.assertEqual(key("120 LA BREE AVENUE S","THIEF RIVER FALLS","MN","56701"),
                         key("120 LABREE AVENUE SOUTH","THIEF RIVER FALLS","MN","567011234"))
        self.assertNotEqual(key("1034 NORTH 500 WEST","PROVO","UT","84604"),
                            key("1034 SOUTH 500 WEST","PROVO","UT","84604"))
        self.assertNotEqual(key("425 ROBINSON ST","BINGHAMTON","NY","13901"),
                            key("425 ROBINSON ST","BINGHAMTON","NY","13904"))
        self.assertIsNone(key("PO BOX 143","CANTON","SD","57013"))
        self.assertIsNone(key("","CANTON","SD","57013"))

    def test_one_row_per_source_key(self):
        with duckdb.connect() as db:
            provider_sources.table(db,"ids","ccn:s npi:s",[["050757","1"],["050757","2"]])
            relationships.unique(db,"ids","ccn,npi")
            with self.assertRaisesRegex(ValueError,"Repeated"):
                relationships.unique(db,"ids","ccn")
            self.assertEqual(db.sql("select min(ccn) from ids").fetchone()[0],"050757")

    def test_portable_linkage(self):
        r=assignment("relationships-release.js")
        d=assignment("relationships-data.js")
        self.assertEqual(r["id"],medicare.fingerprint(r["manifest"]))
        self.assertEqual(r["view"],d["id"])
        self.assertEqual(r["id"],d["release"])
        self.assertEqual(d["warehouse"],assignment("medicare-release.js")["id"])
        self.assertEqual(len(d["records"]),6046)
        self.assertEqual(d["counts"]["tax_pairs"],6)
        self.assertEqual(len({(p["a"],p["b"]) for p in d["pairs"]}),9)
        self.assertEqual(d["wage"]["coverage"][0]["reports"],2)


@unittest.skipUnless((relationships.HOME/"selected.json").exists(),"Requires full relationship release")
class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db=duckdb.connect()
        cls.key,cls.manifest=relationships.attach(cls.db)
        cls.sources={s["id"]:s for s in cls.manifest["sources"]}

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_raw_enrollment_edges_without_sql(self):
        archive={row[0] for row in self.db.execute("SELECT ccn FROM provider_periods").fetchall()}
        linked=defaultdict(set)
        for row,_,number,_,_ in npi.pecos_links(*(medicare.checked(self.sources[k]).read_bytes()
                                                  for k in ("enrollments","additional"))):
            if row["CCN"] in archive:
                linked[number].add(row["CCN"])
        pairs={(a,b,k) for k,ids in linked.items() for a,b in combinations(sorted(ids),2)}
        self.assertEqual(pairs,set(self.db.execute("SELECT a,b,npi FROM shared_identifiers").fetchall()))
        self.assertEqual(len(pairs),11)
        self.assertIn(("241347","431333","1780781054"),pairs)
        self.assertIn(("520019","521313","1699068692"),pairs)
        self.assertEqual(self.db.sql("""SELECT ccn FROM npi_links WHERE npi='1144301102' ORDER BY 1""").fetchall(),
                         [("390006",),("39S006",),("39S006A",)])

    def test_organizations_and_locations_remain_separate(self):
        db=self.db
        self.assertEqual(db.sql("""SELECT count(distinct associate), count(distinct enrollment_id),
            count(distinct primary_npi) FROM provider_periods WHERE ccn IN ('431333','241347')""").fetchone(),
            (1,2,2))
        self.assertEqual(db.sql("""SELECT count(distinct t.oid), count(distinct t.tid),count(distinct t.license)
            FROM tax_candidates c JOIN tax_sites t USING(oid,tid) WHERE c.ccn IN ('431333','241347')""").fetchone(),
            (1,2,2))
        self.assertEqual(db.sql("""SELECT same_zip,different_location,match FROM shared_identifiers
            WHERE npi='1790842466'""").fetchone(),(True,True,None))
        self.assertEqual(db.sql("SELECT peer FROM provider_events WHERE ccn='390037'").fetchall(),[("390157",)])
        self.assertEqual(db.sql("""SELECT count(*) FROM tax_candidates WHERE
            rule='reviewed' AND (report_options>1 OR listing_options>1)""").fetchone()[0],0)
        self.assertEqual(db.sql("""SELECT count(*) FROM tax_candidates WHERE rule='candidate'
            AND report_options>1""").fetchone()[0],36)

    def test_dollars_and_grain(self):
        self.assertEqual(self.db.sql("""SELECT count(*),count(distinct w.report),sum(benefits),sum(wages)
            FROM provider_periods JOIN wage_reports w USING(edition,report,ccn,first_day,last_day)""").fetchone(),
            (6109,6109,113427666637,567310953997))
        self.assertEqual(self.db.sql("""SELECT count(*) FROM provider_periods
            WHERE report<>summary_report""").fetchone()[0],963)

    def test_corrected_wages_independent_to_the_cent(self):
        _,_,raw=wage_floor._puf(medicare.checked(self.sources["w27"]),"CN")
        expected={ccn:(num,Decimal(r[141])*100,Decimal(r[142])*100) for ccn,(num,r) in raw.items()}
        self.assertEqual(len(expected),3007)
        self.assertEqual({r[0]:r[1:] for r in self.db.execute(
            "SELECT ccn,puf_row,benefits_cents,wages_cents FROM wage_lineage").fetchall()},expected)
        self.assertEqual(self.db.sql("""SELECT sum(benefits_cents),sum(wages_cents),
             countif(benefit_delta_cents=0 AND wage_delta_cents=0) FROM wage_lineage""").fetchone(),
             (11059221739100,55016245659652,2888))
        self.assertEqual(self.db.sql("""SELECT ccn,report,wage_delta_cents FROM wage_lineage
            WHERE edition='ctearly' ORDER BY ccn""").fetchall(),
            [("050757","777305",0),("390081","777766",38161852)])
        self.assertEqual(self.db.sql("""SELECT count(*) FROM wage_lineage l ANTI JOIN wage_reports r
            USING(edition,report,ccn,first_day,last_day)""").fetchone()[0],0)
