/* The browser evaluates six read-only queries. Each is complete SQL that
   can also run in the editor. Only the exercise model repeats an input.
   The release, the compiled dbt test, and the three files stay unchanged. */
function createMaineJob(catalog, dbt, query) {
  "use strict";
  if (catalog.financial!=="594e952b3ec457b4" || dbt?.release!==catalog.financial)
    throw Error("Refresh to match the Maine job and financial release.");

  // Use the compiled SELECT, including its precise link and scope rules.
  // Fail closed if a new compilation changes the boundaries of the model.
  const replay = dbt.sql;
  function boundary(marker) {
    const i = replay.indexOf(marker);
    if (i<0 || i!==replay.lastIndexOf(marker)) throw Error("Review the changed Maine dbt SQL.");
    return i;
  }
  const fromCells = "warehouse.financial_cells";
  const testStart = "\nSELECT * FROM (\n";
  const modelEnd = boundary(testStart);
  const pairsEnd = boundary("), worksheet as (");
  const pairs = replay.slice(boundary("with summaries as ("),pairsEnd+1);
  const reports = replay.slice(boundary("where a.file_year"),pairsEnd).trimEnd();
  const lines = replay.slice(boundary("where c.col"),boundary("group by c.edition")).trimEnd();
  if (boundary(fromCells)>=modelEnd) throw Error("Review the changed Maine worksheet input.");
  const target = `edition = 'hcris-2022' AND report = '800403'
        AND worksheet = 'G3' AND line = '00100' AND col = '001'`;
  const repeat = `(
        -- Exercise only. Repeat one source row in the model.
        SELECT * FROM warehouse.financial_cells
        UNION ALL
        SELECT * FROM warehouse.financial_cells
        WHERE ${target}
    )`;
  const counts = `count(*) AS reports, count(DISTINCT report_id) AS unique_reports,
       count(revenue) AS reported, sum(revenue)::BIGINT AS revenue`;
  const links = `count(*) FILTER (WHERE decision = 'exact') AS exact_links,
       count(*) FILTER (WHERE decision = 'compare_only') AS compare_only`;
  const inputs = [
    `SELECT ${counts}
FROM warehouse.financial_reports AS a
${reports}`,
    `${pairs}
SELECT ${counts},
       ${links},
       count(*) FILTER (WHERE edition = 'hcris-2022') AS in_edition
FROM summaries`,
    `${pairs}, scoped_cells AS (
    SELECT c.*
    FROM warehouse.financial_cells AS c
    SEMI JOIN summaries AS s ON s.edition = c.edition AND s.statement_id = c.report
    ${lines}
), selected_cell AS (
    SELECT * FROM scoped_cells
    WHERE ${target}
)
SELECT (SELECT count(*) FROM scoped_cells) AS cells, member, source_row, amount
FROM selected_cell`
  ];

  function sql(mode) {
    if (!["baseline","duplicate","repair"].includes(mode)) throw Error("Unknown Maine run.");
    const duplicate = mode==="duplicate";
    const test = duplicate ? replay.replace(fromCells,repeat) : replay;
    const model = test.slice(0,test.indexOf(testStart));
    return [...inputs,
      `${model}
SELECT ${counts},
       ${links},
       max(g3_cells) FILTER (WHERE report_id = '800403') AS g3_cells,
       max(gross) FILTER (WHERE report_id = '800403') AS gross,
       max(deductions) FILTER (WHERE report_id = '800403') AS deductions,
       max(net) FILTER (WHERE report_id = '800403') AS net,
       max(revenue) FILTER (WHERE report_id = '800403') AS target_revenue
FROM maine_revenue`,
      test,
      `SELECT NOT EXISTS (
${test}
) AS passed`
    ];
  }

  let running = false, repairInputs = null;
  const canRepair = () => !running && repairInputs!==null;
  async function run(mode, progress=()=>{}) {
    if (running) throw Error("The Maine job is already running.");
    const tasks = sql(mode).map(sql=>({sql}));
    const repair = mode==="repair";
    if (repair && !canRepair()) throw Error("Repeat one worksheet cell before repairing this run.");
    const result = {mode,tasks,...(repair ? repairInputs : {})};
    const start = performance.now();
    running = true;
    repairInputs = null;
    function status(i, state) {
      tasks[i].status = state;
      progress(i,state);
    }
    function check(ok) {
      if (!ok) throw Error("Unexpected Maine results. Verify the financial release before continuing.");
    }
    function population(row) {
      check(row.reports===17 && row.unique_reports===17 && row.reported===17 &&
        row.revenue===6783996949);
    }
    function read(i, data) {
      const {fields,rows,more} = data;
      check(!more && (i===4 || rows.length===1));
      if (i===4) {
        check(fields.length===2 && fields[0]==="report_id" && fields[1]==="failure");
        result.exceptions = rows.map(([reportId,failure])=>({reportId,failure}));
        return;
      }
      const row = Object.fromEntries(fields.map((name,k)=>[name,rows[0][k]]));
      if (i===0) {
        population(row);
        result.reports = row.reports;
        result.revenue = row.revenue;
      } else if (i===1) {
        population(row);
        // Only after this check may the worker mount just the 2022 edition.
        check(row.in_edition===17 && row.exact_links===15 && row.compare_only===2);
        result.pairs = row.reports;
        result.exact = row.exact_links;
        result.compareOnly = row.compare_only;
      } else if (i===2) {
        check(row.cells===86 && row.member && row.source_row>0 && Number.isSafeInteger(row.amount));
        Object.assign(result,{cells:row.cells, member:row.member, sourceRow:row.source_row, amount:row.amount});
      } else if (i===3) {
        population(row);
        check(row.exact_links===result.exact && row.compare_only===result.compareOnly &&
          row.g3_cells===(mode==="duplicate" ? 4 : 3) && row.gross===result.amount &&
          row.gross-row.deductions===row.net && row.net===row.target_revenue);
        Object.assign(result,{g3Cells:row.g3_cells, gross:row.gross, deductions:row.deductions,
          net:row.net, targetRevenue:row.target_revenue});
      } else {
        // The worker serializes Boolean cells as strings. Never coerce "false".
        const passed = String(row.passed);
        check(passed===(result.exceptions.length ? "false" : "true"));
        if (mode==="duplicate")
          check(result.exceptions.length===1 && result.exceptions[0].reportId==="800403");
        result.status = passed==="false" ? "failed" : repair ? "partial" : "passed";
      }
    }
    try {
      let snapshot;
      for (const [i,task] of tasks.entries()) {
        if (repair && i<3) {
          task.ms = null;
          status(i,"reused");
          continue;
        }
        status(i,"running");
        const before = performance.now();
        try {
          read(i,await query(task.sql,i>=2));
        } catch (error) {
          status(i,"failed");
          throw error;
        }
        task.ms = Math.round(performance.now()-before);
        status(i,result.status==="failed" ? "failed" : "passed");
        if (i===2) {
          // Copy primitive values only. Never reuse model or test results.
          const {reports,revenue,pairs,exact,compareOnly,cells,member,sourceRow,amount} = result;
          snapshot = {reports,revenue,pairs,exact,compareOnly,cells,member,sourceRow,amount};
        }
      }
      if (mode==="duplicate" && result.status==="failed") repairInputs = snapshot;
      result.ms = Math.round(performance.now()-start);
      return result;
    } finally {
      running = false;
    }
  }
  return {sql,run,canRepair};
}
