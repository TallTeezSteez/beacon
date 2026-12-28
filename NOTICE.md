# Where Beacon's checks come from

Beacon is its own code, but it stands on other people's open work.

| Project | License | What Beacon took |
|---|---|---|
| [OpenSEO](https://github.com/every-app/open-seo), (c) 2026 Ben Senescu | MIT | The core site-audit rules and their limits (`src/server/lib/audit/issues/`), ported to Python in `beacon/audit.py`. Its `canonical-conflict` rule (a header and the page naming different official addresses), in `beacon/extra.py`. The ideas behind `beacon/crawl.py`: a blocked site is reported as blocked, repeated refusals end the read, a partial read says so, and a page that needs scripts is flagged. From its audit skill: the split between crawlers that fetch pages for live answers and crawlers that only train models |
| [Lighthouse](https://github.com/GoogleChrome/lighthouse) | Apache-2.0 | The ideas behind the robots.txt syntax, llms.txt shape, generic link text and uncrawlable link checks |
| [SEOnaut](https://github.com/StJudeWasHere/seonaut) | MIT | The ideas behind snippet blockers, sitemap mixed signals, duplicate head tags, picture sizes and document basics |
| [ai-visibility-audit](https://github.com/Servia-Tech/ai-visibility-audit) | MIT | Which AI crawlers to let in, the bot user-agent test, question headings |
| [claude-seo](https://github.com/AgriciDaniel/claude-seo) | MIT | Structured-data hygiene, title and description match, the "changed by accident" guard |
| [crawlkit](https://github.com/WyattAu/crawlkit) | Apache-2.0 | Ideas only: a long page needs at least three section headings, and a long page should name its author. Which search-data items are worth checking beyond the basics (a local business's name, place, phone and hours; a product offer's price and currency; a star rating's score and count; an article's headline, author and date; a service's name and provider). Beacon's own checks, words and scoring; no code taken |
| Lee, A., *I Rank on Page 1 — What Gets Me Cited by AI?* (Zenodo, 2026) | CC BY 4.0 | The page-level predictors behind `beacon/aeo.py`: comparison structure, query-term coverage, subheading depth, statistical density, and a plain factual voice. No code or text taken |
| [Bing Webmaster Tools AI Performance](https://blogs.bing.com/webmaster/2026/2/Introducing-AI-Performance-in-Bing-Webmaster-Tools-Public-Preview/) | public documentation | The fields Beacon looks for when it reads an AI Performance export: cited pages, citations and grounding queries |
| Google Search Central documentation | | Required and recommended structured-data properties |
| [Surfer's 2026 AI citation studies](https://surferseo.com/blog/ai-citations-first-100-words/) | published research | The idea behind the first-100-words check: most AI quotes come from a page's opening, and pages that name and answer the topic there are quoted more. No code or text taken |
| [marketingskills](https://github.com/coreyhaines31/marketingskills) | MIT | The idea behind the business card in `beacon/market.py`: one "who we are and who it is for" file every helper reads first. No code or text taken; the playbooks are our own words |
| Screaming Frog SEO Spider, AlsoAsked-style question tools | closed products | Ideas only: comparing one check with the one before it, and drawing out questions from search suggestions. No code taken |

The full license text of ported code is kept in `licenses/`: `licenses/OpenSEO-LICENSE.txt`.

Nothing was copied from GPL-licensed projects. The optional `build-exe.cmd` uses [PyInstaller](https://pyinstaller.org)
(GPL with an exception that lets it pack programs under any license) at build time only; none of it is in this repo.
