# Beacon research, November 2026

**Read this first, in plain words.** I looked at what the paid SEO and "AI visibility" tools sell, what the free
and open-source tools do, and at the published research on what actually gets a page quoted by ChatGPT, Perplexity,
Copilot and Google's AI answers. Then I built the parts that fit Beacon's rules: free, local, no account, real data
only, and nothing private leaves the PC.

The short version:

1. **The paid tools mostly sell prompt tracking.** They ask an AI engine a list of questions every day and record
   whether your brand is named or cited. That is useful, but every route to it needs a paid key, and two tools
   disagree on the same day because an AI answer changes from run to run.
2. **The research says page shape matters more than most people think.** A 2026 study that controlled for Google
   position found the page-level things that predicted AI citation were: a comparison structure, covering the words
   people ask with, real subheadings, concrete numbers, and a plain factual voice instead of a personal blog voice.
   Beacon can measure every one of those locally, for free.
3. **Bing now gives away real citation data.** Bing Webmaster Tools' AI Performance report (public preview, February
   2026) shows which of your pages Copilot and Bing's AI answers cited, the grounding queries, and the trend over
   time. Beacon can read an export of it without a key. That is the closest free thing to "which AI quotes me".
4. **I built five things:** an AI-answer score for every page, an ordered fix plan (the "coach"), a brief that a chat
   assistant can read, a small MCP server so Claude/ChatGPT/Cursor can read Beacon directly, and readers for Search
   Console and Bing exports. Plus internal-link ideas and near-duplicate detection.
5. **What I did not build, on purpose:** paid prompt tracking, a browser that runs JavaScript, a backlink index, and
   anything that edits your site by itself. Those either cost money, need a key, or are too risky to do silently.

---

## 1. What Beacon already had

Beacon is not a blank page. Before this work it already had:

- About 75 rules across three files: the OpenSEO port (`audit.py`), the AI/share/schema/link/picture checks
  (`extra.py`), and the live-site checks.
- A polite live-site reader that obeys robots.txt, says it is Beacon, waits between pages, keeps to a page limit and
  stops when refused.
- A per-page parser that reads titles, descriptions, headings, links, pictures, JSON-LD, the first 100 words,
  question headings, figures, lists, dates and authorship.
- Free numbers: GitHub downloads and release-page visits, search suggestions from Google/Bing/DuckDuckGo, questions
  people ask, mentions on Hacker News/Bluesky/GitHub, page weight, and an opt-in rank check.
- A local dashboard on 127.0.0.1 with a start-up token, daily snapshots, a "changed by accident" guard, and plain
  words for every rule.
- A 20-test suite, a clean site and a broken site, and a Beacon.exe build step.

That is a strong base. The gaps were in **turning a pile of issues into a short plan**, **scoring the page shape
that AI answers reward**, and **letting an AI helper read the result**.

## 2. The market, in plain words

### 2.1 AI visibility trackers (paid)

These are the "AEO/GEO" tools. They run a set of buyer questions through ChatGPT, Gemini, Perplexity, Copilot and
Google AI Overviews every day, then report mentions, citations, sentiment, share of voice and position.

