# Does a shared NPI mean two hospital reports are duplicates?

Austin P. Fenerty · Present on Admission: Standard Error · December 20, 2026

[Compare the locations](../site/relationships.html) · [Find a provider](../site/relationships.html#search) · [Wage exceptions](../site/relationships.html#periods) · [Source receipts](../site/tracker.html#relationships) · [SQL](../warehouse/relationships.sql) · [Tests](../tests/test_relationships.py)

**One Sanford identifier leads to hospitals in two states.** The 2024 Medicare enrollment file gives both the legal name Sanford Health Network and associate ID 6800707100. NPI 1780781054 is primary for Canby in Minnesota and additional for Canton-Inwood in South Dakota. Treating this identifier as a unique hospital key would erase a reporting boundary.

| Evidence | Canby | Canton-Inwood |
| --- | --- | --- |
| Medicare CCN | 241347 | 431333 |
| Calendar 2023 cost report, October 2026 edition | 829462 | 820899 |
| December 2024 enrollment record | 2,007 | 4,729 plus additional NPI record 1,742 |
| Primary NPI | 1780781054 | 1740244540 |
| December 2024 QIES directory record | 6,146 | 10,202 |
| November 2026 Care Compare record | 2,577 | 4,331 |
| 2023 Schedule H Part V listing record | 1,650 | 1,658 |
| State license listed on the return | MN 371019 | SD 51569 |

The [2023 facility listing file](https://nccs-efile.s3.us-east-1.amazonaws.com/public/efile_v3_1/SH-P05-T01-HOSPITAL-FACILITY-2023.CSV) puts these sites on group return OID-202443189349301504. Even the subordinate EIN is the same, 460388596. NPPES organization record 1,150,703 and other-name record 153,358 point to Canby. That practice location cannot substitute for Canton’s address. Both hospitals keep their own Medicare reports. Whether their accounts contain overlapping costs would require financial evidence.

## How the identifiers were tested

The [first warehouse release](medicare.md) identified 542 reports linked to an NPI used under more than one enrollment CCN. Restrict the other end of the link to a CCN present in the October FY2023 archive. That leaves 16 reports, 11 distinct shared NPIs, nine unordered pairs and seven connected groups. Count each NPI once per pair even when the registry supplies multiple names.

The two providers in every pair share a legal name, an organization associate ID and fiscal dates. All nine pairs have distinct primary NPIs, enrollment IDs and street addresses. The two CMS directories agree on the normalized location of each of these 16 records. Seven shared NPIs appear as primary on one side and additional on the other. The other four are additional on both sides. These results are specific to this archive population. Primary identifiers can repeat in the wider enrollment file.

| CCN pair | Shared NPI | Separate 2023 Schedule H rows on one return |
| --- | --- | --- |
| 241347 / 431333 | 1780781054 | 1650, 1658 |
| 241381 / 244018 | 1790842466 | 1643, 1661 |
| 334001 / 334012 | 1013071281, 1023172921 | No reviewed match |
| 334001 / 334043 | 1164589602 | No reviewed match |
| 334001 / 334065 | 1073670519 | No reviewed match |
| 360144 / 360230 | 1902858152 | 3476, 3464 |
| 390036 / 390037 | 1528101458 | 617, 618 |
| 460001 / 460023 | 1114025491 | 3670, 3674 |
| 520019 / 521313 | 1558912469, 1699068692 | 1346, 1347 |

- [Same city and ZIP](../site/relationships.html?npi=1790842466#pairs). At Thief River Falls the directories list different streets. The registry gives a third address. Eight of the 11 shared NPIs have a normalized registry address matching one of the two directory entries. A missing or conflicting address supplies no preferred provider.
- [Two clinic names](../site/relationships.html?npi=1699068692#pairs). Aspirus Crandon Clinic and Aspirus Tomahawk Clinic appear in NPPES other-name records 391,031 and 625,827. The corresponding hospital filings retain distinct licensed locations.
- [A different counterparty](../site/relationships.html?ccn=390037#search). Heritage Valley Sewickley’s July 1, 2023 ownership transaction at record 45 involves 390157. Its shared NPI links to Beaver, 390036. Following the NPI alone would select the wrong counterparty.
- [Conflicting addresses](../site/relationships.html?ccn=360144#search). For South Pointe, the same-period CMS summary at row 2,445 lists 4110 Warrensville Center Road. QIES and the tax listing show 20000 Harvard Road. PECOS uses Harvard Avenue. The view retains the disagreement.

## Reconcile the full population

The [source reader](../pipeline/provider_sources.py) treats CCNs, enrollment IDs, NPIs, associate IDs, system IDs and EINs as separate text fields. The [provider table](../pipeline/relationships.py) retains 6,109 reports across 6,046 CCNs. Joining it back on edition, report, CCN and both fiscal dates preserves $113,427,666,637 on S-3 Part III line 5 and $567,310,953,997 on line 6. Line 6 already includes line 5. Never sum the two.

- All 6,109 reports have exact provider-period counterparts in the separate FY2023 CMS summary. **963 have a different report ID.** No amounts are imported from that summary. Of the matched enrollment records, 236 groups have the same associate ID and dates across distinct CCNs, covering 873 reports.
- [PECOS and NPPES](npi.md) yield 9,283 enrollment records, 11,837 primary and additional links and 24,385 distinct source-name observations after removing repetition across enrollments. NPPES is a December 2026 snapshot. Its names and practice addresses cannot establish a historical owner. The build verifies the locked archive and retained subsets and independently reconstructs the name bridge from those subsets.
- [QIES](qies.md) on December 2, 2024 covers 5,963 reports. November 2026 Care Compare covers 5,158. These records describe directory locations. The [ownership](ownership.md) table keeps both roles on each transaction. The profile limits events to the report period and the interval through December 5, 2024. A CCN can persist across a change of ownership.
- The 2023 AHRQ system linkage comes from a pinned HospitalRanker mirror. Its row numbers include the header. Other enrollment, directory, registry and tax record numbers start at one after the header. An empty system link cannot establish independent operation. A system affiliation does not prove consolidated reporting.
- The tax candidate rule requires both fiscal dates and the same normalized numbered street, city, state and five-digit ZIP as QIES. Preserve the original text. Normalize directional and street abbreviations, SAINT, HEIGHTS and LA BREE and ignore a trailing numeric suite for candidate discovery. Do not accept mailbox-only addresses. Schedule H lacks CCNs. Of 3,778 facility listings, 1,803 generate 1,821 candidate links to 1,740 reports. There are 36 links where a listing has multiple possible reports. Only the [12 reviewed links](../config/provider-reviews.json) carry a reviewed location designation. All 1,809 others remain candidates. No tax financials are allocated to a facility.

## What happened to the two missing wage matches?

Use the corrected FY2027 S-3 file for the roster. The first comparison requires a unique CCN, start and end in the October FY2023 archive. For the two unmatched wage rows only, look up those same keys in the [April 2025 capture](../config/connecticut.lock.json). Require agreement with preliminary wage lines, report creation date and contractor ID. Retain the actual edition of every match. [The replay](../pipeline/provider_wage.py) also checks the provider file and raw QIES records, including terminated providers omitted from the active directory.

| Cost report used for the comparison | Exact filing periods | Both amounts agree with corrected S-3 | One or both differ |
| --- | ---: | ---: | ---: |
| October 2026 edition | 3,005 | 2,887 | 118 |
| April 2025 edition for exceptions | 2 | 1 | 1 |
| Total numeric wage rows | 3,007 | 2,888 | 119 |

This links provider-period records. It cannot establish that CMS used exactly the same filing version for each calculation. The 27 separate alphanumeric wage identifiers remain outside the denominator. The [independent test](../tests/test_relationships.py) checks each corrected row and both amounts in cents. Across the 3,007 records, line 5 totals $110,592,217,391.00 and line 6 totals $550,162,456,596.52.

**Alvarado Hospital Medical Center, 050757.** Earlier report 777305 covers calendar 2023. October report 841575 ends December 10 after 344 days. Both have $8,754,168 and $62,619,209. The December 11 termination matches QIES record 1,345 and the provider-specific file. Change-of-ownership record 47 names the buyer as 050025. Neither the identical amounts nor the transaction lets us substitute a different reporting period or provider.

**Delaware County Memorial Hospital, 390081.** The earlier archive contains calendar 2023 report 777766 at RPT row 2,829. Its last period in the later archives ends November 6, 2022. The provider file and QIES record 9,376 agree on November 7, 2022 termination. The date falls in federal FY2023, before the calendar period on the wage record. [CMS discusses previously terminated hospitals in its final rule, 91 FR 49791](https://www.govinfo.gov/content/pkg/FR-2026-08-04/html/2026-15833.htm). A termination alone cannot establish improper inclusion.

The preliminary wage release matches $646,111 on line 5 and $8,541,505 on line 6. January adds $381,618.52 and 13,681.02 hours on the dietary contract line. The change carries through the proposed, April, final and corrected files. The archived numeric extract skips line 35 between rows 9,065,482 and 9,065,483. The preliminary wage file explicitly reports zero. Retain that distinction. The later line 6 total of $8,923,123.52 includes the change. Public records here do not identify who authorized it, why the calendar 2023 report disappeared or any payment error.

Both providers appear in the corrected occupationally adjusted area listings. In each area, displayed provider amounts sum to one cent above the displayed area amount and hours reconcile. These are rounded public inputs. No reimbursement effect is inferred.

## Reproduce

Local release `2d1ddc8f2fa14366` is a separate set of 13 Parquet tables attached to Medicare release `abe1c2248db71041`. It reuses 21 source files. Its tables occupy 2,828,413 bytes. The two generated site assets occupy 3,973,305 bytes. Only the provider view loads the 3,935,339-byte search file. [The tracker](../site/tracker.html#relationships) shows each source edition and checksum. This release does not activate a collector or change any earlier analytical totals.

```sh
python -B -m pipeline.relationships --verify
python -B -m unittest tests.test_relationships tests.test_provider_wage
```

In a full working copy with verified sources and the parent warehouse selected, use `--build` for a new release. The [Phase 2 runbook](runbook.md#patient-origins-and-downstream-use) covers delivery. The browser projection preserves candidate labels and source rows. The portable package omits the original inputs and warehouse tables.

```python
import duckdb
from pipeline import relationships

with duckdb.connect() as db:
    key, manifest = relationships.attach(db, "2d1ddc8f2fa14366")
    print(db.sql("SELECT a,b,npi,match FROM shared_identifiers ORDER BY a,b,npi"))
    print(db.sql("""
        SELECT ccn,edition,report,puf_row,benefit_delta_cents,wage_delta_cents
        FROM wage_lineage
        WHERE benefit_delta_cents<>0 OR wage_delta_cents<>0
        ORDER BY abs(wage_delta_cents) DESC,ccn
    """))
```
