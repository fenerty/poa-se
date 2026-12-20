# Hospital names and provider numbers

[CMS Hospital Enrollments](https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/hospital-enrollments) identifies the legal and trade names associated with a Medicare enrollment. The December 5, 2024 enrollment and additional NPI files contain 9,283 primary links and 2,554 additional links. Both use the enrollment ID. Of 11,232 distinct NPIs, 566 occur under more than one CCN. Keep CCNs as text, including suffixes and leading zeros.

The [December 14, 2026 NPPES V2 archive](https://download.cms.gov/nppes/NPI_Files.html) has 9,953,620 main rows and 869,978 other names. Filtering to the PECOS identifiers retains 11,163 Type 2 organizations and 69 deactivated identifiers. We use only active organizations for NPPES name evidence. We retain all 13,291 relevant other-name rows in the extract, including repeated names with different dates. [CMS codes](https://www.cms.gov/Regulations-and-Guidance/Administrative-Simplification/NationalProvIdentStand/Downloads/NPI_Module4_Data_Dissemination.pdf) distinguish trade names (3), former legal names (4) and other names (5).

## Reading the bridge

Each of 46,307 rows in `data/raw/npi/providers.csv` represents one source name for one enrollment–NPI link. That count cannot be used to count hospitals. The bridge itself promotes no matches.

* `source_record` counts data records starting at one, excluding the header. PECOS names point to the enrollment CSV. NPPES legal names point to the main NPI file. Other NPPES names point to the other-name file.
* `enrollment_record`, `additional_record` and `npi_record` trace the enrollment, additional NPI where applicable, and underlying main registry row. `shared_ccns` counts all distinct CCNs for the NPI across the two PECOS inputs.
* `as_of` uses the PECOS filename date or the NPPES release date. `enumerated`, `updated` and `name_created` describe the registry entry and other-name record. These dates cannot by themselves establish a past address, ownership or uninterrupted use of a trade name.
* PECOS names and addresses describe the enrollment and repeat across its NPIs. NPPES supplies each organization's primary practice location. Lancaster General Hospital, CCN 390100, illustrates the distinction. Primary NPI 1104875103 reports Lancaster. Additional NPI 1245571942 reports Parkesburg Outpatient Center at another address.

## Restore and verify

Run from the project root with Python 3.12. [The lock](../config/npi.lock.json) pins three downloads, two projected subsets and the bridge. Keep the national archive local. The ZIP alone is 1,137,535,408 bytes. Its contents stream through memory without unpacking an 11.85 GB CSV to disk.

```sh
python pipeline/npi.py --fetch
python pipeline/npi.py --verify
python pipeline/npi.py --replay
python -m unittest discover -s tests -p test_npi.py
```

Fetch restores missing files from pinned URLs and verifies their bytes. If CMS retires an edition, restore the matching local ZIP from backup. Verification checks all file hashes and reconstructs the bridge from the small subsets. Replay also streams both original CSV members and verifies the subsets from scratch. The subsets have no header. Their ordered columns and record counts are in the lock. The parser checks each row begins with a quoted ten-digit identifier and stops if the one-record-per-line layout changes.
