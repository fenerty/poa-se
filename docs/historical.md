# Historical CMS hospital directories

These two [CMS archive snapshots](https://data.cms.gov/provider-data/archived-data/hospitals) provide dated evidence for checking hospital names and addresses against CMS Certification Numbers (CCNs). The [lock](../config/historical.lock.json) records each ZIP, its exact `Hospital_General_Information.csv` member and the combined provider observations (full project, `data/raw/historical/providers.csv`).

| Snapshot and official ZIP | CCNs | Lancaster General, CCN 390100 |
| --- | ---: | ---: |
| [October 30, 2024](https://data.cms.gov/provider-data/sites/default/files/dataset-archives/theme/hospitals/hospitals_2024-10-30.zip) | 5,394 | CSV record 3,982 |
| [April 30, 2025](https://data.cms.gov/provider-data/sites/default/files/dataset-archives/theme/hospitals/hospitals_2025-04-30.zip) | 5,384 | CSV record 3,968 |

The [CMS index](https://data.cms.gov/provider-data/api/1/archive/aggregate/theme/hospitals/relative) supplies the snapshot date. The archive server’s later modification time and the UTC capture time are separate fields. Each CSV record number starts at one after the header. The pipeline trims outer whitespace, preserves leading zeros and keeps the original record order within each snapshot.

## Reading the evidence

The 10,778 observations cover 5,429 distinct CCNs. Of 5,349 appearing twice, 312 have at least one difference in the reported name, street, city, state or ZIP. Text differences can reflect formatting or corrections. A snapshot cannot date a move or prove who owned a facility.

For Lancaster General, both editions list 555 North Duke Street, Lancaster, PA 17602 during the July 2024–June 2025 fiscal year. Use the archive as corroboration when the snapshot falls within the reporting period. Check both fiscal dates against the cost report and preserve conflicting evidence for review. Two dated observations of one CCN still identify one reporting number. Never allocate a filer’s dollars across directory records.

## Rebuild and verify

Run from the project root with Python 3.12. The following checks work offline.

```sh
python pipeline/historical.py --verify
python -m unittest discover -s tests -p test_historical.py -v
```

Run `python pipeline/historical.py` to reconstruct missing CSVs from retained ZIPs. With network access, `python pipeline/historical.py --fetch` also restores missing archives. The loader validates sizes, SHA-256 hashes, column names, location fields, CCN uniqueness within each edition and expected totals. It leaves existing files intact on mismatch. Restore the known-good bytes from backup if a download changes. A later snapshot requires its own dated input and review.
