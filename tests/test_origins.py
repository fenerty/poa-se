"""Independent service-area reconstruction with DuckDB and paired, stacked-model inference."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

import duckdb
import numpy as np
from scipy import linalg, sparse, stats
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[1]
METRICS = ("poverty_pct", "uninsured_pct", "unemployment_pct")


def payload(name):
    return json.loads((ROOT/f"site/{name}-data.js").read_bytes().split(b" = ", 1)[1][:-2])


def holm(values):
    order = np.argsort(values)
    ranked = np.array(values)[order]
    adjusted = np.minimum(1, np.maximum.accumulate(ranked * np.arange(len(values), 0, -1)))
    return adjusted[np.argsort(order)]


def connected(rows, state):
    links = defaultdict(list)
    for i, r in enumerate(rows):
        keys = [("state", r["state"])] if state else [
            ("county",r["fips"]), ("network",r["system_id"] or r["oid"]), ("name",r["cluster"])]
        for k in keys:
            links[k].append(i)
    # Incidence matrix product connects reports sharing at least one identifier.
    positions = [(i,j) for j,group in enumerate(links.values()) for i in group]
    matrix = sparse.coo_matrix((np.ones(len(positions)),tuple(zip(*positions)))).tocsr()
    return connected_components(matrix @ matrix.T, directed=False)


def fitted(rows, origin, state):
    """Simultaneously fit both regressions and carry the cross-covariance into the contrast."""
    n = len(rows)
    g, membership = connected(rows,state)
    y = np.array([r["benefit"] for r in rows])
    common = [np.ones(n),np.log2([r["beds"] for r in rows])]
    common += [[r[k] for r in rows] for k in ("cah","rural") if len({r[k] for r in rows})>1]
    # Choose a different omitted region to check the coefficient is invariant.
    for area in sorted({r["region"] for r in rows})[:-1]:
        common.append([int(r["region"]==area) for r in rows])
    outcomes = []
    for j, step in enumerate([5,5,1]):
        home = np.array([r["home"][j] for r in rows])/step
        away = np.array([v[j] for v in origin])/step
        a,b = (np.column_stack(common+[v]) for v in (home,away))
        p = a.shape[1]
        design = linalg.block_diag(a,b)
        inverse = linalg.pinv(design)
        beta = inverse @ np.tile(y,2)
        resid = np.tile(y,2)-design @ beta
        scores = np.zeros((g,2*p))
        np.add.at(scores,np.tile(membership,2),design*resid[:,None])
        bread = inverse @ inverse.T
        cov = bread @ scores.T @ scores @ bread * (g/(g-1)) * ((n-1)/(n-p))
        estimates = {}
        for label, values in [("home",(1,0)),("origin",(0,1)),("difference",(-1,1))]:
            test = np.zeros(2*p)
            test[[p-1,-1]] = values
            effect = test @ beta
            se = np.sqrt(test @ cov @ test)
            low,high = stats.t.interval(.95,g-1,loc=effect,scale=se)
            estimates[label] = [effect,low,high,2*stats.t.sf(abs(effect/se),g-1)]
        outcomes.append(estimates)
    return g,outcomes


class OriginAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ROOT/"site/origins-data.js").exists():
            raise unittest.SkipTest("No origin analysis selected")
        cls.d = payload("origins")
        cls.ctx = payload("context")
        cls.study = payload("study")
        cls.dest = ROOT/"data/origins"/cls.d["id"]
        cls.config = json.loads((ROOT/"config/origins.lock.json").read_bytes())
        cls.comm = json.loads((ROOT/"config/community.lock.json").read_bytes())
        cls.sources = {e["id"]:e for e in cls.config["editions"]}
        cls.db = db = duckdb.connect(config={"threads":1})
        cls.addClassCleanup(db.close)
        for k in ("hsa","pop","rel","providers","output"):
            path = (cls.sources if k in cls.sources else cls.comm)[k]["path"]
            db.read_csv(str(ROOT/path),all_varchar=True,header=True,delimiter="|" if k=="rel" else ",",
                        null_padding=k=="hsa").create_view(k)
        db.execute("""
            CREATE TEMP TABLE stays AS
            SELECT MEDICARE_PROV_NUM ccn, ZIP_CD_OF_RESIDENCE z, TOTAL_CASES='*' masked,
                   nullif(TOTAL_CASES,'*')::int stays, nullif(TOTAL_DAYS_OF_CARE,'*')::int days_in,
                   TOTAL_CHARGES charges
            FROM hsa WHERE MEDICARE_PROV_NUM<>chr(26);
            CREATE TEMP TABLE areas AS
            SELECT fips, poverty_pct::double poverty, uninsured_pct::double uninsured,
                   unemployment_pct::double unemployment FROM output
            WHERE year='2024' AND poverty_pct IS NOT NULL AND uninsured_pct IS NOT NULL AND unemployment_pct IS NOT NULL;
            CREATE TEMP TABLE shares AS
            WITH land AS (
              SELECT GEOID_ZCTA5_20 z, STATEFP||COUNTYFP fips,
                     sum(POPULATION::double*AREALAND_PART::double/AREALAND_TRACT_20::double) pop_part
              FROM rel JOIN pop ON GEOID_TRACT_20=STATEFP||COUNTYFP||TRACTCE
              WHERE GEOID_ZCTA5_20 IS NOT NULL AND POPULATION::int>0 AND AREALAND_PART::bigint>0
              GROUP BY ALL)
            SELECT z,fips,pop_part/sum(pop_part) OVER (PARTITION BY z) weight,
                   row_number() OVER (PARTITION BY z ORDER BY pop_part DESC,fips) dominance,
                   count(*) OVER (PARTITION BY z) counties FROM land
        """)
        cls.areas = {k:values for k,*values in db.sql("from areas").fetchall()}
        county = {report:(ccn,fips) for report,ccn,fips in db.sql("""
            SELECT report_id,ccn,fips FROM providers WHERE year='2024' AND status='matched'""").fetchall()}
        cls.baseline = {}
        for v in cls.study["rows"]:
            if v["eligible"] and v["report"] in county:
                ccn, fips = county[v["report"]]
                if ccn!=v["ccn"] or ccn in cls.baseline:
                    raise AssertionError("Ambiguous reporting unit")
                cls.baseline[ccn] = dict(**v,fips=fips,home=cls.areas[fips])
        db.execute("CREATE TEMP TABLE sample(ccn VARCHAR PRIMARY KEY)")
        db.executemany("insert into sample values (?)",[(x,) for x in sorted(set(cls.baseline)|set(cls.config["providers"]))])
        cls.cell_counts = {ccn:(cells,masked,discharges,days_in) for ccn,cells,masked,discharges,days_in in db.sql("""
            SELECT ccn,count(*),sum(masked),coalesce(sum(stays),0),coalesce(sum(days_in),0)
            FROM stays JOIN sample USING(ccn) GROUP BY ccn""").fetchall()}
        # Sum within county first, normalize only over counties with complete area evidence.
        db.execute("""
            CREATE TEMP TABLE mass AS
            SELECT ccn,fips, sum(stays*weight) n_cases,sum(days_in*weight) n_days,
                   sum(stays) FILTER (WHERE dominance=1) n_dominant,
                   sum(stays) FILTER (WHERE counties=1) n_single,
                   sum(coalesce(stays,1)*weight) n_low, sum(coalesce(stays,10)*weight) n_high
            FROM stays JOIN sample USING(ccn) JOIN shares USING(z) JOIN areas USING(fips)
            GROUP BY ALL
        """)
        cls.masses = defaultdict(dict)
        for row in db.sql("FROM mass").fetchall():
            ccn,fips,*weights = row
            for mode,value in zip(("cases","days","dominant","single","low","high"),weights):
                if value:
                    cls.masses[ccn,mode][fips] = value
        cls.mapped = {}
        cls.values = {}
        for key, weights in cls.masses.items():
            cls.mapped[key] = sum(weights.values())
            cls.values[key] = np.average([cls.areas[f] for f in weights],axis=0,weights=list(weights.values()))
        cls.cohort = {}
        for ccn in cls.baseline:
            if ccn not in cls.cell_counts:
                cls.cohort[ccn] = "Absent CCN"
            elif not cls.cell_counts[ccn][2]:
                cls.cohort[ccn] = "No visible cases"
            else:
                coverage = cls.mapped.get((ccn,"cases"),0)/cls.cell_counts[ccn][2]
                cls.cohort[ccn] = "Included" if coverage>=.90 else "Below 90% mapped"

    def test_source_inventory_and_suppression(self):
        d,t = self.d,self.d["totals"]
        self.assertEqual(d["inputs"]["study"],self.study["id"])
        self.assertEqual(d["inputs"]["watch"],self.ctx["id"])
        self.assertEqual(d["sources"],self.config["editions"])
        for meta in d["sources"]:
            raw = (ROOT/meta["path"]).read_bytes()
            self.assertEqual((len(raw),sha256(raw).hexdigest()),(meta["bytes"],meta["sha256"]))
        for path,sig in d["inputs"]["files"].items():
            self.assertEqual(sha256((ROOT/path).read_bytes()).hexdigest(),sig)
        counts = self.db.sql("""
          SELECT count(*), count(distinct(ccn,z)),sum(masked),sum(not masked),sum(stays),
            min(stays),sum((days_in IS NULL)<>masked OR masked<>(charges='*')) FROM stays
        """).fetchone()
        self.assertEqual(counts,(1156701,1156701,1009706,146995,13512386,11,0))
        self.assertEqual(counts[2:5],(t["hidden"],t["visible"],t["cases"]))
        self.assertEqual(self.db.sql("""
          SELECT count(*),sum(n>1),sum(abs(w-1)>1e-10) FROM
            (SELECT z,count(*) n,sum(weight) w FROM shares GROUP BY z)
        """).fetchone(),(t["zctas"],t["grouped"],0))
        # The map should include all PA counties, not only those with visible cases.
        self.assertEqual(set(d["map"]),{f"42{x:03d}" for x in range(1,134,2)})
        self.assertTrue(all(p.startswith("M") and p.endswith("Z") for p in d["map"].values()))
        meta = json.loads((self.dest/"manifest.json").read_bytes())
        for name,source in meta["files"].items():
            raw = (self.dest/name).read_bytes()
            self.assertEqual(sha256(raw).hexdigest(),source["sha256"])
        self.assertEqual((ROOT/"site/origins-data.js").read_bytes(),(self.dest/"origins-data.js").read_bytes())

    def test_origin_and_home_comparisons(self):
        with (self.dest/"comparisons.csv").open(encoding="utf8",newline="") as f:
            exported = {r["ccn"]:r for r in csv.DictReader(f)}
        self.assertEqual(set(exported),set(self.baseline))
        self.assertEqual((len(self.baseline),len(self.d["comparisons"])),(451,451))
        self.assertEqual(Counter(self.cohort.values()),self.d["totals"]["excluded"])
        self.assertEqual(self.d["totals"]["candidates"],sum(r["eligible"] for r in self.study["rows"]))
        deltas = []
        for r in self.d["comparisons"]:
            c = r["ccn"]
            home = self.baseline[c]
            for k in ("benefit","fips","report","oid","home","begin","end"):
                self.assertEqual(r[k],home[k])
            self.assertEqual(r["reason"],self.cohort[c])
            self.assertEqual(r["reason"],exported[c]["reason"])
            _,masked,total,_ = self.cell_counts.get(c,(0,0,0,0))
            self.assertEqual((r["hidden"],r["visible"]),(masked,total))
            if (c,"cases") not in self.values:
                self.assertIsNone(r["mapped"])
                self.assertIsNone(r["origin"])
                continue
            mass = self.mapped[c,"cases"]
            self.assertLessEqual(mass,total+1e-7)
            self.assertAlmostEqual(mass,r["mapped"])
            self.assertAlmostEqual(self.masses[c,"cases"].get(r["fips"],0)/mass,r["homeShare"])
            expected = self.values[c,"cases"]
            np.testing.assert_allclose(r["origin"],expected,rtol=1e-10)
            np.testing.assert_allclose([float(exported[c]["origin_"+k]) for k in METRICS],expected,rtol=1e-10)
            if self.cohort[c]=="Included":
                deltas.append(expected-home["home"])
        self.assertEqual(len(deltas),444)
        for i,x in enumerate(np.array(deltas).T):
            recorded = self.d["shifts"][i]
            self.assertAlmostEqual(np.median(abs(x)),recorded["medianAbsolute"])
            self.assertEqual((sum(abs(x)>=1),sum(abs(x)>=2)),(recorded["atLeastOne"],recorded["atLeastTwo"]))
            self.assertEqual((sum(x>1e-8),sum(x< -1e-8)),(recorded["up"],recorded["down"]))

    def test_geisinger_and_weight_variants(self):
        d = self.d
        self.assertEqual(set(d["examples"]), set(self.config["providers"]))
        self.assertEqual(self.cell_counts["390006"][:3], (593,450,14036))
        self.assertAlmostEqual(self.mapped["390006","cases"],13952)
        self.assertEqual(d["filing"]["net"],d["filing"]["gross"]-d["filing"]["offsets"])
        self.assertEqual((d["filing"]["net"],d["filing"]["assistance"]),(131575243,10746671))
        for c,p in d["examples"].items():
            n,h,cases,days_in = self.cell_counts[c]
            self.assertEqual((n,h,cases),(p["cells"],p["hidden"],p["visible"]))
            fips, = self.db.execute("""
              SELECT fips FROM providers WHERE report_id=? AND ccn=? AND year='2024' AND status='matched'
            """,[p["report"],c]).fetchone()
            self.assertEqual(fips,p["home"]["fips"])
            for k,m in p["methods"].items():
                if (c,k) not in self.values:
                    self.assertIsNone(m)
                    continue
                total = {"low":cases+h,"high":cases+10*h,"days":days_in}.get(k,cases)
                retained = self.mapped[c,k]
                self.assertEqual(m["total"],total)
                self.assertAlmostEqual(m["mapped"],retained)
                self.assertAlmostEqual(m["coverage"],retained/total)
                self.assertAlmostEqual(m["homeShare"],self.masses[c,k].get(fips,0)/retained)
                np.testing.assert_allclose(m["values"],self.values[c,k],rtol=1e-10)
                if k=="cases":
                    distribution = m["distribution"]
                    self.assertEqual(len(distribution),len(self.masses[c,k]))
                    for record in distribution:
                        self.assertEqual(record["values"],self.areas[record["fips"]])
                        self.assertAlmostEqual(record["share"],self.masses[c,k][record["fips"]]/retained)

    def test_all_paired_slopes_and_joint_inference(self):
        families = {}
        all_differences = []
        for mode,result in self.d["models"].items():
            method = mode if mode in {"days","single","low","high","dominant"} else "cases"
            sample,origins = [],[]
            for c,row in self.baseline.items():
                if (c,method) not in self.values or (c,"cases") not in self.mapped:
                    continue
                coverage = self.mapped[c,"cases"]/self.cell_counts[c][2]
                if coverage<{"allVisible":0,"strict":.99}.get(mode,.9):
                    continue
                if mode=="calendar" and (row["begin"],row["end"])!=("2024-01-01","2024-12-31"):
                    continue
                sample.append(row)
                origins.append(self.values[c,method])
            groups, result_sets = fitted(sample,origins,mode=="state")
            self.assertEqual((len(sample),groups),(result["n"],result["groups"]),mode)
            self.assertEqual([v["key"] for v in result["estimates"]],list(METRICS))
            for field in ("home","origin","difference"):
                for row,est in zip(result["estimates"],result_sets,strict=True):
                    obs = row[field]
                    np.testing.assert_allclose([obs[k] for k in ("beta","lo","hi","p")],
                                               est[field],atol=2e-8,rtol=2e-8,err_msg=mode+" "+field)
                    families.setdefault((mode,field),[]).append((est[field][3],obs["adj"]))
                    if field=="difference":
                        all_differences.append((est[field][3],obs["acrossTests"]))
        self.assertEqual(len(all_differences),30)
        for family in [*families.values(),all_differences]:
            raw,adjusted = zip(*family)
            np.testing.assert_allclose(holm(raw),adjusted,atol=1e-7)


if __name__=="__main__":
    unittest.main()
