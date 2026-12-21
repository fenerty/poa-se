# What did the AI brief count as contract labor?

**Present on Admission: Standard Error** · Austin P. Fenerty · Local research note · December 20, 2026

**A separate lead from the [AtlantiCare bed check](atlanticare/beds.md).** While matching the financial history in [Hospital Prism’s City Campus profile](https://hospitalprism.com/hospitals/atlanticare-regional-medical-center-atlantic-city-campus-nj), I found a different field worth checking. Its embedded 2021 record gives $104,524,341 for `total_contract_labor`. That matches core wage-related costs exactly. The Medicare line for direct patient care contract labor across the complex has $13,170,502. See [FY2021](https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2021.ZIP) report 820980, NMRC rows 16,342,562–563.

The [publisher’s dictionary](https://hospitalprism.com/data#hcris) says its total contract labor comes from S-3 Part IV. [CMS §4005.5](https://www.cms.gov/files/document/r17p240i.pdf#page=93) identifies Part IV line 24 as core wage-related costs, a benefits measure. Part V line 1 column 1 aggregates direct patient care contract labor. The field definitions are different. [Later instructions](https://www.cms.gov/files/document/r23p240i.pdf#page=102) retain that distinction.

## Why this matters for Geisinger

The [Geisinger strategic summary](https://hospitalprism.com/systems/geisinger-health-part-of-risant-health/intel) describes contract labor as $237 million for FY2022 and $298 million for FY2024. It connects that comparison to workforce stability. For all 14 nonmissing hospital-period values in the corresponding profiles, the dollar amount matches Part IV line 24 column 1 exactly. The sums round to the two amounts in the brief.

| Years ended June 30 | 2022 | 2024 |
| --- | ---: | ---: |
| Profile field and Part IV line 24 | $236,900,499 (7 of 8) | $298,324,203 (7 of 9) |
| Part V line 1 column 1 | $163,447,798 (7 of 8) | $39,184,866 (6 of 9) |
| Same six full-year providers, Part IV | $234,946,061 | $293,031,840 |
| Same six full-year providers, Part V | $163,358,564 | $39,184,866 |

The increase becomes a decrease with the same six reporters and the CMS contract labor definition. Keep missing observations distinct from zeros. These figures do not cover all contractors, establish staffing conditions or measure an effect of hiring. A public source mapping and exact dollar matches are strong evidence of a field mix-up. The internal calculation that produced the brief remains unavailable.

[Report IDs, provider numbers, financial profile URLs and physical NMRC rows](labor-check.json) · [Independent replay](labor_check.py) · [Original profile inventory](sources.json) · [Prism dictionary and CMS instructions](atlanticare/bed-sources.json)

Run `python -B notebooks/geisinger-network/labor_check.py` in the full project. The check reads the locked [CMS editions](../../config/worksheet.lock.json) for the dates of the individual reports. The report year in a profile can differ from the file year. The checked records remain a local follow-up, outside the site releases.
