# Finding leadership announcements

The [newsroom](../site/news.html) is a review queue. The [leadership timeline](../site/events.html) has its own evidence and inclusion decisions. The discovery script has no path for writing events, assigning provider numbers or changing study outcomes.

## Local pilot

The selected inbox `fd80fc7ad398ab9d` was checked on December 20, 2026 at 13:29:07 UTC. The local run read 4,831,217 response bytes in 5.558 seconds. Twelve notices name eleven people. Four concern potential hospital roles, five concern the health system and three concern an insurance plan. The same person can appear in an interim appointment and a later permanent appointment. None of the twelve was automatically added to the timeline.

| Publisher directory | Dated paths, January 2024 through December 2026 | Leads | How the fields were obtained |
| --- | ---: | ---: | --- |
| [Geisinger](https://www.geisinger.org/sitemap.xml) | 419 | 5 | Manually read publisher pages, including the publication label and opening paragraph |
| [Henry Ford Health](https://www.henryford.com/sitemap.xml) | 185 | 7 | Parsed publication date, headline and opening paragraph from each announcement |

Two checks illustrate why a date needs a source. The [Henry Ford Jackson release](https://www.henryford.com/news/2026/07/jackson-president-news-release) carries May 26, 2026 in a July path. The [Geisinger medical officer announcement](https://www.geisinger.org/about-geisinger/news-and-media/news-releases/2025/01/23/17/39/geisinger-names-jason-w-mitchell-executive-vice-president-and-chief-medical-offic) was published January 23, 2025 and specifies March 24, 2025 for the role. A planned start still needs confirmation. The queue leaves dates blank when only words such as “today” or an incomplete calendar date are available.

The live repeat at 13:32:15 UTC returned zero added, changed or missing candidate URLs. All seven article response hashes differed. Names, roles, organizations, scopes, dates, signals, methods and sitemap modification fields remained stable. The comparison tracks these fields and preserves byte fingerprints separately. Changes elsewhere in an article can escape this comparison.

## Boundaries and provenance

* Each run reads two HTTPS sitemaps. It accepts only dated, same-publisher newsroom paths during the current UTC month and 35 preceding months. It strips queries, fragments and trailing slashes. The first 16 hexadecimal characters of the canonical URL’s SHA-256 identify a notice. A new URL for the same event needs manual deduplication.
* URL terms include executive titles, leadership, retirement, resignation and departure. Exclusions cover common awards and unrelated titles. A post with an opaque URL or a listing omitted by the publisher can be missed. A leadership mention may describe an association or a former position. The counts cannot establish turnover rates.
* At most eight Henry Ford pages are requested, two at a time. New and revised paths come first. Older parsed facts may carry forward with `cached` and their original capture timestamp. The runner declines redirects and stops on oversized responses. Each directory is capped at 6 MiB, 50,000 entries and 2,000 eligible paths. Each article is capped at 1 MiB. Captured byte counts exclude HTTP overhead.
* A direct Geisinger article request encountered an access challenge. The job uses its sitemap only. The five [manual readings](../config/news-notes.json) come from public publisher pages inspected through web search. They include URLs, locators and check dates. No article checksum exists for those readings. Future Geisinger leads start with URL evidence only and require another reading. A changed sitemap modification field warrants revisiting dated annotations.
* The [selected index](../data/monitor/news.json) retains normalized URL and modification pairs, structured leads and capture metadata. The [lock](../config/news.lock.json) pins it, the annotations and the [browser payload](../site/news-data.js). Offline verification replays the URL selection, checks annotations, hashes and rendered data. Original XML, HTML and article text are discarded. A later reader cannot reconstruct historical HTML from a hash.

## Run and review

Use Python 3.12 from the full project root. The first two commands work offline. The third makes public requests and writes only `data/monitor/news-candidate.json`.

```sh
python pipeline/news.py --verify
python -m unittest discover -s tests -p test_news.py -v
python pipeline/news.py --poll
```

1. Inspect candidate `changes`, `sources` and `leads`. A missing URL might have aged out of the window. A failed source, challenge page or parsing error requires investigation. Leave the selected inbox untouched and retry after recovery. Restore a damaged baseline from its last known good version before polling.
2. Check each changed publisher page. Record reviewed Geisinger facts in the annotations, with exact URL, reading date and locator, then poll again. Compare interim and permanent roles, legal entities, campuses, predecessors and announced versus actual dates. Where scope remains unresolved, keep a lead pending.
3. After reviewing the snapshot, run `python pipeline/news.py --select ID` with the candidate’s exact identifier. The selector rejects incomplete or stale candidates. It writes the index, browser data and lock. Verify again and keep the tracker and guide in sync. A separate evidence review is required to change the timeline.
4. The prepared [workflow](../workflows/news.yml) supports manual checks and Mondays at 09:43 UTC when a repository is hosted and enabled. It reads the selected baseline, runs the offline checks, polls and retains the candidate for 14 days. It cannot select an inbox, commit changes or publish. No hosted run or hosting cost has been verified.
