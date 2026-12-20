# Monitor the CMS hospital files

Run `python pipeline/monitor.py` from the project root with Python 3.12 and network access. The monitor needs only the standard library and [pinned lock](../config/cms.lock.json). A check compares the [public catalog](https://data.cms.gov/data.json) with the lock, then reads the original CSVs for the configured years into memory. It checks each edition’s distribution ID, URL, modification date, byte count, checksum, columns, encoding and row count.

The only outputs are the [latest comparison](../data/monitor/latest.json) and its [browser copy](../site/monitor.js). Each run replaces these observations, including after failures. Repeating a check preserves the lock, source cache, warehouse and selected release. Changes elsewhere in the CMS catalog do not trigger a review.

| Exit | Status | Response |
| --- | --- | --- |
| 0 | unchanged | The listed years and downloads match the pinned inputs. |
| 2 | review | Inspect new years and changed fields. A newly listed year stays outside the comparison until its contract is reviewed. For a revised file, follow the [refresh and recovery procedure](runbook.md). |
| 1 | failed | Inspect the affected stage and years. Retry a temporary outage. Investigate a missing edition, duplicate entry, changed schema or incomplete download before proceeding. |

A failed run can contain partial evidence. Confirm the status and checked count together. Rebuilds and release selection require separate commands. Never promote a comparison report as a lock.

## Local evidence

On December 20, 2026 at 00:53:58 UTC the live check matched all 14 pinned editions in 3.766 seconds. The successful response bodies totaled 76,950,388 bytes, including 18,446,327 for the catalog and 58,504,061 for the CSVs. This count excludes HTTP overhead, failed attempts and partial transfers. Runtime includes storage inventory, downloads and comparison, ending before report serialization.

The local inventory counted 58,504,061 bytes of raw CMS CSVs, 16,424,873 bytes under `data/releases` and 13,230,839 under `site/data`. These are file lengths across the snapshots present on that machine. They exclude site code, the runtime and temporary working space. The check measured neither a hosting bill nor manual upkeep. Both fields remain null.

SHA-256 checks before and after the run matched for the lock (`1ee9236bf3e8…`) and selected browser release (`caf4a64d9d39…`). The browser copy agreed with the JSON and all 14 downloaded hashes matched the retained CSVs.

## Offline failure drill

Run `python -m unittest discover -s tests -p test_monitor.py -v`. Seven tests passed locally. The fixtures simulate a newly listed year, a revision of identical byte length, metadata changes, a missing year, a schema change, a timeout and a catalog outage. They also check replay, unrelated catalog edits and a clean checkout. The tests compare file contents and modification times before and after each run. Only the two observation files may change.

## Future scheduling

The [workflow](../workflows/monitor.yml) is ready for manual runs and a monthly check on day seven at 09:17 UTC once enabled in a hosted repository. It was checked locally for YAML structure, triggers, read-only permissions and pinned action versions. No hosted execution has been verified.

The runner checks out the configuration, pipeline and tests. Its storage inventory reflects this limited checkout. It runs the offline drill, compares the live files and retains the comparison artifact for 14 days. Review and failed statuses produce a nonzero job result. The workflow does not commit changes, deploy a site, contact a recipient or update the public tracker.
