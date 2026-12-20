# First local release

Release `8444ff6172dc2394` was verified December 19, 2026 Eastern time (December 20 UTC). This record applies to this edition only. See the [operations guide](runbook.md) for the checks.

- The CMS capture and a second publisher check agreed on 14 CSV hashes. The original files total 58,504,061 bytes. No clinical or nonprofit observations entered the model.
- 86,212 unique edition and report-number pairs produced 61,603 included reports. Exclusions were 19,738 other facility types, 797 outside the 50 states and DC, 2,889 nonstandard durations, 1,174 missing or nonpositive revenues and 11 incomplete income statements.
- Independent CSV parsing matched 1,456 national and state groups across short-term and critical access hospitals. All 5,824 counts matched. Both Parquet exports were compared in both directions against DuckDB.
- For FY 2024 short-term Pennsylvania reports, 64 of 128 had a patient-service loss and 41 had an overall net loss. The original Lancaster General report is data record 3,184 after the header, report ID 824149. Its July 1, 2024–June 30, 2025 figures include a $244,068,305 loss on patient services and $26,754,365 of positive overall net income. These are reported accounting figures, not a diagnosis of financial health.
- Ten unit tests passed. An isolated build reproduced all 14 browser shards. Replaying the same build left the active selection unchanged. A corrupted source and a failed SQL gate each blocked publication. Recovering a missing selector restored the exact bytes from the verified bundle.
- Offline Edge checks exercised both types, both measures, state selection, report search, exclusions, paging, edition details and proposal navigation at desktop and emulated phone widths. No external requests were needed. Live hosting and scheduled execution have not been tested.
