"""The SEO check: reads a site's built pages and reports what would hurt it in search.

The core rules and their limits are a port of the site-audit engine in OpenSEO
(https://github.com/every-app/open-seo, MIT license, (c) 2026 Ben Senescu):
src/server/lib/audit/issues/page-reporters.ts and multipage-checks.ts. OpenSEO crawls a live site;
this reads the built files, so it costs nothing and needs no account. Rules marked "ours" are Beacon's own.
A site added by its address is read into Beacon's own folder first (crawl.py), then checked the same way.

Every rule lives in RULES with plain words for what it means and how to fix it, so the dashboard and the
command line say the same thing.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import aeo, links
from .extra import EXTRA_RULES, extra_checks, live_extra
from .page import read_pages
from .site import name_of_path

TITLE_MAX, TITLE_MIN = 60, 10
DESC_MAX, DESC_MIN = 160, 70
THIN_WORDS = 150
SLOW_MS = 1500
DEEP = 5
UA = {"User-Agent": "Mozilla/5.0 (compatible; site-check)"}

# kind: (severity, what it means, how to fix it)
RULES = {
    "missing-title": ("critical", "The page has no title. The title is the headline shown in search results.",
                      "Add a title of about 50 to 60 characters that says what the page is."),
    "broken-internal-link": ("critical", "A link on this page points to a page that does not exist.",
                             "Fix the link's address, or remove the link."),
    "missing-file": ("critical", "The page uses a picture or file that is not in the site.",
                     "Add the file, or fix the address that points to it."),
    "bad-structured-data": ("critical", "The hidden data for search engines on this page is broken and will be ignored.",
                            "Rebuild the page; if it still fails, the search data in the build needs a fix."),
    "server-error": ("critical", "The live page answers with a server error.", "Check the last deploy; the page is down for visitors too."),
    "redirect-loop": ("critical", "The live address sends visitors in a circle.", "Fix the redirect so it ends at a real page."),
    "broken-page": ("warning", "An address that should work answers \"not found\".", "Restore the page, or take it out of the sitemap and links."),
    "duplicate-title": ("warning", "Two pages share the same title, so search engines can't tell them apart.", "Give each page its own title."),
    "duplicate-meta-description": ("warning", "Two pages share the same description.", "Write a description for each page."),
    "duplicate-content": ("warning", "Two pages show exactly the same text.", "Merge them, or make each one say something of its own."),
    "missing-meta-description": ("warning", "The page has no description for search results.", "Add one of 70 to 160 characters."),
    "missing-h1": ("warning", "The page has no main heading.", "Add one main heading that says what the page is about."),
    "multiple-h1": ("warning", "The page has more than one main heading.", "Keep one main heading; make the others smaller headings."),
    "redirect-chain": ("warning", "The live address hops through two or more redirects before it lands.", "Point the first address straight at the last."),
    "thin-content": ("warning", f"The page has under {THIN_WORDS} words. Pages this short rarely show up in search.", "Say more that is useful, or fold it into another page."),
    "images-missing-alt": ("warning", "Some pictures have no description. Search engines and screen readers can't tell what they show.", "Add a short description to each picture."),
    "orphan-page": ("warning", "No other page links to this one.", "Link to it from the menu or a related page."),
    "no-outgoing-links": ("warning", "The page links nowhere: a dead end.", "Add links to related pages or the home page."),
    "broken-anchor": ("warning", "A link jumps to a spot on a page that isn't there.", "Fix the spot's name in the link, or add it to the page."),
    "missing-share-image": ("warning", "The picture shown when this page is shared is missing.", "Remake the share pictures."),
    "missing-canonical": ("warning", "The page doesn't state its own official address.", "Add the canonical address to the page's head."),
    "not-in-sitemap": ("warning", "The page is missing from the sitemap.", "Add it to the sitemap so search engines find it."),
    "internal-link-redirects": ("warning", "A link goes through a redirect before it reaches the page.", "Link to the final address."),
    "title-too-long": ("info", f"The title is over {TITLE_MAX} characters and will be cut off in search results.", "Shorten it; lead with the important words."),
    "title-too-short": ("info", f"The title is under {TITLE_MIN} characters, too short to say what the page is.", "Make it a short phrase that says what the page offers."),
    "meta-description-too-long": ("info", f"The description is over {DESC_MAX} characters and will be cut off.", "Trim it."),
    "meta-description-too-short": ("info", f"The description is under {DESC_MIN} characters, wasting the space search results give it.", "Add a reason to click."),
    "heading-order-skip": ("info", "Headings jump a level, like a chapter with no title above its sections.", "Step heading levels down one at a time."),
    "slow-response": ("info", f"The live page took over {SLOW_MS / 1000:g} seconds to answer.", "Check the host; a plain page should answer in a fraction of a second."),
    "noindex-page": ("info", "The page asks search engines not to list it.", "Fine if that is on purpose; otherwise remove the noindex tag."),
    "canonicalized-page": ("info", "The page says another address is the official one.", "Fine if on purpose; otherwise fix the canonical address."),
    "deep-page": ("info", f"The page is {DEEP} or more clicks from the home page.", "Link to it from somewhere closer to the home page."),
    # --- reading a live site by its address (ideas from OpenSEO's crawler)
    "blocked-page": ("critical", "The live site turned Beacon away from this page (a bot wall or \"access denied\"), so it could not be checked. "
                                 "Search and AI crawlers may be meeting the same wall.",
                     "If it is your site, let the \"Beacon\" client through your host's bot protection, then check again."),
    "needs-javascript": ("warning", "The page's own HTML is nearly empty: the words only appear after scripts run. Most AI crawlers "
                                    "don't run scripts, so to them this page says nothing.",
                         "Send the words and links in the page's first HTML (server rendering or a pre-built page)."),
    "read-stopped-early": ("info", "Beacon did not read the whole site, so this report covers part of it.",
                           "Nothing to fix. To read more, raise \"max_pages\" in the site's beacon.json."),
}

RULES.update(EXTRA_RULES)
RULES.update(aeo.RULES)
RULES.update(links.RULES)


def _resolve(site, href, page="index"):
    """An internal link's (page name, #fragment), or None for outside links and files."""
    if site.remote:
        try:
            full = urllib.parse.urlsplit(urllib.parse.urljoin(site.url_of(page), href.strip()))
        except ValueError:
            return None  # a link too broken to read as an address
        if full.scheme not in ("http", "https") or full.netloc.lower().removeprefix("www.") != site.host().removeprefix("www."):
            return None
        name = name_of_path(full.path)
        return None if name is None else (name, full.fragment)
    if re.match(r"(?:[a-z][a-z0-9+.-]*:|//|#$)", href, re.I):
        if not (site.url and href.startswith(site.url)):
            return None
        href = href[len(site.url):] or "/"
    path, _, frag = href.partition("#")
    path = path.split("?")[0]
    if path in ("", "./", "/"):
        name = "index" if (path or not frag) else None  # "#apps" alone stays on the same page
    else:
        name = path.strip("/").removeprefix("./")
        if name.endswith(".html"):
            name = name[:-5]
        if "." in name.rsplit("/", 1)[-1]:
            return None  # a file such as favicon.svg
    return name, frag


