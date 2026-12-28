# Beacon — rules for Claude

Beacon is the owner's SEO and AEO (AI-answer) tool, growing into a product: one folder, Python standard library
only, a local dashboard and a handful of typed commands. It looks after his sites (Draftline first) from their
folders, and checks any live website by its address, with free sources only.

## The owner
The owner is not a developer. Plain short words, lead with the answer, one clear pick, click-by-click steps. Ask
before deleting, moving or overwriting anything outside the change you were asked to make. He does not want
subscriptions: free sources and our own code first; say plainly what the free route cannot do.

## This repo is public
Write "the owner", never a name. No PC names, addresses, keys or personal paths in code, commits or screenshots.

## Rules that don't bend
1. **Free, no account, nothing to install.** Python 3 standard library only. No package, no build step, no
   service that needs a card. A source that needs a free key is optional and must fail quietly without it.
   The one build step is optional and outside the app: `build-exe.cmd` packs `Beacon.exe` with PyInstaller.
2. **Nothing private leaves this PC.** Outside services get a plain client name and only public things: repo
   names, the site's public address, starting phrases. Never a person's name, an email, a token or a path.
   Keys, if any are ever added, live in `data/` and never in the repo or in chat. The one exception: visits to
   the release pages are read through the `gh` program with its own sign-in, to GitHub only; Beacon never
   handles that sign-in itself.
3. **Real data only.** No invented numbers, no estimates dressed as counts. When a source fails, the part comes
   back empty with a note; it never falls back to a guess.
4. **A search engine that says no is left alone.** If a source answers with a challenge or a refusal, stop for the
   day. Never dress a request up as a browser to get past it. The same goes for a website Beacon reads by its
   address: `crawl.py` says it is Beacon, obeys robots.txt, pauses between pages, keeps to the page limit, and
   stops when refused.
5. **Every rule speaks plain words.** A new check goes in `RULES` (or `EXTRA_RULES`) with its severity, what it
   means, and how to fix it. The dashboard and the command line print the same sentences.
6. **The dashboard listens on 127.0.0.1 only** and every data request needs the start-up token and the right
   host name. Don't add a route without both. Data goes on the page as text, never as markup.
7. **A site's folder is read, not changed**, except for `beacon-baseline.json`, which Beacon owns. A site added
   by its address is only ever read; its copy and baseline live in `data/<site>/`.
8. **Credit what is borrowed.** Ported or adapted logic gets a line in the file's header and in `NOTICE.md`,
   with the license. GPL code is never copied: ideas only, our own code.
9. **One look across the owner's apps:** Catppuccin Mocha (Latte in light mode), IBM Plex with system fallbacks.
   Layouts must work narrow and tall.

## Map
- `run.py`, `beacon.cmd`, `beacon.sh`, `Start Beacon.cmd` — the ways in.
- `beacon/cli.py` — the commands. `beacon/site.py` — a site (a folder, or an address) and its `beacon.json`.
- `beacon/crawl.py` — reads a live site into `data/<site>/mirror/` so the same rules run on it.
- `beacon/page.py` — reads one page into facts. `beacon/audit.py` — the core rules (OpenSEO port).
  `beacon/extra.py` — AI crawlers (answer crawlers are serious, training crawlers are a choice), robots.txt, llms.txt,
  structured data, share tags, links, pictures, live checks, and `answer_signals` (the "can an AI quote this" facts).
  Also the first-100-words check, sentence length, and the page's target phrase (`targets` in beacon.json, or its first seed).
  Search data is checked for a site entry, an organization or local business (name, where, phone, hours), apps, products
  and offers (price and currency), star ratings, articles, services, breadcrumbs and FAQs.
- `beacon/aeo.py` — the AI-answer score (0-100) from 12 page facts: answer first, on-topic opening, target coverage,
  section headings, subheadings, comparison, numbers, questions, lists, date, author, links. Rules are `info` except
  `same-target`. The study behind it is in NOTICE.md.
- `beacon/links.py` — near-duplicate pages (cosine after shared boilerplate is removed) and pages that name another
  page but do not link to it.
- `beacon/coach.py` — turns issues into an ordered plan (title, why, steps, pages, effort, impact), and writes the
  markdown/JSON brief for a chat assistant. `beacon brief`.
- `beacon/imports.py` — reads a Search Console, Bing Webmaster Tools or Bing AI Performance CSV export. No key, no
  request; the file is already on the PC.
- `beacon/mcp.py` — a small MCP server over stdio (`beacon mcp`) so a chat assistant can read the report, score,
  plan and gaps. Read-first; `beacon_check` writes only Beacon's snapshot, and `beacon_market_draft` only
  saves a draft post in the marketing notebook.
- `beacon/numbers.py` — downloads, release-page visits, keyword ideas, questions people ask, mentions, page weight (and an opt-in rank check).
- `beacon/indexnow.py` — tells Bing. `beacon/store.py` — the site list, daily snapshots, the baseline guard, and `since()`
  (what the newest check fixed and what is new).
- Phrases from the dashboard: the Search view's "Phrases for each page" saves a page's starting phrases and its target phrase
  through `server.set_phrases` into `data/<site>/phrases.json` (`store.phrases`). `Site` lays them over the site's own
  `beacon.json`, page by page, so rule 7 holds. `store.clean_phrases` refuses an email, an address or a path (rule 2).
