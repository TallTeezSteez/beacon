"""Gathers a site's traction numbers from free public sources. No account, no key, no subscription.

  downloads   every installer on the public release pages and how often it was fetched        (GitHub)
  traffic     visits to those release pages over the last 14 days                              (GitHub, via `gh`)
  keywords    what people type around each page, from three search engines' suggestions,
              and whether the page already uses those words                                    (Google, Bing, DuckDuckGo)
  questions   the questions people type around each page, from the same suggestions,
              and whether a heading on the page already asks them                              (Google, Bing, DuckDuckGo)
  ranks       where the site shows up for each page's first starting phrases                   (DuckDuckGo results)
  mentions    posts and issues elsewhere that name the site's address                          (Hacker News, Bluesky, GitHub)
  weight      how heavy each page is to open, and how fast the live server answers             (the built files)

Outside services get a plain client name and only public things: repo names, the site's public address,
and the search phrases in the site's `seeds`. One exception, on purpose: release-page visits are private to
the repo's owner, so that part asks GitHub through the `gh` program with the sign-in already on this PC.
Beacon never sees, stores or sends that sign-in itself. Each part fails on its own: one source being down never
stops the rest.
"""
import datetime
import json
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; traction-check)"}
STOP = {"a", "an", "and", "app", "apps", "best", "for", "free", "how", "in", "is", "of", "on", "the", "to", "with", "vs", "what"}
ASK = ("how", "what", "why", "is", "can")  # put in front of a starting phrase to draw out the questions people type
QUESTION_WORDS = {"who", "what", "why", "how", "when", "where", "is", "can", "does", "do", "are", "should", "which", "will"}


