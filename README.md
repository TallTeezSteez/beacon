# Beacon

Beacon checks how easily search engines and AI tools can find answers on a website.

- Check a live website or a folder on your computer.
- Find missing titles, broken links and pages that are hard to reach.
- See which pages give a direct answer and which need more detail.
- Work through fixes in order and see which pages each one affects.

![Beacon with sample data](docs/showcase/1.jpg)

## Start it
Double-click **Start Beacon.cmd**. A small black window opens (leave it open) and the dashboard appears in your
browser. Close the black window to stop Beacon.

The buttons at the top:
- **Add a site** takes a website's address (like `example.com`) or a site folder on this computer, then checks it.
- **Check now** runs every check on the site's pages and on the live site.
- **Refresh numbers** gathers downloads, visits to the release pages, keyword ideas, mentions and page weight.
  It takes a minute or two.
- **Tell Bing** tells Bing (and the search engines that share its feed) that pages changed.

## What it shows
| Section | Where the numbers come from |
|---|---|
| AI-answer score | Beacon's own reading of each page: an answer under the heading, a comparison, real headings, concrete numbers, questions, a date, a name, links. 0 to 100, with the facts behind it |
| Your plan | The same check, turned into the first things to do, in order, with steps and the pages affected |
| What to fix | Beacon's own check of the site's pages: about 80 rules, each with what it means and how to fix it |
| Since the last check | What the newest check fixed and what is new, set against the last check from an earlier day (or the first check today) |
| Can an AI quote this page? | Facts read off each page: an answer under the main heading, a first 100 words that name the topic and carry a figure, question headings, lists, a date, a name behind it |
| Search data you imported | A Search Console, Bing Webmaster Tools or Bing AI Performance export you downloaded: real queries, clicks, positions or citations, with no key |
| Downloads | The public release pages on GitHub |
| Visits to the release pages | GitHub, through the `gh` program already signed in on this PC |
| What people type | Suggestions from Google, Bing and DuckDuckGo, compared with the words on each page |
| Questions people ask | The same three engines' suggestions for "how", "what", "why", "is" and "can" put in front of each page's first two starting phrases, and whether a heading on the page already asks them |
| Mentions | Hacker News, Bluesky and GitHub, searched for the site's address |
| Pages | The finished pages themselves, plus one timed visit to each live page |

Every time you press a button Beacon saves the day's numbers, so the trend charts fill in over time.

## The Marketing view
Press **Marketing** at the top (next to **Search**). It is a notebook for getting the business in front of people. Beacon does not
post, email or advertise for you: it plans, keeps score, and gives a helper what it needs to write.

- **What kind of business:** an app or product sold from the site, or a local service business. Each gets its own plan.
- **Do this next:** the first steps not done yet, each with why it matters and how to do it.
- **Business card:** who it's for, what it offers, how it talks. Every post and helper starts from it.
- **The plan:** the full checklist. Steps marked "Beacon checked" tick themselves from the check and the numbers; tick the rest yourself.
- **Places:** where the business should be listed, and where each listing stands.
- **Tagged links:** make the link here before posting it, so a visit counter can tell where each visitor came from.
- **Ideas:** questions people type that no heading on the site asks yet (from Refresh numbers).
- **Posts:** drafts, ready and posted, so you can see your rhythm. A local business also gets a review message to text to customers.

It is kept in `data/<site>/market.json` on this computer. `beacon market [site]` prints it as plain text.

Two helper files for Claude Code are in `helpers/`: `beacon-marketer` (plans and writes from the notebook) and `beacon-fixer`
(fixes what the check finds in a copy of the site, shows you what changed, and asks before it is applied). To switch them on,
copy both files into a folder named `.claude\agents` inside this folder, open Claude Code here, and ask for one by name. They have
not been tried in a real session yet.

`beacon try <copy> [site]` is the fixer's safety net, and you can use it too: point it at a copy of a site's folder and it says
what the copy fixes, what it breaks, and whether anything search engines rely on went missing. It reads both folders and saves nothing.

## What it can't see (and what would fix that, free)
- How often each phrase is searched, and your Google rankings: **Google Search Console**, once the site is added.
  Or import an export you download (no key needed).
- Links from other sites, and Bing's search counts: **Bing Webmaster Tools**, once the site is added.
- Which pages Copilot and Bing's AI answers cite: **Bing Webmaster Tools' AI Performance report**, imported from
  its export. Beacon reads the file; it never signs in.
- Whether ChatGPT, Perplexity or Claude quote the site: nothing free can ask them in bulk. The free view is the
  Bing AI Performance report above.
- Visits to the site itself: those are in Vercel's Web Analytics.

## Typed commands
From this folder, `beacon` (Windows) or `./beacon.sh` (Mac):

