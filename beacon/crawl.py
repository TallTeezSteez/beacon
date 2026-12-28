"""Reads a live website into Beacon's own folder, so the same checks run on any site by its address.

Beacon says who it is (the client name "Beacon"), obeys the site's robots.txt, waits between pages, reads a
set number of pages at most, and stops when the site says no. It never dresses up as a browser. (One test in
extra.py does use other names, on purpose and in the open: to see whether the site's firewall turns AI crawlers
away, it asks for the home page once under each of three AI crawlers' names.)

What it keeps, under data/<site>/mirror/:
  <page>.html                          each page's HTML as the server sent it: what a crawler that runs no
                                       scripts sees, which is what most AI crawlers see
  robots.txt, llms.txt, sitemap.xml    sitemap.xml is every sitemap the site lists, folded into one file
  _crawl.json                          per page: its address, answer code, time, redirects and headers

Ideas from OpenSEO's crawler (MIT): a site that turns the crawler away is reported as "blocked", not broken;
repeated refusals end the read early; a read that stopped early says so instead of guessing about the rest.
"""
import collections
import datetime
import http.client
import json
import re
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from .extra import BEACON_AGENT, parse_robots, robots_allows
from .page import read_page
from .site import is_address, name_of_path

AGENT = BEACON_AGENT
MAX_PAGES = 200          # pages read at most; a site's beacon.json can set "max_pages"
PAUSE = 0.3              # seconds between pages
BODY_CAP = 3_000_000     # bytes kept of one answer
REFUSED = {401, 403, 429}
MAX_SITEMAP_FILES = 12
MAX_SITEMAP_ADDRESSES = 5000


class Refused(SystemExit):
    """The site said no. Beacon stops and says so in plain words."""


class _NoFollow(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoFollow)


