"""Run the browser's Maine job SQL against the pinned public Parquet."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from pipeline import dbt_replay, public_warehouse as public


ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
BOOT = """
const assert = require("node:assert/strict");
const fs = require("node:fs");
global.window = global;
require("./site/dbt-replay.js");
require("node:vm").runInThisContext(fs.readFileSync("site/maine-job-sql.js","utf8"));
const catalog = {financial:POA_DBT.release};
"""


def run_node(code, data=None):
    return subprocess.run([NODE, "-e", BOOT + code], cwd=ROOT, encoding="utf-8",
                          input=json.dumps(data), stdout=subprocess.PIPE, check=True).stdout


@unittest.skipUnless(NODE, "Requires Node")
class MaineJob(unittest.TestCase):
    def test_only_the_selected_compilation_and_known_modes(self):
        run_node("""
        const job = createMaineJob(catalog, POA_DBT);
        assert.throws(()=>createMaineJob({financial:"other"}, POA_DBT), /release/);
        assert.throws(()=>createMaineJob(catalog, {...POA_DBT, sql:"SELECT 1"}), /dbt SQL/);
        assert.throws(()=>job.sql("other"), /Unknown/);
        assert.equal(job.sql("baseline")[4], POA_DBT.sql);
        assert.deepEqual(job.sql("baseline"), job.sql("repair"));
        const duplicate = job.sql("duplicate");
        assert.deepEqual(duplicate.slice(0,3), job.sql("baseline").slice(0,3));
        assert.ok(duplicate.every(s=>s.length<=16000));
        assert.equal(job.canRepair(), false);
        """)

    @unittest.skipUnless((public.HOME / "manifest.json").is_file(), "Requires the Pages warehouse")
    def test_live_values_and_repair(self):
        import duckdb

        assets = {name: (ROOT / name).read_bytes() for name in
                  (*dbt_replay.SOURCES, dbt_replay.FINANCE, dbt_replay.OUTPUT)}
        raw = public.read_file(public.HOME, "manifest.json")
        self.assertEqual(sha256(raw).hexdigest(), public.MANIFEST_SHA256)
        manifest = json.loads(raw)
        self.assertEqual(dbt_replay.verify_public(assets), manifest["financial"])
        queries = json.loads(run_node("""
        const job = createMaineJob(catalog, POA_DBT);
        console.log(JSON.stringify([job.sql("baseline"),job.sql("duplicate")]));
        """))

        def execute(sql):
            result = db.execute("SELECT * FROM (\n" + sql + "\n) LIMIT 201")
            # The worker serializes Booleans as text.
            rows = [[str(v).lower() if isinstance(v, bool) else v for v in row]
                    for row in result.fetchall()]
            return dict(fields=[col[0] for col in result.description], rows=rows)

        with duckdb.connect() as db:
            db.execute("CREATE SCHEMA warehouse")
            db.execute("SET schema='warehouse'")
            for table in manifest["tables"]:
                name = table["name"]
                if name not in ("financial_reports", "financial_pairs", "financial_cells"):
                    continue
                paths = []
                for part in table["files"]:
                    data = public.read_file(public.HOME, part["name"])
                    self.assertEqual(sha256(data).hexdigest(), part["sha256"])
                    paths.append(str(public.HOME / part["name"]))
                    if part.get("value") == "hcris-2022":
                        edition = paths[-1]
                db.read_parquet(paths).create_view(name)
            expected = [[execute(sql) for sql in job] for job in queries]
            # The worker mounts only this shard after all 17 links have
            # established its scope. Require parity with all editions.
            db.read_parquet(edition).create_view("financial_cells", replace=True)
            self.assertEqual([[execute(sql) for sql in job] for job in queries], expected)

        run_node("""
        const [base, duplicate] = JSON.parse(fs.readFileSync(0, "utf8"));
        const calls = [], events = [];
        const job = createMaineJob(catalog,POA_DBT,async (sql,prune)=>{
          const i = job.sql("baseline").indexOf(sql);
          const index = i<0 ? job.sql("duplicate").indexOf(sql) : i;
          assert.equal(prune, index>=2);
          calls.push(index);
          return (i<0 ? duplicate : base)[index];
        });
        (async () => {
          await assert.rejects(job.run("repair"), /before repairing/);
          const initial = job.run("baseline");
          await assert.rejects(job.run("duplicate"), /already running/);
          const good = await initial;
          assert.equal(good.status,"passed");
          assert.deepEqual(good.exceptions,[]);
          assert.deepEqual([good.reports,good.pairs,good.exact,good.compareOnly,good.cells], [17,17,15,2,86]);
          assert.deepEqual([good.member,good.sourceRow,good.amount], ["HOSP10_2022_nmrc.csv",7399703,3664710590]);
          assert.deepEqual([good.g3Cells,good.net,good.targetRevenue,good.revenue], [3,2049507129,2049507129,6783996949]);
          const failure = await job.run("duplicate",(i,state)=>events.push([i,state]));
          assert.equal(failure.status,"failed");
          assert.equal(failure.revenue,good.revenue);
          assert.equal(failure.g3Cells,4);
          assert.deepEqual(failure.exceptions.map(e=>e.reportId),["800403"]);
          assert.deepEqual(events.at(-1), [5,"failed"]);
          assert.equal(job.canRepair(),true);
          failure.revenue = 0;
          calls.length = 0;
          const fixed = await job.run("repair");
          assert.equal(fixed.status,"partial");
          assert.equal(fixed.revenue,good.revenue);
          assert.equal(fixed.g3Cells,3);
          assert.equal(job.canRepair(),false);
          assert.deepEqual(calls, [3,4,5]);
          assert.deepEqual(fixed.tasks.map(t=>t.status), ["reused","reused","reused","passed","passed","passed"]);
          calls.length = 0;
          assert.equal((await job.run("baseline")).status,"passed");
          assert.deepEqual(calls,[0,1,2,3,4,5]);
          await job.run("duplicate");
          base[1].rows[0][base[1].fields.indexOf("in_edition")] = 16;
          calls.length = 0;
          await assert.rejects(job.run("baseline"), /Unexpected Maine results/);
          assert.deepEqual(calls, [0,1]);
          assert.equal(job.canRepair(),false);
        })().catch(e=>{console.error(e);process.exitCode=1});
        """, expected)
