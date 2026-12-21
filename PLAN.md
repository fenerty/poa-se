# Present on Admission: Standard Error

**A second opinion on U.S. healthcare data.**

Austin P. Fenerty · [Start here](site/explore.html) · [Case studies](site/library.html) · [Sources & checks](site/tracker.html)

## What should someone remember?

A published number can be accurate to the dollar and still answer the wrong question. Show a consequential decision, change one assumption, and give the reader the evidence needed to challenge the answer. A visitor should be able to finish one investigation without learning the history of the project.

| Reader | First question | What to try |
| --- | --- | --- |
| Hiring manager | How does Austin reason about a healthcare problem? | Switch the [Maine ranking](site/explore.html) to the state accounts. Test what the hospital means for the state margin. |
| Engineer or technical reviewer | Can I reproduce a result? | [Match all ten revenues](site/observatory.html#maineMatch), then [trace a wage discrepancy](site/observatory.html#lineage) through records, code and checks. |
| Clinical informatics leader | Are we measuring the right people? | [Compare contract labor with benefits](site/labor.html) or [check an identifier shared by two hospitals](site/relationships.html). |
| Actuary or medical economist | How much depends on the assumptions? | [Rebuild the Arizona estimate](site/retirement.html) or [test a state margin](site/dashboard.html) with the original and filtered populations. |

## How readers find the work

The header and phone menu share six destinations. The homepage leads with the work itself. Keep the full catalog one step away from the featured stories.

| Destination | What the visitor can do |
| --- | --- |
| [Start here](site/explore.html) | Compare the two Maine leaders, test an exclusion in the dashboard and explore Geisinger’s patient geography. |
| [Case studies](site/library.html) | Test four decisions. Verify a ranking in Maine, define Geisinger’s population, check a labor measure or model Arizona’s avoided payments. |
| [Engineering](site/observatory.html) | Follow any of 119 wage differences. Inspect source rows and code, compare four update rules and export a trace. |
| [National dashboard](site/dashboard.html) | Try the Maine example or compare states. Use the atlas, a profile, ownership history or tax filings for one hospital. |
| [Methods](site/guide.html) | Check definitions, scope, assumptions and uncertainty for a specific measure. |
| [Sources & checks](site/tracker.html) | Inspect the editions, records and checks that support the same result. |

A study should answer one question before offering more detail. Each onward link should explain why that record, control or next check helps answer it. Keep a clear way back. Label estimates and unresolved questions explicitly. Preserve old links when folding secondary analyses into expandable sections.

The [full index](site/library.html?topic=all) keeps all tools and analyses searchable. The [research archive](site/library.html?topic=archive) holds earlier studies and tentative leads. Four selected studies fit on the case page. When a stronger study takes a place, leave the previous one in the index. Proposed sources stay outside measured results.

## Current portfolio edition

The [homepage](site/explore.html) compares the ten-hospital ranking with two state accounts using research release `51c5c6b5bfba2f56`. A compact extract preserves 1,372 dashboard groups and the original and filtered totals. Geisinger uses origins release `bbd3bb2d51b6107c`. The [warehouse](docs/medicare.md) `abe1c2248db71041`, [provider relationships](docs/relationships.md) `2d1ddc8f2fa14366` and [wage reconciliation](docs/reconciliation.md) `66b6c3550ed70067` retain their analytical selections. The [portfolio build](pipeline/portfolio_inputs.py) verifies the new views against the source releases and checks implementation hashes. Methods and Sources & checks open with the same five worked examples.

The [source repository](https://github.com/fenerty/poa-se) contains the implementation and full test suite on `main`. The [hosted portfolio](https://apf.fyi/poa-se/) serves the selected assets from `gh-pages`. Compare the [published checksums](https://apf.fyi/poa-se/checksums.json) with the staged Pages copy to verify the deployment. Keep the collector templates inactive. [Release procedures](docs/runbook.md) · [Earlier work and decisions](docs/project-history.md)

## Next investigations

These are retained leads. No outreach or new collection is scheduled.

1. **Where did the wage entries go?** Preserve the [54-provider comparison](site/reconciliation.html#transition). Look for the first intervening archive or worksheet change history for the 26 missing entries. Compare UW’s physician allocation and related costs, Ochsner’s two equal entries and Tarzana’s $1 hourly result. Do not infer payment error from the differences.
2. **Does a new identifier change a result?** Compare the actual values behind 963 differing report IDs. Resolve the 36 competing tax-location links only where dated independent records support a match.
3. **What would overturn a headline?** Test county estimate uncertainty for Geisinger. Resolve Maine Medical Center’s $179.5 million difference and verify the denominator behind the published system share. For Connecticut, the supporting contribution schedules and contractor adjustments remain missing.
4. **Did the suspect input affect a published conclusion?** Prioritize reproducible studies and journalism with identifiable rows, editions and dates. A repeated data feed provides evidence of reuse. Seek a separate account to test accuracy. Stop if the conclusion depends on guessing identities or sample membership.

## Work kept off the front page

Keep modest shifts, accurate reproductions and failed hypotheses with the methods. Earlier leadership and clinical work remains searchable. Reopen the anonymized private equity analysis only with new identifying evidence. Broader funding, trial and corporate research stays parked until a specific claim needs it.

## Release discipline

Retain old editions and exact reporting periods. Keep reporting entities, provider identifiers, tax filers, systems and locations distinct. Check totals before and after joins. Test the local site, extracted package and staged Pages paths. Update the [guide](site/guide.html), [tracker](site/tracker.html) and [library](site/library.html) with each release.

Keep hosting under $10 a month and routine maintenance under one hour a month as design targets. Research time is separate. Measure the download and storage cost of new sources. Prefer small, on-demand extracts and preserve raw evidence in the build workspace.
