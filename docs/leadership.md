# Evidence for shared leadership

**189 of 563 comparable filings** have a CEO role whose normalized name, positive compensation total and five compensation components recur on another qualifying employer’s return. This is evidence of shared compensation reporting. A system executive can appear on several returns without managing each hospital directly.

The [study plan](study-plan.md) uses these matches as a proxy for shared leadership. The screen operates before selecting hospitals for the outcome models. Its denominator covers the full set of qualifying tax-year 2024 filings. A filing can therefore have a peer outside the hospital analysis.

## Four ways to count a repeat

| Evidence required across distinct employer IDs | Filings with a peer | Recurring groups |
| --- | ---: | ---: |
| Same normalized name | 199 | 54 |
| Also the same positive total | 194 | 53 |
| Also the same five components across payers | 189 | 51 |
| Also the same five components separately for each payer line | 162 | 41 |

Rows use successively narrower rules. Do not add the counts. Each observation represents a return. Each recurring group contains at least two distinct employer identification numbers (EINs). Neither count estimates the number of people.

A return can report compensation from its own organization on one line and compensation from related organizations on another. The same payment can move between those lines when a different organization files. Comparing the five combined components allows that allocation to vary. The last row tests a stricter definition. Identical totals alone can hide different combinations of base pay and bonuses.

## How a filing qualifies

1. Start with the [Schedule H and CEO compensation screen](pay.md). Require one comparable filing per employer and fiscal period. If there are competing versions, retain only a sole qualifying amendment. Ten of the 563 selected returns were amendments. The 563 returns had 563 distinct EINs.
2. The [derivation](../pipeline/leadership.py) verifies the [pay lock](../config/pay.lock.json), cross-checks the filing ID, EIN and period against Schedule H, and rereads the selected Part VII and Schedule J rows. It requires the same unambiguous current-officer CEO role and exact dollar reconciliation. A return without this evidence is outside the denominator.
3. Compare calendar 2024 compensation across returns. Normalize names using Unicode NFKC, case folding and collapsed whitespace. Keep punctuation, initials and suffixes. Spelling differences can separate one person, and identical normalized names can describe different people.
4. Require an identical positive total, then compare each [Schedule J Part II](https://www.irs.gov/instructions/i990sj) component in whole dollars. Add lines (i) and (ii) separately for base pay, incentives, other reportable compensation, deferred compensation and nontaxable benefits. The stricter check compares all ten original component amounts. Prior-year disclosures in column F never add to the total.
5. For the study contrast use positive totals only. A repeated name without matching components is unresolved. The reference group consists of names seen once among the qualifying filings. Missing roles, explicit zero totals and ambiguous repeats do not enter this contrast. A single observation cannot establish independent leadership.

## Independent system evidence

Use only accepted hospital links with the same fiscal dates. Check each matched CCN against the [pinned 2023 system extract](../config/systems.lock.json) and collect distinct system IDs per filing. The source is a third-party projection of the [AHRQ Compendium](https://www.ahrq.gov/chsp/data-resources/compendium-2023.html). The original publisher bytes were unavailable for direct comparison. The edition predates compensation year 2024 and describes affiliation, which can include joint management. It cannot establish current control.

Of the 563 filings, 223 have one observed system ID and 340 lack a mapped ID. Among the 194 filings meeting the name-and-positive-total screen, 97 have one observed system ID. In 85 cases, a peer with a different EIN has the same sole observed system. Nine have a peer with a different observed system. Seven satisfy both conditions because a repeat group can include several employers. A conflicting system is a reason for review, and missing evidence remains unknown. These system checks are independent of the five-component rule.

## Reading the study output

The study contains a `by_filing` entry for each selected filing ID. An absent entry means insufficient qualifying evidence.

| Output | Meaning |
| --- | --- |
| `repeat`, `shared`, `components`, `same_split` | The four rows of the repeat table, in order. The model’s primary leadership definition uses `components`. |
| `name_cluster`, `pay_cluster`, `component_cluster`, `split_cluster` | Ordinal labels assigned after sorting groups by their member filing IDs. Singletons also get labels. Labels are local to the release. |
| `*_eins` | Count of distinct employers in the corresponding group, including the filing itself. |
| `system_count`, `system_id` | Number of observed systems and the identifier if exactly one is present. |
| `system`, `system_conflict` | A same-name and positive-total peer has the same or a different sole system ID, respectively. |
| `amended` | The accepted return identifies itself as an amendment. |

Only the public filing IDs, within-release group labels, affiliation IDs, counts and flags are returned. The derivation keeps individual names in memory and exports no personal names or hashes of names. Linked public filing IDs can still lead to the original return. No inference of anonymity for the underlying public records is intended.

Run `python -m unittest discover -s tests -p test_leadership.py` with the project’s DuckDB dependency. Synthetic cases cover ambiguous revisions, reused EINs, payer reallocations, component differences, zero totals and missing system evidence. The local integration check verifies the counts against the pinned mission when the source files are present.
