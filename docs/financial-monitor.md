# Monitoring the hospital worksheet archives

The [financial monitor](../pipeline/financial_monitor.py) checks the 14 CMS hospital ZIP URLs in the [worksheet lock](../config/worksheet.lock.json), covering FY2011–2024. It complements the [public CSV monitor](monitor.md). The worksheet check runs on demand. It does not discover new file years, publish a release or modify the existing scheduled workflow.

## Check the publisher

Run from the project root with Python 3.12. The two remote modes use the standard library.

```sh
python pipeline/financial_monitor.py
python pipeline/financial_monitor.py --full
```

The default sends HEAD requests to all pinned URLs and compares the reported length and Last-Modified value. A missing header or changed value prompts review. A server can replace a file without changing either header. For byte-level evidence, use `--full`. It streams SHA-256 checks in memory and retains no ZIP copies. At the reviewed edition sizes this transfers about 1.94 GB before transport overhead. Each response is limited to 512 MiB.

Both modes atomically replace only [the latest observation](../data/monitor/financial.json), including after a failed check. The observation records the lock hash, UTC timestamps, runtime, per-year status, bytes read from response bodies, hash matches and unresolved changes. Neither mode changes the lock or the selected financial release.

On December 20, 2026 at 04:06:30 UTC all 14 HEAD responses matched the pinned metadata in 1.236 seconds. The lengths summed to 1,936,086,999 bytes. The run read zero body bytes and verified zero hashes. This establishes a metadata comparison only.

## Compare a future financial extraction

Use the project's pinned DuckDB. Prepare the candidate separately using the [national statement schema](../pipeline/statements.py), keeping the selected project files intact. Supply a single file with all 14 years, including 2023 and 2024. This mode is offline and writes JSON to standard output only.

```sh
python pipeline/financial_monitor.py --against /path/to/candidate/reports.parquet
```

The command checks the active `data/raw/national/reports.parquet` against the [current projection pin](../config/revisions.lock.json). It uses the [exact-period comparison](revisions.md) with that active file on the earlier side and the candidate on the later side. It checks both file hashes again after the comparison.

- Pair only unique CCNs with identical fiscal start and end dates. Added and withdrawn rows describe coverage differences. Competing records are retained separately under `ambiguous_rows`. A changed report number can leave every financial amount unchanged.
- Annual rows use the candidate file year for pairs and the available file year for one-sided rows. The output covers all hospital types and periods. The comparison counts changes across eight G-3 dollar fields. Missing-value changes are tracked separately from unequal reported amounts, and a pair can have both. Changes in beds and status are distinct.
- For net patient revenue, service income and overall income, each signed sum is candidate less current, using populated pairs only. Absolute sums measure gross movement before cancellation. A missing amount contributes to neither sum. At most 25 changed pairs appear as examples, sorted by absolute service-income change.
- Patient-service margin requires positive net revenue and a balanced operating statement on each side. Loss-status changes include transitions between zero and a loss. Strict sign changes require a positive and a negative value. Overall-income flags use paired net income independently of margin eligibility.

An offline self-comparison paired all 86,216 reports, including 6,109 in FY2023 and 6,113 in FY2024. It found 82,632 comparable margins and zero revisions.

## Respond and verify

Exit 0 means the selected check found no differences. Exit 2 requests review, including any different candidate hash even if the selected financial fields agree. Exit 1 signals a failure such as an unavailable edition, interrupted download, missing year or invalid source key. Check coverage before interpreting changes. A flagged archive calls for source review and a separately staged extraction.

Run `python -B -m unittest discover -s tests -p test_financial_monitor.py -v` for the offline fixture tests. These cover same-size replacements, missing headers, outages, truncated responses, lock validation, ambiguous fiscal periods, changed IDs, incomplete values and loss classifications.