def audit(site, live=False, pages=None):
    """Returns (pages, issues). Each issue: {severity, kind, page, detail}."""
    pages = pages or read_pages(site)
    issues = []

    def report(kind, page, detail=""):
        issues.append({"severity": RULES[kind][0], "kind": kind, "page": page, "detail": detail})

    sm = site.built / "sitemap.xml"
    sitemap = re.findall(r"<loc>(.*?)</loc>", sm.read_text(encoding="utf-8-sig")) if sm.exists() else []
    in_sitemap = {site.page_of(u) for u in sitemap} - {None}
    seen = site.crawl  # address sites: what the read of the live site saw
    whole = not seen.get("stopped")  # a read that stopped early can't say what is missing

    inbound = {n: set() for n in pages}
    targets = {}
    for name, p in pages.items():
        out = set()
        for href in p.links:
            r = _resolve(site, href, name)
            if r is None:
                p.files.append(href)
                continue
            to, frag = r
            to = name if to is None else to
            if site.remote:
                asked = urllib.parse.urlsplit(urllib.parse.urljoin(site.url_of(name), href.strip())).path or "/"
                if asked in seen.get("redirects", {}):
                    report("internal-link-redirects", name, f'href="{href}" lands on {seen["redirects"][asked]}')
                if to not in pages:
                    if to in seen.get("broken", {}):
                        report("broken-internal-link", name, f'href="{href}" answers {seen["broken"][to]}')
                    continue
            elif href.split("#")[0].split("?")[0].endswith(".html"):
                report("internal-link-redirects", name, f'href="{href}"')
            if to not in pages:
                # fine if it is a folder with its own index, a page in a sub-folder, or an address the site says to leave alone
                on_disk = any((site.built / c).is_file() for c in (f"{to}.html", f"{to}/index.html", to))
                if not on_disk and not any(to.startswith(skip.strip("/")) for skip in site.ignore_links):
                    report("broken-internal-link", name, f'href="{href}" has no page behind it')
                continue
            if frag and frag not in pages[to].ids:
                report("broken-anchor", name, f'href="{href}": no id="{frag}" on that page')
            out.add(to)
            if to != name and name not in site.skip:
                inbound[to].add(name)
        targets[name] = out
    depth, queue = {"index": 0}, ["index"]
    while queue:
        cur = queue.pop(0)
        for nxt in targets.get(cur, ()):
            if nxt not in depth:
                depth[nxt] = depth[cur] + 1
                queue.append(nxt)

    for name in sorted(in_sitemap - set(pages)):
        if not site.remote:
            report("broken-page", name, "listed in sitemap.xml but there is no such page")
        elif isinstance(seen.get("broken", {}).get(name), int) and seen["broken"][name] < 500:
            report("broken-page", name, f"listed in the sitemap but answers {seen['broken'][name]}")

    for name, p in pages.items():
        if name in site.skip:
            if p.indexable:
                report("noindex-page", name, "a page left out of the checks should carry noindex")
            continue
        url = site.url_of(name)
        if not p.indexable:
            report("noindex-page", name, p.robots)
        if p.canonical and p.canonical.rstrip("/") != url.rstrip("/"):
            report("canonicalized-page", name, f"canonical says {p.canonical}")
        if depth.get(name, 0) >= DEEP:
            report("deep-page", name, f"{depth[name]} clicks from the home page")
        if not p.title:
            report("missing-title", name)
        elif len(p.title) > TITLE_MAX:
            report("title-too-long", name, f"{len(p.title)} characters (max {TITLE_MAX})")
        elif len(p.title) < TITLE_MIN:
            report("title-too-short", name, f"{len(p.title)} characters (min {TITLE_MIN})")
        if not p.desc:
            report("missing-meta-description", name)
        elif len(p.desc) > DESC_MAX:
            report("meta-description-too-long", name, f"{len(p.desc)} characters (max {DESC_MAX})")
        elif len(p.desc) < DESC_MIN:
            report("meta-description-too-short", name, f"{len(p.desc)} characters (min {DESC_MIN})")
        h1 = p.headings.count(1)
        if h1 == 0:
            report("missing-h1", name)
        elif h1 > 1:
            report("multiple-h1", name, f"{h1} main headings")
        if any(b > a + 1 for a, b in zip(p.headings, p.headings[1:])):
            report("heading-order-skip", name)
        if p.words < 50 and not p.headings and p.scripts and ({"root", "app", "__next", "__nuxt", "svelte"} & p.ids):
            report("needs-javascript", name, f"{p.words} words in the HTML the server sends")
        elif p.indexable and p.words < THIN_WORDS:
            report("thin-content", name, f"{p.words} words")
        missing = sum(1 for alt in p.images if alt is None)
        if missing:
            report("images-missing-alt", name, f"{missing} of {len(p.images)} pictures")
        if p.indexable and not p.links:
            report("no-outgoing-links", name)
        if whole and p.indexable and name in in_sitemap and not inbound[name] and name != "index":
            report("orphan-page", name)
        if p.indexable and sitemap and name not in in_sitemap:
            report("not-in-sitemap", name)
        if p.indexable and not p.canonical:
            report("missing-canonical", name)
        if site.remote:
            p.files = []  # pictures and files are not copied from a live site, so there is nothing to look for
        elif p.og_image and site.url and p.og_image.startswith(site.url) and not (site.built / p.og_image[len(site.url):].lstrip("/")).exists():
            report("missing-share-image", name, p.og_image)
        for ref in p.files:
            if re.match(r"(?:[a-z][a-z0-9+.-]*:|//|#)", ref, re.I):
                continue
            if not (site.built / urllib.parse.unquote(ref.split("?")[0].split("#")[0]).lstrip("/")).exists():
                report("missing-file", name, f'"{ref}" is not in the site')
        for block in p.ld:
            try:
                json.loads(block)
            except ValueError as err:
                report("bad-structured-data", name, str(err))

    own = {n: p for n, p in pages.items()
           if n not in site.skip and p.indexable and (not p.canonical or p.canonical.rstrip("/") == site.url_of(n).rstrip("/"))}
    for kind, key in (("duplicate-title", lambda p: p.title), ("duplicate-meta-description", lambda p: p.desc),
                      ("duplicate-content", lambda p: p.content_hash if p.words else None)):
        groups = {}
        for n, p in own.items():
            if key(p):
                groups.setdefault(key(p), []).append(n)
        for names in groups.values():
            if len(names) > 1:
                report(kind, names[0], "same as " + ", ".join(names[1:]))

    extra_checks(site, pages, in_sitemap, report)
    aeo.checks(site, pages, report)
    links.checks(site, pages, targets, report)
    if site.remote:
        _seen_live(site, in_sitemap, report)
        if live:
            live_extra(site, pages, report)
    elif live and site.url:
        _live(site, pages, report)
        live_extra(site, pages, report)
    order = {"critical": 0, "warning": 1, "info": 2}
    issues.sort(key=lambda i: (order[i["severity"]], i["kind"], i["page"]))
    return pages, issues