def fetch(url, timeout=20):
    """One request; redirects are not followed. Status 0 means the server did not answer."""
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip", "Accept": "text/html,*/*;q=0.8"})
    t0 = time.perf_counter()
    try:
        with _opener.open(req, timeout=timeout) as r:
            status, headers, body = r.status, r.headers, r.read(BODY_CAP)
    except urllib.error.HTTPError as e:
        status, headers = e.code, e.headers
        try:
            body = e.read(BODY_CAP)
        except OSError:
            body = b""
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as e:
        return {"url": url, "status": 0, "headers": {}, "body": b"", "ms": 0, "location": None, "error": str(getattr(e, "reason", e))}
    ms = round((time.perf_counter() - t0) * 1000)
    h = {k.lower(): v for k, v in headers.items()}
    if h.get("content-encoding", "").lower() == "gzip" or body[:2] == b"\x1f\x8b":
        try:
            body = zlib.decompressobj(47).decompress(body, BODY_CAP)  # 47: gzip or zlib, and a cut-off answer still reads
        except zlib.error:
            pass
    return {"url": url, "status": status, "headers": h, "body": body, "ms": ms, "location": h.get("location")}


def follow(url, limit=5):
    """Fetches an address and follows its redirects by hand. Returns (the last answer, the addresses hopped through)."""
    hops = []
    while True:
        r = fetch(url)
        if 300 <= r["status"] < 400 and r["location"] and len(hops) < limit:
            nxt = urllib.parse.urljoin(url, r["location"])
            if nxt == url or nxt in hops:
                r["loop"] = True
                return r, hops
            hops.append(url)
            url = nxt
            continue
        return r, hops


def text_of(r):
    m = re.search(r"charset=([\w-]+)", r["headers"].get("content-type", ""), re.I)
    try:
        return r["body"].decode(m.group(1) if m else "utf-8", "replace")
    except LookupError:
        return r["body"].decode("utf-8", "replace")


def _is_html(r):
    return "html" in r["headers"].get("content-type", "").lower() or r["body"][:200].lstrip().lower().startswith((b"<!doctype html", b"<html"))


def _turned_away(r):
    if r["status"] in REFUSED:
        return True
    h = r["headers"]
    return bool(h.get("cf-mitigated")) or (r["status"] == 503 and b"Just a moment" in r["body"][:3000])


def resolve(address):
    """Where an address really lives: follows the home page's redirects (http to https, with or without www)
    and returns the start of the address, such as https://www.example.com."""
    address = address.strip()
    if not is_address(address):
        address = "https://" + address
    parts = urllib.parse.urlsplit(address)
    if not parts.netloc or "." not in parts.netloc:
        raise SystemExit(f"\"{address}\" is not a website address. It should look like example.com.")
    r, _ = follow(f"{parts.scheme}://{parts.netloc}/")
    if r["status"] == 0:
        raise SystemExit(f"{parts.netloc} did not answer ({r.get('error', 'no reply')}). Check the address.")
    final = urllib.parse.urlsplit(r["url"])
    return f"{final.scheme}://{final.netloc.lower()}"


def _sitemaps(site, listed, same):
    """Every page address in the site's sitemaps, as (address, last-changed) pairs. A sitemap of sitemaps is opened one level."""
    todo = collections.deque(listed or [site.url + "/sitemap.xml"])
    entries, opened = [], 0
    while todo and opened < MAX_SITEMAP_FILES and len(entries) < MAX_SITEMAP_ADDRESSES:
        r = fetch(todo.popleft())
        opened += 1
        if r["status"] != 200 or _is_html(r):
            continue
        xml = text_of(r)
        for inner in re.findall(r"<sitemap>\s*<loc>\s*(.*?)\s*</loc>", xml, re.S):
            todo.append(inner.replace("&amp;", "&"))
        for loc, mod in re.findall(r"<url>\s*<loc>\s*(.*?)\s*</loc>(?:.*?<lastmod>\s*(.*?)\s*</lastmod>)?.*?</url>", xml, re.S):
            loc = loc.replace("&amp;", "&")
            if same(loc):
                entries.append((loc, mod))
        time.sleep(PAUSE)
    return entries[:MAX_SITEMAP_ADDRESSES]


def crawl(site, say=print):
    """Reads the live site into its mirror folder and returns what it saw. The old copy is replaced only when the read worked."""
    host = site.host().removeprefix("www.")
    same = lambda u: urllib.parse.urlsplit(u).netloc.lower().removeprefix("www.") == host
    cap = int(site.config.get("max_pages", MAX_PAGES))
    say(f"  reading {site.host()}, up to {cap} pages")

    home, home_hops = follow(site.url + "/")
    if home["status"] == 0:
        raise SystemExit(f"{site.host()} did not answer ({home.get('error', 'no reply')}).")
    if _turned_away(home):
        raise Refused(f"{site.host()} turned Beacon away (answer {home['status']}). Beacon says honestly that it is a checker and "
                      "never pretends to be a browser, so it stops here. If this is your site, let the \"Beacon\" client through "
                      "your host's bot protection and try again. Other crawlers may be meeting the same wall.")
    if home["status"] >= 400 or home.get("loop"):
        raise SystemExit(f"{site.host()}'s home page answers {'with a redirect loop' if home.get('loop') else home['status']}, so there is nothing to check yet.")
    robots = fetch(site.url + "/robots.txt")
    robots_text = text_of(robots) if robots["status"] == 200 and not _is_html(robots) else ""
    groups, listed, _ = parse_robots(robots_text)
    allowed = lambda u: robots_allows(groups, "Beacon", urllib.parse.urlsplit(u).path or "/")
    if not allowed(site.url + "/"):
        raise Refused(f"{site.host()}'s robots.txt asks crawlers like Beacon to stay out of the whole site, so Beacon did. "
                      "If that rule covers every crawler, search engines are being kept out too.")
    entries = _sitemaps(site, [u for u in listed if same(u)], same)
    llms = fetch(site.url + "/llms.txt")

    new = site.built.with_name("mirror.new")
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    if robots_text:
        (new / "robots.txt").write_text(robots_text, encoding="utf-8", newline="\n")
    if llms["status"] == 200 and not _is_html(llms):
        (new / "llms.txt").write_text(text_of(llms), encoding="utf-8", newline="\n")
    if entries:
        rows = "".join(f"<url><loc>{loc.replace('&', '&amp;')}</loc>{f'<lastmod>{mod}</lastmod>' if mod else ''}</url>\n" for loc, mod in entries)
        (new / "sitemap.xml").write_text(f"<urlset>\n{rows}</urlset>\n", encoding="utf-8", newline="\n")

    queue, seen = collections.deque(), set()

    def push(u):
        try:
            u = urllib.parse.urldefrag(u)[0].split("?")[0]
            ours = u.startswith(("http://", "https://")) and same(u) and name_of_path(urllib.parse.urlsplit(u).path) is not None
        except ValueError:
            return  # a link too broken to read as an address
        if ours and u not in seen:
            seen.add(u)
            queue.append(u)

    push(site.url + "/")
    for loc, _ in entries:
        push(loc)

    pages, broken, redirects, blocked = {}, {}, {}, {}
    refusals, skipped, stopped, first = 0, 0, "", True
    while queue:
        if len(pages) >= cap:
            stopped = "page limit"
            break
        url = queue.popleft()
        if not allowed(url):
            skipped += 1
            continue
        at_home = first
        if first:
            r, hops, first = home, home_hops, False
        else:
            time.sleep(PAUSE)
            r, hops = follow(url)
        asked = urllib.parse.urlsplit(url).path or "/"
        final = r["url"]
        if hops:
            redirects[asked] = final
        if not same(final):
            continue  # the address leads to another website
        name = "index" if at_home else name_of_path(urllib.parse.urlsplit(final).path)  # the home page is "index" wherever it lands
        if name is None:
            continue
        if _turned_away(r):
            refusals += 1
            blocked[name] = r["status"]
            if refusals >= 3:
                stopped = "the site started refusing"
                break
            continue
        refusals = 0
        if r["status"] == 0 or r["status"] >= 400 or r.get("loop"):
            broken[name_of_path(asked) or name] = "a redirect loop" if r.get("loop") else r["status"] or "no answer"
            continue
        if not _is_html(r) or name in pages:
            continue
        text = text_of(r)
        target = new / f"{name}.html"
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
        except OSError:
            continue  # a name this computer can't store
        h = r["headers"]
        pages[name] = {"url": final, "status": r["status"], "ms": r["ms"], "hops": hops, "x_robots": h.get("x-robots-tag", ""),
                       "compressed": h.get("content-encoding", ""), "kb": round(len(r["body"]) / 1024)}
        for href in read_page(text).links:
            try:
                push(urllib.parse.urljoin(final, href.strip()))
            except ValueError:
                pass
        if len(pages) % 25 == 0:
            say(f"  {len(pages)} pages read")

    facts = {"read_at": datetime.datetime.now().isoformat(timespec="minutes"), "pages": pages, "broken": broken, "redirects": redirects,
             "blocked": blocked, "skipped_by_robots": skipped, "stopped": stopped, "left_unread": len(queue) if stopped else 0,
             "page_limit": cap, "in_sitemaps": len(entries)}
    (new / "_crawl.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    shutil.rmtree(site.built, ignore_errors=True)
    new.rename(site.built)
    site.crawl = facts
    say(f"  read {len(pages)} page{'s' if len(pages) != 1 else ''}" + (f"; stopped early: {stopped}, {facts['left_unread']} addresses left unread" if stopped else ""))
    return facts
