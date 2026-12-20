# FY2025 hospital reporting periods

The [CMS FY2025 HCRIS archive](https://www.cms.gov/data-research/statistics-trends-and-reports/cost-reports/cost-reports-fiscal-year/hospital-2010-fy-2025-1) can corroborate a provider’s identity and reporting dates when a Schedule H period starts after September 30, 2024. The [pinned edition](../config/provisional.lock.json) reflects CMS records through September 30, 2026, [released October 6](https://www.cms.gov/data-research/statistics-trends-and-reports/cost-reports). Coverage is provisional. A missing match cannot establish a closure or a failure to file.

CMS groups these reports by the [fiscal start date](https://resdac.org/articles/creation-fiscal-year-cost-report-files). This edition has **3,805 reports for 3,771 distinct CCNs** starting between October 1, 2024 and September 30, 2025. Of those reports, 3,556 cover 365 or 366 days. The filing statuses are 3,374 as submitted, 252 settled without audit, 178 amended and one reopened. CMS can [replace a filing with a higher-status report](https://www.cms.gov/data-research/statistics-trends-and-reports/cost-reports/hospital-2552-2010-form).

## Evidence trail

The extract (full project, `data/raw/provisional/reports.csv`) contains one row per report. The full [original ZIP](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2025.ZIP) is retained for reproducibility. The [loader](../pipeline/provisional.py) reads only the header and alphanumeric tables. The numeric table remains compressed. No FY2025 financial figures enter this extract.

- The [CMS layout](https://www.cms.gov/files/zip/hospital2010-documentation.zip) identifies RPT columns 1, 3, 5, 6 and 7 as the report number, CCN, status and two period dates. `record` is the one-based RPT row.
- The same report number links to ALPHA worksheet `S200001`. The [S-2 Part I specifications](https://www.cms.gov/files/document/r25p240i.pdf#page=498) place the street on line 1, column 1 and city, state and ZIP on line 2, columns 1–3. Hospital name and CCN come from line 3, columns 1–2. Other component rows stay separate.
- Each `*_record` identifies the one-based ALPHA row for that field. Both tables are headerless. All 3,805 S-2 CCNs agree with RPT. Line 20 dates agree where present. For 49 reports both line 20 dates are absent, so RPT supplies the dates and both ALPHA date locators stay blank.

Retain leading zeros and the original ZIP field. Require matching fiscal start and end dates before using a report to support a dated link. An exact period alone cannot establish that one filing describes one provider.

## Verify and recover

From the project root, run these offline checks with Python 3.12.

```sh
python pipeline/provisional.py --verify
python -m unittest discover -s tests -p test_provisional.py -v
```

Run `python pipeline/provisional.py` to regenerate a missing extract from the retained ZIP. Use `--fetch` to recover a missing archive if CMS still serves the locked bytes. The loader checks SHA-256 and size for the archive, both input members and the output. It rejects duplicate keys, conflicting identifiers, inconsistent dates and partial date pairs. If the live CMS URL has changed, recover the original from backup or review a new vintage separately.