def _seen_live(site, in_sitemap, report):
    """The same live findings as _live, read from what the crawl already saw, so no page is fetched twice."""
    seen = site.crawl
    for name, code in sorted(seen.get("blocked", {}).items()):
        report("blocked-page", name, f"answer {code}")
    for name, code in sorted(seen.get("broken", {}).items()):
        if code == "a redirect loop":
            report("redirect-loop", name, "the address redirects in a circle")
        elif isinstance(code, int) and code >= 500:
            report("server-error", name, f"{code} from the live site")
        elif name not in in_sitemap and code != "no answer":
            report("broken-page", name, f"a link on the site leads here and it answers {code}")
    for name, f in sorted(seen.get("pages", {}).items()):
        if name in site.skip:
            continue
        if f.get("ms", 0) > SLOW_MS:
            report("slow-response", name, f"{f['ms']} ms")
        if len(f.get("hops", [])) >= 2:
            report("redirect-chain", name, " -> ".join(f["hops"] + [f["url"]]))
        if re.search(r"noindex|\bnone\b", f.get("x_robots", "").lower()):
            report("header-noindex", name, f"X-Robots-Tag: {f['x_robots']}")
    if seen.get("stopped"):
        report("read-stopped-early", "index", f"{seen['stopped']}: {len(seen.get('pages', {}))} pages read, {seen.get('left_unread', 0)} addresses left unread")
    if seen.get("skipped_by_robots"):
        n = seen["skipped_by_robots"]
        report("read-stopped-early", "robots.txt", f"it keeps crawlers out of {n} address{'es' if n != 1 else ''}, so Beacon left {'them' if n != 1 else 'it'} alone")


