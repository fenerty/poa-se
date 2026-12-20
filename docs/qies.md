# QIES hospital identity check

Use the [CMS Provider of Services QIES file](https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/provider-of-services-file-quality-improvement-and-evaluation-system) to check a proposed hospital name, certification number and location against a separate CMS source. The December 2, 2024 edition covers Q4 2024. CMS records the catalog modification on January 31, 2025. The [lock](../config/qies.lock.json) separates these dates from retrieval.

## Captured evidence

The pipeline uses the [edition-specific API](https://data.cms.gov/data-api/v1/dataset/8143cbc7-484f-438b-9dfa-2e81d5d6a1ed/data?filter%5BPRVDR_CTGRY_CD%5D=01&size=2) with category `01` and all subtypes, including rural emergency hospitals. It selects 12 fields and sorts by provider number. The [CMS record layout](https://data.cms.gov/sites/default/files/2023-07/0ca58d5d-7914-4532-b22d-41741d3e6151/P.QWB.POSQ.OTHER.LAYOUT.MAR23.pdf) describes the category, subtype, participation and termination fields.

Three exact API responses contain 5,000, 5,000 and 3,430 records. Each has its own URL, byte count, timestamp and SHA-256 digest. The JSONL bundle contains the same arrays, each followed by a single LF. The pipeline validates a strictly increasing series of 13,430 distinct provider numbers. The full publisher CSV includes other categories and is linked only for reference.

## As-of selection

| Status on December 2, 2024 | Records | Treatment |
|---|---:|---|
| Participation started, active code 00 and no termination date | 7,037 | Include |
| Participation started, termination dated after December 2 | 2 | Include until termination |
| Terminated on or before December 2 | 6,389 | Exclude |
| Participation starts December 6 | 1 | Exclude |
| Nonzero termination code without a date | 1 | Exclude as uncertain |

The output contains 7,039 rows. `source_record` counts from one across the ordered API responses before exclusions. For example, Lancaster General Hospital, CCN 390100, is record 9,393, the 4,393rd record in the second response. Missing address or ZIP values remain empty.

Certification numbers can cover several campuses. An address difference warrants investigation, especially when a provider lists a main location and a branch under one number. The file alone cannot establish ownership or prove that a filer controlled a provider for a full fiscal year. See the [manual alias review](alias-audit.md).

## Local replay

```sh
python pipeline/qies.py --fetch
python pipeline/qies.py --verify
python -m unittest discover -s tests -p test_qies.py
```

Fetch uses the exact URLs in the lock to restore missing pages. It rejects changed bytes. The default command builds the bundle and CSV from local pages. Verification reads the three responses, repeats the selection and checks both outputs without network access or writes.