```
beacon open                     the dashboard
beacon check [site] [--live]    the SEO check; ends with an error if something serious is wrong
beacon check example.com        read any live website by its address and check it
beacon try <copy> [site]        set a copy of a site's folder against the site: what it fixes, what it breaks
beacon numbers [site]           gather the numbers
beacon tell [site] [pages]      tell Bing which pages changed
beacon report [site]            the latest check and numbers as plain text
beacon score [site]             the AI-answer score for every page, and the facts behind it
beacon coach [site]             what to fix first, in order, with steps (--json, --write)
beacon brief [site]             the plan written for a chat assistant (--json)
beacon import <file> [site]     read a Search Console or Bing export you downloaded (no key)
beacon gaps [site] <page>       phrases people type whose words that page does not use
beacon market [site]            the marketing notebook as plain text
beacon add <folder or address>  add a site     beacon sites / beacon forget <site>
beacon explain <problem>        what a problem means and how to fix it
beacon mcp                      let a chat assistant read Beacon over a pipe (MCP, stdio)
```

`[site]` is a name from `beacon sites`, a folder or an address. Leave it out when there is only one site.

## For an AI helper
Two ways, both local:
- **`beacon brief [site]`** prints a markdown brief: the plan, the page facts and the guard rails. Paste it into
  Claude, ChatGPT or any chat that can read text.
- **`beacon mcp`** starts a small Model Context Protocol server over a pipe. Add it to Claude Desktop, Cursor or
  another MCP client with the command `python <this folder>/run.py mcp`. The helper can then read the report, the
  score, the plan and the gaps. It cannot change a site.

## Adding a site
There are two kinds.

**A website's address** (any site, yours or not): press **Add a site** and type `example.com`. Beacon reads the
live site page by page into its own folder and runs the same checks on that copy. It is a polite reader: it says
it is Beacon, obeys the site's robots.txt, waits between pages, reads 200 pages at most (change `max_pages`), and
stops if the site says no. It never pretends to be a browser. (One test does use other names, in the open: to see
whether the site's firewall turns AI crawlers away, it asks for the home page once each as three AI crawlers.) Because only the pages' HTML is copied, checks that
need the picture files (missing files, heavy pictures) stay quiet for these sites.

**A folder** (your own site, before it ships): a folder with finished `.html` pages. Optionally put a `beacon.json`
in it to name the pages, say where the installers are, and list starting phrases for keyword ideas (see
`beacon/site.py` for every setting). Then `beacon add <folder>`. A page's first starting phrase is also the phrase Beacon expects in its title, main heading and first
100 words; name a different one under `targets`. Beacon reads the site's address from the home
page, so it is never typed in twice.

You don't have to edit that file for phrases. In the dashboard's Search view, **Phrases for each page** has two boxes
a page: its starting phrases, and the one phrase it should be found for. Press **Save phrases**. They are kept in Beacon's
own `data` folder, never in the site's folder, and they win over `beacon.json` page by page.

## Beacon.exe
Run **build-exe.cmd** once. It makes `dist\Beacon.exe`: one file that runs on any Windows PC with nothing else
installed. Double-click it to open the dashboard. The exe keeps its saved numbers in `%LOCALAPPDATA%\Beacon`.
Windows will warn the first time ("Windows protected your PC") because the file is not signed; press
**More info**, then **Run anyway**. Signing it costs money every year, so that waits until Beacon has users.

## The "changed by accident" guard
After each good check Beacon notes, per page, the title, main heading, official address and search data. If one
of those vanishes later, the check stops and says so. If you meant it, press **I meant these changes** in the
dashboard, or run `beacon check --accept`. The note is the `beacon-baseline.json` file in the site's folder.

## Where things are kept
- `data/` in this folder: the list of sites, one file of numbers per site per day, and the copy of each site
  added by its address. It never leaves this PC and is not part of the code history.
- Nothing is sent anywhere except the questions needed to gather the numbers: public repo names, the site's
  public address, and the starting phrases. They go out under a plain client name.

## Credits
Beacon's core rules are a port of the site-audit engine in [OpenSEO](https://github.com/every-app/open-seo)
(MIT), and its live-site reader follows OpenSEO's crawler manners. More checks were written from ideas in Lighthouse (Apache-2.0), SEOnaut, ai-visibility-audit and
claude-seo (all MIT), Google's Search Central documentation, and published studies of what AI answers quote. See `NOTICE.md`.

The AI-answer score follows the page-level predictors in Lee, A., *"I Rank on Page 1 — What Gets Me Cited by AI?"*
(Zenodo, 2026, CC BY 4.0): comparison structure, query-term coverage, subheading depth, statistical density and
the absence of a first-person tone. The subheading and author checks also follow ideas in
[crawlkit](https://github.com/WyattAu/crawlkit) (Apache-2.0). No code was copied from either; the scoring here is
Beacon's own.

## For building it
Python 3 standard library only; nothing to install (the optional exe build borrows PyInstaller). `python -m unittest discover -s tests` runs the tests.
Rules and a map of the code are in `AGENTS.md`.