def _live(site, pages, report):
    """Status codes, redirects and response time, by fetching each page from the live site."""

    class NoFollow(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(NoFollow)
    for name in sorted(n for n in pages if n not in site.skip):
        url, hops = site.url_of(name), []
        while True:
            t0 = time.perf_counter()
            try:
                with opener.open(urllib.request.Request(url, headers=UA), timeout=20) as r:
                    status, nxt = r.status, None
                    r.read()
            except urllib.error.HTTPError as e:
                status, nxt = e.code, e.headers.get("Location")
            except urllib.error.URLError as e:
                report("server-error", name, f"no answer from {url} ({e.reason})")
                break
            ms = (time.perf_counter() - t0) * 1000
            if 300 <= status < 400 and nxt:
                nxt = urllib.request.urljoin(url, nxt)
                if nxt in hops or nxt == url:
                    report("redirect-loop", name, " -> ".join(hops + [url, nxt]))
                    break
                hops.append(url)
                url = nxt
                continue
            if status >= 500:
                report("server-error", name, f"{status} from {url}")
            elif status >= 400:
                report("broken-page", name, f"{status} from {url}")
            elif ms > SLOW_MS:
                report("slow-response", name, f"{ms:.0f} ms")
            if len(hops) >= 2:
                report("redirect-chain", name, " -> ".join(hops + [url]))
            elif hops:
                report("canonicalized-page", name, f"{hops[0]} redirects to {url}")
            break


def counts(issues):
    return {s: sum(1 for i in issues if i["severity"] == s) for s in ("critical", "warning", "info")}
