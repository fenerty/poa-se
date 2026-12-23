# Can a hospital report add up and still mislead?

Yes. On [slide 4](../site/financial.html#filing), Eastern Maine’s two identical inpatient amounts add up to the filed subtotal. Counting just one brings net patient revenue within $1 of the [state account](../docs/eastern-maine.md). The arithmetic passes either way. The separate account is the reason to question the inputs.

The [DuckDB model](models/maine_revenue.sql) keeps all 17 eligible Maine short-term hospital reports in CMS’s 2022 file. The [dbt data test](tests/maine_worksheet.sql) checks the population, total revenue, and Eastern Maine’s two G-2 entries. All 15 exact worksheet matches reconcile gross revenue minus deductions to G-3 net revenue and the summary. For the other two, the report numbers differ. Neither supplies worksheet values to the model.

## Reproduce the check

Use the local [financial warehouse](../docs/financial.md) with release `594e952b3ec457b4` under `data/financial/`. The portable review includes this code but omits the Parquet files. Verify the release first in the project environment with `python -B -m pipeline.financial --verify`. If the ID changes, review the model, expected values, and [release setting](dbt_project.yml) together.

Install [dbt Core with the DuckDB adapter](https://pypi.org/project/dbt-duckdb/) in a separate Python 3.12 environment. From the repository root in PowerShell, run the following commands.

```powershell
python -m venv .work/dbt-env
& .\.work\dbt-env\Scripts\python.exe -m pip install dbt-core==1.12.0 dbt-duckdb==1.12.0 duckdb==1.5.6
Set-Location dbt
& ..\.work\dbt-env\Scripts\dbt.exe build --profiles-dir . --target-path ../.work/dbt-target --log-path ../.work/dbt-logs
```

Expect one view and one [data test](https://docs.getdbt.com/docs/build/data-tests) to pass, with zero failing rows. The [profile](profiles.yml) uses an in-memory database, so run both in the same build. The test never edits a filing or selects a release.
