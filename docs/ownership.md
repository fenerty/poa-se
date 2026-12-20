# Hospital ownership transactions

The [CMS Hospital Change of Ownership catalog](https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/hospital-change-of-ownership) listed Q3 2026 as its latest edition when checked on December 20, 2026 UTC. The [hospital organization CSV](https://data.cms.gov/sites/default/files/2026-10/f94c78c7-c3b0-4935-bc54-a1f4126703c0/Hospital_CHOW_2026.09.29.csv) bears September 29 in its filename. The catalog modification date is October 19. The [source lock](../config/ownership.lock.json) records these separately from retrieval and the dates of the transactions.

## Reading the events

The file contains 779 records involving 891 distinct CCNs, effective January 1, 2016 through June 1, 2026. These are the minimum and maximum observed dates. The [CMS guidance](https://data.cms.gov/sites/default/files/2026-07/Hospital_CHOW_Data_Guidance.pdf) and [data dictionary](https://data.cms.gov/sites/default/files/2026-07/Hospital_CHOW_Data_Dictionary.pdf) explain three transaction codes.

| CMS code | Usual provider-number treatment | Rows | Same CCN on both sides |
|---|---|---:|---:|
| CH · Change of ownership | The provider number generally transfers to the buyer. | 663 | 648 |
| AM · Acquisition or merger | The purchaser’s number generally survives. | 116 | 2 |
| CO · Consolidation | The combined entity receives a new number. | 0 | 0 |

Keep the reported type even when the two CCNs behave differently from the typical case. Preserve both parties’ identifiers as text, including leading zeros and suffixes. The associate ID identifies a PECOS provider, while the enrollment ID identifies an enrollment. One seller NPI is blank. CMS presents at most one NPI per party in this file. Separate owner rosters and additional NPI files are outside this extract.

The output preserves one row per original transaction with both roles. `source_record` starts at one after the CSV header. When a CCN appears on both sides, count that source record once for that provider. Preserve separate records sharing a date and buyer. For example, buyer 360112 has four records effective March 1, 2022.

## Scope and limits

Providers report these changes through Medicare enrollment. CMS restricts the extract to qualifying approved enrollments and excludes certain incomplete or unreliable records. The file does not supply complete historical ownership intervals. A missing event leaves continuity unverified. In particular, CCN 430091 is absent despite the [separate acquisition evidence](alias-audit.md) for Black Hills.

An effective date within a financial period flags a possible change in reporting scope. The filing alone cannot allocate dollars between organizations or establish the cause of any financial change.

## Local replay

```sh
python pipeline/ownership.py --fetch
python pipeline/ownership.py --verify
python -m unittest discover -s tests -p test_ownership.py
```

Fetch restores a missing pinned source. Without flags, the pipeline reconstructs the UTF-8 CSV from local Windows-1252 bytes. Verification checks both hashes and reconciles event counts offline without writing. The acquisition code accepts only the pinned hospital transaction URL and expected organization fields.