| Tool | Entry price | What it is good at | What it cannot do |
|---|---|---|---|
| [Peec AI](https://peec.ai/) | $95/mo for 50 prompts, 3 models | Deep self-serve analysis; source analysis; a crawlability audit of 40+ AI bots; MCP on every plan; gap analysis | Three active models on self-serve; Perplexity only on Enterprise per its pricing table |
| [Profound](https://tryprofound.com/) | Free 7-day trial, then custom | Enterprise program; up to 9 engines; "AI Marketer" agents; agent analytics | No public price; trial prompt set is fixed |
| [Otterly.AI](https://otterly.ai/) | $29/mo for 15 prompts | Cheapest start; 4 engines; citation sources and brand profiling | 15 prompts is a small sample; Claude/Gemini/AI Mode cost extra |
| [Semrush AI Visibility Toolkit](https://www.semrush.com/pricing/ai/) | $99/mo per domain, annual | Ties AI visibility to the Semrush data a team already has | 25 prompts; no trial; extra users cost extra |

Source for prices and limits: [Martech Zone's comparison, read 30 October 2026](https://martech.zone/best-ai-visibility-tools-peec-vs-profound-vs-otterly-vs-semrush/).

**The honest limit:** none of these can count how many impressions you earned in real AI answers. They sample a
fixed set of prompts. Two tools report different numbers because the prompt wording, country, model version and
sampling date differ. Treat them as a trend, not a measurement.

**What Beacon can take from them without a paid key:** the *shape* of the report. Prompts, mentions, citations,
share of voice, source analysis, and a crawlability audit of AI bots. Beacon already does the crawlability audit.
The new plan and brief give the rest a place to live. When a real Bing AI Performance export is available, Beacon
can show the citation side with real data.

### 2.2 SEO crawlers (paid)

| Tool | Price (rough) | Strengths worth copying | Beacon's free answer |
|---|---|---|---|
| [Screaming Frog](https://www.screamingfrog.co.uk/seo-spider/) | £199–259/yr; free up to 500 URLs | Custom extraction (CSS/XPath/regex), log-file analysis, GSC integration, ~100 checks | We have the checks; no log files; no browser |
| [Sitebulb](https://sitebulb.com/) | from about $13.50/mo | Visual crawl maps, audit hints, prioritisation | We added an ordered plan; no map yet |
| [Lumar](https://www.lumar.io/) / Botify / OnCrawl | enterprise | Cloud scale, JS rendering, CrUX field data, log analysis | Not our game: local, free, no cloud |
| [Semrush Site Audit](https://www.semrush.com/site-audit/) / [Ahrefs Site Audit](https://ahrefs.com/site-audit) | $129–130/mo | 100+ checks, GSC, scheduling, history | We have history and a guard; no GSC key |
| [SEOnaut](https://github.com/StJudeWasHere/seonaut) | free, MIT, self-hosted | Fast Go crawler, issues, Docker | Already credited; ideas ported |
| [Unlighthouse](https://unlighthouse.dev/) | free, MIT | Lighthouse on every route, good CI story | We do our own rules; no Lighthouse score |
| [crawlkit](https://github.com/WyattAu/crawlkit) | free, Apache-2.0, Rust | AI crawler accessibility, AI content structure (subheadings, date, author), 58 schema validators | Took the ideas for subheading depth and the author check; credited |

The pattern: the paid crawlers win on **scale, rendering, log files and integrations**. Beacon wins on **free,
local, plain words, and now a plan an AI can read**. We should not try to out-crawl Screaming Frog. We should be the
tool that tells a non-developer what to do next, then hands the work to a helper.

### 2.3 The free/open-source tools already in this folder

- **OpenSEO** (MIT) is cloned in `open-seo/`. It is a full commercial-style app: site audit, rank tracking, keyword
  research, AI visibility with DataForSEO, GSC, backlinks, reports, MCP. Beacon already ports its core audit rules.
  Its AI-visibility features depend on a paid DataForSEO key, so Beacon cannot copy that part and stay free.
- **crawlkit** (Apache-2.0) is a Rust crawler with a deep analyzer registry. Its AI checks are close to Beacon's:
  robots access, subheadings, date, author, FAQ schema. Nothing to copy wholesale, but it confirms the direction.
- **SEOnaut**, **Unlighthouse**, **claude-seo**, **ai-visibility-audit** are already credited in `NOTICE.md` for the
  ideas Beacon uses.

## 3. What the research says actually gets a page cited

The strongest source I found is a 2026 preprint that controlled for Google ranking position:

> Lee, Anthony. *"I Rank on Page 1 — What Gets Me Cited by AI? Position-Controlled Analysis of Page-Level and
> Domain-Level Predictors of AI Search Citation."* Zenodo, 5 April 2026.
> DOI [10.5281/zenodo.19432599](https://zenodo.org/records/19432599), CC BY 4.0.

It collected citations from ChatGPT, Perplexity and Google AI Mode for 250 queries across 5 intent types and 10
verticals, and crawled 10,293 pages with 66 features. The headline: once you compare pages at the same Google
position, **domain identity stops dominating** and page-level content features matter about as much. The top
actionable predictors were:

| Predictor | Effect | What it means for a page |
|---|---|---|
| Comparison structure | d = 0.43, significant in all five intents | A table or side-by-side section that compares real alternatives |
| Query-term coverage | d = 0.42 | The page actually uses the words people ask with |
| Subheading depth | — | Real H2/H3 sections, not one wall of text |
| Statistical data density | — | Concrete numbers, dates and measured results, not adjectives |
| Absence of first-person/blog tone | — | "I built this" is cited less than "it takes a weekend to build" |
| Domain SERP co-occurrence | rho = 0.341 | Topical breadth across the site is the strongest domain trust signal |

This is exactly the kind of thing Beacon can measure with no key. It is also a better story than "we asked ChatGPT
50 times": it is published, position-controlled, and about the page the owner can actually change.

**Bing's free citation data.** In February 2026 Bing Webmaster Tools added [AI Performance](https://blogs.bing.com/webmaster/2026/2/Introducing-AI-Performance-in-Bing-Webmaster-Tools-Public-Preview/):
total citations, average cited pages, grounding queries, page-level citation activity, and trends across Copilot,
Bing AI summaries and partner integrations. It respects robots.txt. This is the free, real-data answer to "which
pages get cited". Beacon can read an export; it cannot fetch the report without the owner's account.

**llms.txt is not the lever.** Search Engine Land tracked 10 sites and found little evidence of a citation lift
([Does llms.txt matter?](https://searchengineland.com/does-llms-txt-matter-467740)). Google says it is not needed.
Beacon keeps a small llms.txt check as a "nice to have" and does not make it a headline. That matches what the
owner already learned.

## 4. What I built

### 4.1 `beacon/aeo.py` — the AI-answer score

A 0–100 score for each page, built from 12 parts with fixed weights:

| Part | Weight | What earns it |
|---|---:|---|
| A short answer under the main heading | 12 | First paragraph 40–320 characters |
| The opening names the topic | 8 | First 100 words use the main heading's words |
| Covers the target phrase | 10 | The page's words, with an exact-phrase bonus |
| Enough section headings | 10 | Three or more H2s on a 500+ word page |
| Smaller headings inside sections | 6 | At least one H3 under an H2 |
| A comparison a reader can scan | 12 | A table, or a "vs/compare/alternatives" heading |
| Concrete numbers | 10 | Numbers per 100 words, up to 0.7 |
| Headings written as questions | 10 | Two or more |
| Lists or tables | 5 | Two or more |
| A visible date | 6 | `<time>` or date in JSON-LD |
| A name behind the page | 6 | Meta author, schema author/publisher, Person/Organization |
| Links to related pages | 5 | Three or more |

The score is deliberately **not** a prediction. The dashboard says "reads the writing and structure", and the
brief says a score is not a promise that an engine will quote the page. Pages under 300 words are shown but not
counted in the site average, because a contact page is not a content page.

New plain-word rules: `no-comparison-section`, `shallow-subheadings`, `few-facts`, `blog-tone`, `no-author`,
`same-target`. All are `info` except `same-target`, so a clean site stays clean.

### 4.2 `beacon/coach.py` — the plan and the brief

The check says what is wrong. The coach says **what to do first**, in order, with:

- a title, why it matters, and 2–4 plain steps;
- the pages affected (deduplicated);
- an effort (quick/medium/long) and an impact (high/medium/low);
- a headline such as "6 serious things to fix first. Start with 'Fix the broken line in robots.txt'."

Ordering is severity first, then impact, then a quick-win nudge. Every action comes from a rule Beacon already
printed, so the plan cannot invent work. A handful of the most common fixes have hand-written steps; the rest use
the rule's own fix sentence.

`beacon brief` turns the plan into a markdown brief for a chat assistant, or JSON for a program. It carries the
site's real page facts, the rules, and guard rails: use only facts on the site, never invent a number/person/date,
ask before deleting, change one page at a time, check again after each change.

### 4.3 `beacon/mcp.py` — let a chat assistant read Beacon

A small MCP server over stdio (one JSON-RPC message per line). No package, no port, no network. Tools:

- `beacon_sites` — the list
- `beacon_report` — the newest check and numbers as text
- `beacon_score` — the AI-answer score per page with the facts
- `beacon_coach` — the ordered plan, markdown or JSON
- `beacon_gaps` — phrases and questions a page misses
- `beacon_check` — run the checks again (writes only Beacon's snapshot)

Start it from a chat app's MCP settings with `python <beacon>/run.py mcp`. This is the "agent can read the tool"
foundation. The next step, later, is a write-capable agent that edits a *copy* of the site and asks before applying.

### 4.4 `beacon/imports.py` — real search data without a key

Reads a CSV you downloaded from Google Search Console (Queries or Pages), Bing Webmaster Tools, or Bing AI
Performance. It finds the columns by name, so a layout change does not break it; if it cannot tell what the file is,
it says so and changes nothing. The dashboard shows a "Search data you imported" table. Numbers are kept as the file
wrote them, with a numeric copy for sorting. Nothing is sent anywhere.

### 4.5 `beacon/links.py` — near-duplicates and missing links

- **Near-duplicate pages:** cosine similarity over each page's own paragraphs, after removing words that appear on
  most pages (the menu and footer). A page left with fewer than 40 of its own words is not compared, which kills
  the false positive on a site that shares a long boilerplate paragraph.
- **Link ideas:** a page names another page's target phrase, title or main heading, but does not link to it. The
  suggestion uses the other page's own words as the link text.

### 4.6 The dashboard

- A new **AI-answer score** tile.
- A **Your plan** section with the top six actions, each with steps, pages, severity and effort.
- A **Copy a brief for a chat assistant** button (writes the brief, copies it, and shows it if the clipboard is
  blocked).
- A **Search data you imported** table.
- An **AI score** column on the Pages table.
- Responsive fixes: the header buttons wrap at narrow widths, cards and long words no longer push the page sideways.

### 4.7 The linked reverse-engineering tool (REA)

I cloned [morluto/rea](https://github.com/morluto/rea) into this folder and used its MCP browser scenario to
capture the dashboard at a real 390 × 1000 phone viewport in light mode. That is how I confirmed the narrow-layout
fix: the header buttons wrap, the cards go to one column, and the accessibility tree shows the whole page without
sideways clipping. REA owns the browser and returns the screenshot, the accessibility text and the URL as Evidence.

What I did **not** do: claim a competitor JavaScript bundle analysis. REA's static bundle analyzer needs a live
loopback CDP target, and Edge's headless mode on this PC refuses to keep one open ("Multiple targets are not
supported in headless mode"). I left that as an honest limitation rather than dressing up a failed attempt. The
competitor research above comes from published docs, pricing pages, open-source code and the studies cited at the
end.

## 5. What I did not build, and why

| Not built | Why |
|---|---|
| Asking ChatGPT/Perplexity/Gemini questions in bulk | Every route needs a paid key; free tiers do not include search grounding; answers change run to run. Would be an optional bring-your-own-key part. |
| A browser that runs JavaScript | A real browser is a large dependency and a security surface. Beacon flags "needs JavaScript" instead. |
| A backlink index | No free index exists. Bing Webmaster Tools is the free route, and it needs the owner's account. |
| Automatic edits to the site | Too risky. The brief and the MCP server prepare the work; a human or a helper applies it, then Beacon checks again. |
| A Lighthouse/PageSpeed score | Keyless requests are refused and the key is a Google account. The page-weight and server-time checks stay. |
| Reading the Bing AI Performance report live | It needs the owner's sign-in. The export reader is the free, safe version until a real export is in hand. |

## 6. What to do next, in order

1. **Import one real Bing AI Performance export** and check the column mapping against a real file. The parser is
   tolerant, but real headers beat guesses.
2. **Import a real Search Console Queries and Pages export** for Draftline; the dashboard will show real clicks,
   impressions and positions without a key.
3. **Add a target phrase for every page** in `beacon.json` (`targets`). The score and the coach get sharper.
4. **Try the MCP server** from Claude Desktop or Cursor: ask "read Beacon and tell me what to fix on Draftline".
5. **Then, and only then, build the write-capable agent:** a helper that works on a copy of the site, opens a pull
   request or a diff, and asks before applying. The brief is already the contract; the missing piece is a safe
   write path and a reviewer agent.

## 7. Sources

- Lee, A. *I Rank on Page 1 — What Gets Me Cited by AI?* Zenodo, 2026. https://zenodo.org/records/19432599
- Martech Zone. *Best AI Visibility Tools: Peec vs Profound vs Otterly vs Semrush.* 30 Oct 2026.
  https://martech.zone/best-ai-visibility-tools-peec-vs-profound-vs-otterly-vs-semrush/
- Bing Webmaster Blog. *Introducing AI Performance in Bing Webmaster Tools Public Preview.* 10 Feb 2026.
  https://blogs.bing.com/webmaster/2026/2/Introducing-AI-Performance-in-Bing-Webmaster-Tools-Public-Preview/
- Search Engine Land. *Does llms.txt matter? We tracked 10 sites to find out.*
  https://searchengineland.com/does-llms-txt-matter-467740
- OpenSEO (MIT): https://github.com/every-app/open-seo
- crawlkit (Apache-2.0): https://github.com/WyattAu/crawlkit
- SEOnaut (MIT): https://github.com/StJudeWasHere/seonaut
- Unlighthouse (MIT): https://unlighthouse.dev/
- Screaming Frog: https://www.screamingfrog.co.uk/seo-spider/
- Sitebulb: https://sitebulb.com/
- Semrush Site Audit: https://www.semrush.com/site-audit/
- Ahrefs Site Audit: https://ahrefs.com/site-audit