def _get(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def _json(url):
    return json.loads(_get(url).decode("utf-8", "replace"))


def _today():
    return datetime.date.today().isoformat()


def downloads(site):
    rows = []
    for page, repo in site.releases.items():
        for rel in _json(f"https://api.github.com/repos/{site.owner}/{repo}/releases?per_page=100"):
            for a in rel["assets"]:
                m = re.search(r"\.(exe|msi|dmg|zip|appimage|deb|pkg)$", a["name"], re.I)
                if not m:
                    continue  # update feeds and block maps are not people downloading
                kind = m.group(1).lower()
                rows.append({"page": page, "version": rel["tag_name"].lstrip("v"), "released": rel["published_at"][:10],
                             "platform": "mac" if kind in ("dmg", "pkg") else "linux" if kind in ("appimage", "deb") else "windows",
                             "file": a["name"], "downloads": a["download_count"]})
    return rows


def traffic(site):
    """Views and clones of each public release page, day by day. GitHub keeps only 14 days, so every
    run's rows are kept in the snapshots. Needs the `gh` program signed in; skipped quietly without it."""
    if not shutil.which("gh") or not site.releases:
        return []
    rows = []
    for page, repo in site.releases.items():
        for kind in ("views", "clones"):
            r = subprocess.run(["gh", "api", f"repos/{site.owner}/{repo}/traffic/{kind}"], capture_output=True, text=True, encoding="utf-8")
            if r.returncode:
                continue
            for d in json.loads(r.stdout).get(kind, []):
                rows.append({"page": page, "day": d["timestamp"][:10], "kind": kind, "count": d["count"], "people": d["uniques"]})
    return rows


def _suggest(engine, phrase):
    q = urllib.parse.quote(phrase)
    if engine == "google":
        return _json(f"https://suggestqueries.google.com/complete/search?client=firefox&hl=en&gl=us&q={q}")[1]
    if engine == "bing":
        return _json(f"https://api.bing.com/osjson.aspx?query={q}&mkt=en-US")[1]
    return _json(f"https://duckduckgo.com/ac/?q={q}&type=list")[1]


def keywords(site, pages):
    rows = []
    engines = ["google", "bing", "duckduckgo"]  # one that refuses or goes quiet is dropped for the rest of the run
    for page, seeds in site.seeds.items():
        p = pages.get(page)
        if p is None:
            continue
        on_page = set(re.findall(r"[a-z0-9]+", (p.visible + " " + p.title + " " + (p.desc or "")).lower()))
        has = lambda w: w in on_page or w + "s" in on_page or (w.endswith("s") and w[:-1] in on_page)
        found = {}  # phrase -> {seed, engines}
        for seed in seeds:
            found.setdefault(seed, {"seed": seed, "engines": set(), "kind": "starting phrase"})
            for engine in list(engines):
                try:
                    got = _suggest(engine, seed)
                except urllib.error.URLError:
                    engines.remove(engine)
                    got = []
                except (ValueError, IndexError, KeyError, TypeError):
                    got = []
                for phrase in got:
                    phrase = " ".join(str(phrase).lower().split())
                    if phrase and phrase != seed:
                        found.setdefault(phrase, {"seed": seed, "engines": set(), "kind": "suggested"})["engines"].add(engine)
                time.sleep(0.15)
        for phrase, f in found.items():
            words = [w for w in re.findall(r"[a-z0-9]+", phrase) if w not in STOP]
            share = round(100 * sum(1 for w in words if has(w)) / len(words)) if words else 0
            rows.append({"page": page, "phrase": phrase, "seed": f["seed"], "kind": f["kind"],
                         "engines": len(f["engines"]), "from": ", ".join(sorted(f["engines"])),
                         "missing": ", ".join(w for w in words if not has(w)),
                         "on_page": "yes" if share == 100 else "partly" if share >= 50 else "no"})
    return rows


def questions(site, pages, per_page=2):
    """Questions people type around each page: the search engines' suggestions for "how ...", "what ...",
    "why ...", "is ..." and "can ..." put in front of the page's first starting phrases. An AI assistant breaks
    one question into several smaller searches like these, and quotes the pages that answer them. Each row
    says whether a heading on the page already asks the question, and which of its words the page never uses."""
    rows = []
    engines = ["google", "bing", "duckduckgo"]  # one that refuses or goes quiet is dropped for the rest of the run
    for page, seeds in site.seeds.items():
        p = pages.get(page)
        if p is None:
            continue
        on_page = set(re.findall(r"[a-z0-9]+", (p.visible + " " + p.title).lower()))
        heads = [set(re.findall(r"[a-z0-9]+", t.lower())) for lvl, t in p.heading_texts if lvl in (2, 3)]
        within = lambda w, words: w in words or w + "s" in words or (w.endswith("s") and w[:-1] in words)
        found = {}  # question -> {seed, engines}
        for seed in seeds[:per_page]:
            for ask in ASK:
                for engine in list(engines):
                    try:
                        got = _suggest(engine, f"{ask} {seed}")
                    except urllib.error.URLError:
                        engines.remove(engine)
                        got = []
                    except (ValueError, IndexError, KeyError, TypeError):
                        got = []
                    for phrase in got:
                        phrase = " ".join(str(phrase).lower().split())
                        if phrase.split(" ")[0] in QUESTION_WORDS and len(phrase.split()) >= 3:
                            found.setdefault(phrase, {"seed": seed, "engines": set()})["engines"].add(engine)
                    time.sleep(0.15)
        for phrase, f in found.items():
            words = [w for w in re.findall(r"[a-z0-9]+", phrase) if w not in STOP and w not in QUESTION_WORDS]
            if not words:
                continue
            asked = any(sum(1 for w in words if within(w, h)) / len(words) >= 0.6 for h in heads)
            rows.append({"page": page, "question": phrase, "seed": f["seed"], "engines": len(f["engines"]),
                         "from": ", ".join(sorted(f["engines"])), "heading": "yes" if asked else "no",
                         "missing": ", ".join(w for w in words if not within(w, on_page))})
    return rows


def ranks(site, per_page=2):
    """Where the site shows up for each page's first starting phrases, read from DuckDuckGo's plain results
    page (roughly Bing's ranking). Off unless the site's beacon.json says "rank_check": true, because the
    search engine often turns automated questions away; when it does, the check stops at once for the day.
    The site-scout helper does this job better, with real searches."""
    rows = []
    host = site.host()
    for page, seeds in site.seeds.items():
        for phrase in seeds[:per_page]:
            try:
                html = _get("https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(phrase)).decode("utf-8", "replace")
            except urllib.error.URLError:
                return rows
            results = []
            for href in re.findall(r'class="result__a"[^>]*href="([^"]+)"', html):
                if "duckduckgo.com/y.js" in href:
                    continue  # an ad
                m = re.search(r"[?&]uddg=([^&]+)", href)
                results.append(urllib.parse.unquote(m.group(1)) if m else href)
            if not results:
                return rows  # a challenge page: try again another day
            spot = next((i + 1 for i, u in enumerate(results) if host and host in u), None)
            rows.append({"page": page, "phrase": phrase, "position": spot or "", "shown": "yes" if spot else "not in the first results",
                         "first": ", ".join(urllib.parse.urlparse(u).netloc.removeprefix("www.") for u in results[:3])})
            time.sleep(1.5)
    return rows


def mentions(site):
    """Posts and issues elsewhere that contain the site's address."""
    host = site.host()
    if not host:
        return []
    rows = []
    q = urllib.parse.quote(f'"{host}"')
    try:
        for h in _json(f"https://hn.algolia.com/api/v1/search?query={q}&tags=story").get("hits", []):
            rows.append({"where": "Hacker News", "title": h.get("title") or "", "address": f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                         "when": (h.get("created_at") or "")[:10]})
    except (urllib.error.URLError, ValueError):
        pass
    try:
        for post in _json(f"https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?q={urllib.parse.quote(host)}&limit=25").get("posts", []):
            rec = post.get("record", {})
            rows.append({"where": "Bluesky", "title": (rec.get("text") or "")[:120], "address": post.get("uri", ""), "when": (rec.get("createdAt") or "")[:10]})
    except (urllib.error.URLError, ValueError):
        pass
    try:
        for it in _json(f"https://api.github.com/search/issues?q={q}").get("items", []):
            if site.owner and f"/{site.owner}/" in it.get("html_url", ""):
                continue  # the owner's own repos don't count as someone else talking
            rows.append({"where": "GitHub", "title": it.get("title", "")[:120], "address": it.get("html_url", ""), "when": (it.get("created_at") or "")[:10]})
    except (urllib.error.URLError, ValueError):
        pass
    return rows


def weight(site, live=True):
    if site.remote:  # only the HTML is copied from a live site, so only its size and the server's answer time are known
        return [{"page": n, "html_kb": f.get("kb", 0), "server_answer_ms": f.get("ms", "")}
                for n, f in sorted(site.crawl.get("pages", {}).items()) if n not in site.skip]
    size = lambda rel: (site.built / rel.split("?")[0].lstrip("/")).stat().st_size if (site.built / rel.split("?")[0].lstrip("/")).is_file() else 0
    styles = sum(f.stat().st_size for f in site.built.glob("*.css"))
    fonts = sum(f.stat().st_size for f in (site.built / "fonts").glob("*.woff2")) if (site.built / "fonts").is_dir() else 0
    rows = []
    for f in site.page_files():
        if site.page_name(f) in site.skip:
            continue
        html = f.read_text(encoding="utf-8")
        eager, lazy = set(), set()  # a picture used twice is fetched once
        for tag in re.findall(r"<img\b[^>]*>", html):
            src = re.search(r'src="([^"]+)"', tag)
            if not src or re.match(r"(?:[a-z]+:|//)", src.group(1)):
                continue
            (lazy if 'loading="lazy"' in tag else eager).add(site.inside(site.page_name(f), src.group(1).split("?")[0]))
        first = sum(size(x) for x in eager)
        ms = ""
        if live and site.url:
            try:
                t0 = time.perf_counter()
                _get(site.url_of(site.page_name(f)))
                ms = round((time.perf_counter() - t0) * 1000)
            except urllib.error.URLError:
                pass
        kb = lambda n: round(n / 1024)
        rows.append({"page": site.page_name(f), "html_kb": kb(len(html.encode())), "styles_kb": kb(styles), "fonts_kb": kb(fonts),
                     "first_pictures_kb": kb(first), "later_pictures_kb": kb(sum(size(x) for x in lazy - eager)),
                     "first_load_kb": kb(len(html.encode()) + styles + fonts + first), "server_answer_ms": ms})
    return rows


def gather(site, pages, say=print):
    """Runs every part and returns one dictionary. A part that fails comes back empty with a note."""
    out, notes = {"day": _today()}, []
    parts = [("downloads", lambda: downloads(site)), ("traffic", lambda: traffic(site)), ("keywords", lambda: keywords(site, pages)),
             ("questions", lambda: questions(site, pages)),
             ("ranks", lambda: ranks(site) if site.config.get("rank_check") else []), ("mentions", lambda: mentions(site)), ("weight", lambda: weight(site))]
    for name, run in parts:
        try:
            out[name] = run()
        except (urllib.error.URLError, ValueError, KeyError, OSError) as err:
            out[name] = []
            notes.append(f"{name}: the source did not answer ({err})")
        say(f"  {name}: {len(out[name])} rows")
    out["notes"] = notes
    return out