- `beacon/market.py` — the marketing notebook (the dashboard's Marketing view): a business card, a plan from the `app` or `local`
  playbook, places, tagged links, ideas and posts, in `data/<site>/market.json`. A step ticks itself only when Beacon's own check
  or numbers prove it (`_proved`). Beacon never posts, emails or advertises; outside tools (a scheduler, an email service) would be
  optional plug-ins that fail quietly when missing. `beacon market`.
- `helpers/` — two helper files for Claude Code, `beacon-marketer` and `beacon-fixer`. They read Beacon through its commands or
  the MCP tools. They only work once copied into `.claude/agents/` (a cloud session is not allowed to write there). Untried so far.
  The fixer works in a copy of the site (a git worktree, or a folder beside it) and asks before applying.
- `beacon try <copy> [site]` (`cli.run_try`, MCP `beacon_try`) — sets a copy of a site's folder against the site: FIXED, NEW, LOST,
  then "Safe to apply" or "Hold". It reads both folders and saves nothing, so rule 7 holds: Beacon never applies a copy itself.
- `docs/` — the build report from Nov 12, 2026 (why the AI-answer score is shaped the way it is). `licenses/` — the license text
  of code Beacon ported. `open-seo/` and `DS Research/` are reference copies of other projects and are not in the repo.
- `beacon/server.py` + `beacon/web/` — the dashboard. Two views: Search and Marketing.
- `tests/test_beacon.py` — a clean site and a broken one, built in a temp folder, and a tiny live site served
  from 127.0.0.1 for the reader; nothing leaves the computer.
- `build-exe.cmd` — packs `dist\Beacon.exe`. Inside the exe, `store.FROZEN` is true and data lives in
  `%LOCALAPPDATA%\Beacon\data`.

## Checks before calling something done
`python -m unittest discover -s tests` (all pass, 34 at the time of writing), `beacon check <a real site> --live`
(reads sensibly), `beacon score <site>` and `beacon coach <site>` (say something useful), and for
anything on the dashboard: open it and look at it dark, light and narrow.

## How sites use it
A site's own build can end with `python <beacon>/run.py check <site folder>`: exit code 1 means something serious.
Draftline's `build.py` does this, looking for Beacon in a folder named `beacon` beside it (or `BEACON_HOME`).
Helpers that can't open the dashboard use `beacon report` and `beacon gaps`.

## Not built yet
- Marketing, later: handing a ready post to a scheduler (Postiz, AGPL: use it, never copy it), reading visit counts for tagged
  links, a check that the name, address and phone match across the site, and a field for a checkout link. 
- Asking AI engines questions and counting mentions: every route needs a paid key (Gemini's search grounding is
  not on its free tier; OpenSEO pays DataForSEO). Would be an optional bring-your-own-key part. The plan and the
  brief make the work ready for it; the free view stays the Bing AI Performance export.
- A reviewer helper that reads the fixer's copy with fresh eyes before the owner is asked. The fixer and `beacon try`
  are built; neither has been run on a real site yet.
- Pages that need scripts are flagged, not rendered: there is no browser inside Beacon.
- A signed exe (costs money yearly), and an "Add a site" flow for picking a folder with a file dialog.
- Google Search Console and Bing Webmaster Tools (free, need the owner to add the site and hand back a key): real
  rankings, search counts and backlinks. The export import is the no-key version.
- Site visits from Vercel (needs a token). PageSpeed scores (need a free Google key; keyless requests are refused).
- Helper files that fix what Beacon finds (a page template, a schema snippet, a rewrite pass). The brief says what
  to change; the helper still writes the change.
- Checking a real Bing AI Performance export's exact column names once one is in hand. The reader is tolerant, but
  a real file should confirm it.

## Things learned the hard way
- Editing files by generating them from a shell heredoc eats backslashes. Use the editor tools for regexes.
- `python3` in Git Bash on this PC is the Microsoft Store stub. Use `py`, or the full path under
  `AppData\Local\Programs\Python`.
- Python buffers what it prints when its output is not a window: `flush=True` on anything a script must read.
- DuckDuckGo's plain results page now answers automated requests with a challenge. The rank check is off by default.
- Claude's cloud workspace cannot reach outside websites, so the live-site reader can only be proven there against
  the test site on 127.0.0.1. Try real addresses on the owner's PC.
- A cloud Claude session reaches the PC's folder file by file, with no shell and no git there. Since Nov 12, 2026 it works from
  GitHub instead when the owner has said it may: a branch, a pull request, a merge. The owner then runs `git pull` on the PC.
  Don't write to the PC's folder and to GitHub in the same round, or his `git pull` will clash.
- GitHub runs the tests on every pull request (`.github/workflows/tests.yml`). Merge only when they pass.
- Sentence length is counted from paragraphs only, as words per sentence. Syllable-based reading scores are guesses, so Beacon
  does not print one.
- llms.txt is not what gets a site quoted: AI search crawlers rarely fetch it and Google says it isn't needed.
  Keep it as a small "nice to have", never a headline.
