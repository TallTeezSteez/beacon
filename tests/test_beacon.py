"""Beacon's own checks:  python -m unittest discover -s tests   (from the beacon folder)

Builds two tiny sites in a temporary folder, one clean and one broken on purpose, and proves that the
clean one passes and that every break is caught under the right name. No network is used.
"""
import json
import pathlib
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from beacon import audit, extra, numbers, store  # noqa: E402
from beacon.page import read_pages  # noqa: E402
from beacon.site import Site  # noqa: E402

ADDRESS = "https://example.test"
WORDS = " ".join(["Beacon checks a small website and says in plain words what would hurt it in search."] * 40)


def page(name, title, desc, body, head="", ld=None):
    url = ADDRESS + ("/" if name == "index" else f"/{name}")
    ld = ld if ld is not None else {"@context": "https://schema.org", "@graph": [
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": ADDRESS + "/"},
                                                           {"@type": "ListItem", "position": 2, "name": title, "item": url}]}]}
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{ADDRESS}/share.png"><meta name="twitter:card" content="summary_large_image">
<meta name="author" content="Example Team">
<script type="application/ld+json">{json.dumps(ld)}</script>{head}
</head><body><h1>{title}</h1><p>{title}: {WORDS[:150]}</p>{body}
<h2>What is it?</h2><p>{WORDS}</p><h2>Is it free?</h2><p>Yes.</p>
<h3>How it is measured</h3><p>It reads 75 rules and 3 sources in about 2 seconds.</p>
<h2>How does it compare?</h2>
<table><tr><th>Option</th><th>Best for</th><th>Rules</th></tr>
<tr><td>Example</td><td>Small sites</td><td>75</td></tr>
<tr><td>Other tool</td><td>Large sites</td><td>40</td></tr></table>
<a href="./">Home</a> <a href="about">About the tool</a> <a href="guide">The guide</a></body></html>"""


HOME_LD = {"@context": "https://schema.org", "@graph": [
    {"@type": "Organization", "name": "Example", "url": ADDRESS + "/", "logo": ADDRESS + "/share.png", "sameAs": ["https://example.org/x"]},
    {"@type": "WebSite", "name": "Example", "url": ADDRESS + "/"},
    {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": "Is it free?", "acceptedAnswer": {"@type": "Answer", "text": "Yes."}}]}]}
DESC = "A small website used to prove that Beacon's checks work, with enough words in this description to pass."


def make_site(folder, breaks=False):
    folder = pathlib.Path(folder)
    (folder / "share.png").write_bytes(b"png")
    (folder / "pic.webp").write_bytes(b"webp")
    pages = {
        "index": page("index", "Example: a small site for testing Beacon", DESC, '<img src="pic.webp" alt="A picture" width="10" height="10">', ld=HOME_LD),
        "about": page("about", "About the Example testing site", DESC.replace("small", "little"), ""),
        "guide": page("guide", "The guide to the Example site", DESC.replace("small", "short"), ""),
    }
    robots = f"User-agent: *\nAllow: /\n\nSitemap: {ADDRESS}/sitemap.xml\n"
    llms = f"# Example\n\n> A small site for testing.\n\n- [About]({ADDRESS}/about): about it\n- [Guide]({ADDRESS}/guide): the guide\n"
    if breaks:
        pages["about"] = pages["about"].replace("<title>About the Example testing site</title>", "")           # missing-title
        pages["guide"] = (pages["guide"]
                          .replace('<a href="about">About the tool</a>', '<a href="nope">click here</a> <a href="about#gone">x</a>')  # broken link, generic text, broken anchor
                          .replace("</body>", '<img src="lost.webp"><h1>Second</h1><a href="http://localhost:3000/">dev</a></body>')  # missing file, no alt, no size, 2 h1, unsafe
                          .replace('<meta name="twitter:card" content="summary_large_image">', ""))                                    # share tag missing
        pages["index"] = pages["index"].replace('"text": "Yes."', '"text": "Only on Tuesdays."')                 # FAQ not visible
        robots = ("User-agent: GPTBot\nDisallow: /\n\nUser-agent: OAI-SearchBot\nDisallow: /\n\n"            # training crawler shut out, answer crawler shut out
                  "User-agent: *\nAllow: /\nBogus line\n")                                                     # syntax, no sitemap
        llms = "<html>not text</html>"                                                                           # invalid llms.txt
    for name, html in pages.items():
        (folder / f"{name}.html").write_text(html, encoding="utf-8")
    locs = "".join(f"<url><loc>{ADDRESS}{'/' if n == 'index' else '/' + n}</loc><lastmod>2026-01-01</lastmod></url>" for n in pages)
    (folder / "sitemap.xml").write_text(f"<urlset>{locs}</urlset>", encoding="utf-8")
    (folder / "robots.txt").write_text(robots, encoding="utf-8")
    (folder / "llms.txt").write_text(llms, encoding="utf-8")
    (folder / "beacon.json").write_text(json.dumps({"name": "Example", "seeds": {"about": ["testing site"]}}), encoding="utf-8")
    return Site(folder)


class Checks(unittest.TestCase):
    def test_clean_site_passes(self):
        with tempfile.TemporaryDirectory() as d:
            site = make_site(d)
            self.assertEqual(site.url, ADDRESS)
            _, issues = audit.audit(site)
            self.assertEqual([(i["kind"], i["page"], i["detail"]) for i in issues], [])

    def test_every_break_is_caught(self):
        with tempfile.TemporaryDirectory() as d:
            _, issues = audit.audit(make_site(d, breaks=True))
            found = {(i["kind"], i["page"]) for i in issues}
            for want in [("missing-title", "about"), ("broken-internal-link", "guide"), ("broken-anchor", "guide"), ("missing-file", "guide"),
                         ("images-missing-alt", "guide"), ("image-no-size", "guide"), ("multiple-h1", "guide"), ("unsafe-link", "guide"),
                         ("generic-link-text", "guide"), ("share-tags-missing", "guide"), ("faq-not-visible", "index"),
                         ("ai-crawler-blocked", "robots.txt"), ("ai-training-blocked", "robots.txt"), ("robots-syntax", "robots.txt"), ("robots-no-sitemap", "robots.txt"), ("llms-invalid", "llms.txt")]:
                self.assertIn(want, found)
            self.assertTrue(audit.counts(issues)["critical"] >= 5)
            blocked = {i["detail"].split(" ")[0]: i["kind"] for i in issues if i["page"] == "robots.txt" and "blocked" in i["kind"]}
            self.assertEqual(blocked, {"OAI-SearchBot": "ai-crawler-blocked", "GPTBot": "ai-training-blocked"})  # only the answer crawler is serious

    def test_every_rule_has_plain_words(self):
        for kind, (severity, means, fix) in audit.RULES.items():
            self.assertIn(severity, ("critical", "warning", "info"), kind)
            self.assertTrue(means and fix, kind)

    def test_robots_longest_match(self):
        groups, sitemaps, problems = extra.parse_robots("User-agent: *\nDisallow: /private\nAllow: /private/open\n\nUser-agent: GPTBot\nDisallow: /\n")
        self.assertEqual(problems, [])
        self.assertTrue(extra.robots_allows(groups, "Bingbot", "/"))
        self.assertFalse(extra.robots_allows(groups, "Bingbot", "/private/x"))
        self.assertTrue(extra.robots_allows(groups, "Bingbot", "/private/open/x"))
        self.assertFalse(extra.robots_allows(groups, "GPTBot", "/"))

    def test_guard_catches_a_lost_title(self):
        with tempfile.TemporaryDirectory() as d:
            site = make_site(d)
            pages = read_pages(site)
            store.accept(site, store.page_facts(pages, site))
            html = (pathlib.Path(d) / "about.html").read_text(encoding="utf-8")
            (pathlib.Path(d) / "about.html").write_text(html.replace("<title>About the Example testing site</title>", "").replace('"@type": "BreadcrumbList"', '"@type": "Thing"'), encoding="utf-8")
            serious, small, _ = store.drift(site, read_pages(site))
            self.assertTrue(any("title was removed" in s for s in serious))
            self.assertTrue(any("BreadcrumbList" in s for s in serious))

    def test_correct_sites_are_not_called_broken(self):
        """Shapes that are right, and that an early version wrongly called serious."""
        with tempfile.TemporaryDirectory() as d:
            site = make_site(d)
            folder = pathlib.Path(d)
            (folder / "blog").mkdir()
            (folder / "blog" / "index.html").write_text("<!doctype html><title>Blog</title>", encoding="utf-8")
            (folder / "my pic.webp").write_bytes(b"webp")
            ld = {"@context": "https://schema.org", "@graph": [
                {"@type": "BreadcrumbList", "itemListElement": [
                    {"@type": "ListItem", "position": 1, "item": {"@id": ADDRESS + "/", "name": "Home"}},      # the name sits inside "item"
                    {"@type": "ListItem", "position": 2, "name": "Guide"}]},
                {"@type": "FAQPage", "mainEntity": {"@type": "Question", "name": "Is it free?",              # one question, not a list
                                                    "acceptedAnswer": {"@type": "Answer", "text": "Yes."}}}]}
            html = page("guide", "The guide to the Example site", DESC.replace("small", "short"),
                        '<a href="blog/">The blog</a> <a href="/api/status">Status</a> <img src="my%20pic.webp" alt="A picture" width="1" height="1">', ld=ld)
            (folder / "guide.html").write_text(html, encoding="utf-8")
            (folder / "robots.txt").write_bytes(b"\xef\xbb\xbf" + f"User-agent: *\nAllow: /\n\nSitemap: {ADDRESS}/sitemap.xml\n".encode())  # saved with a hidden mark
            _, issues = audit.audit(site)
            self.assertEqual([(i["kind"], i["page"], i["detail"]) for i in issues if i["severity"] == "critical"], [])

    def test_pages_in_subfolders_are_read(self):
        with tempfile.TemporaryDirectory() as d:
            site = make_site(d)
            folder = pathlib.Path(d)
            for sub in ("blog/tips", "src", "node_modules/x", ".cache", "drafts"):
                (folder / sub).mkdir(parents=True)
            (folder / "beacon.json").write_text(json.dumps({"name": "Example", "skip_folders": ["drafts"]}), encoding="utf-8")
            site = Site(folder)
            for stray in ("src/index.html", "node_modules/x/a.html", ".cache/b.html", "drafts/c.html"):
                (folder / stray).write_text("<title>Not a page</title>", encoding="utf-8")
            html = lambda name, body: page(name, f"The {name} page of the Example site", DESC, body).replace('href="./"', 'href="/"').replace('href="about"', 'href="/about"').replace('href="guide"', 'href="/guide"')
            (folder / "blog" / "index.html").write_text(html("blog", '<a href="first">First</a> <img src="../pic.webp" alt="A" width="1" height="1">'), encoding="utf-8")
            (folder / "blog" / "first.html").write_text(html("blog/first", '<a href="tips/second#top">Second</a> <a href="nope">Gone</a> <img src="lost.webp" alt="A" width="1" height="1">'), encoding="utf-8")
            (folder / "blog" / "tips" / "second.html").write_text(html("blog/tips/second", '<a href="../first">First</a><p id="top">Hi</p>'), encoding="utf-8")
            self.assertEqual([site.page_name(f) for f in site.page_files()], ["about", "blog/first", "blog", "blog/tips/second", "guide", "index"])
            _, issues = audit.audit(site)
            found = {(i["kind"], i["page"], i["detail"]) for i in issues if i["kind"] in ("broken-internal-link", "broken-anchor", "missing-file", "broken-page")}
            self.assertEqual(found, {("broken-internal-link", "blog/first", 'href="nope" has no page behind it'),
                                     ("missing-file", "blog/first", '"lost.webp" is not in the site')})

    def test_empty_user_agent_line_is_flagged(self):
        _, _, problems = extra.parse_robots("User-agent:\nDisallow: /\n")
        self.assertTrue(any("names no crawler" in p for p in problems))

    def test_look_leaves_the_site_folder_alone(self):
        from beacon import cli
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
            store.DATA = pathlib.Path(data)  # keep the test's snapshot out of the real memory
            try:
                site = make_site(d)
                before = sorted(p.name for p in pathlib.Path(d).iterdir())
                self.assertEqual(cli.run_check(site, look=True, say=lambda *_: None), 0)
                self.assertEqual(sorted(p.name for p in pathlib.Path(d).iterdir()), before)
                self.assertEqual(cli.run_check(site, say=lambda *_: None), 0)
                self.assertTrue((pathlib.Path(d) / "beacon-baseline.json").exists())
            finally:
                store.DATA = store.HOME / "data"

    def test_second_dashboard_takes_another_port(self):
        from beacon import server
        where = {"port": 0}
        first = server.Server(("127.0.0.1", 0), server.make_handler("t", where))
        try:
            port = first.server_address[1]
            with self.assertRaises(OSError):
                server.Server(("127.0.0.1", port), server.make_handler("t", {"port": port}))
        finally:
            first.server_close()

    def test_dashboard_needs_the_token_and_the_right_name(self):
        import threading
        import urllib.error
        import urllib.request
        from beacon import server
        where = {"port": 0}
        httpd = server.Server(("127.0.0.1", 0), server.make_handler("secret", where))
        where["port"] = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{where['port']}"

        def status(path, headers=None):
            try:
                with urllib.request.urlopen(urllib.request.Request(base + path, headers=headers or {}), timeout=5) as r:
                    return r.status
            except urllib.error.HTTPError as e:
                return e.code
        try:
            self.assertEqual(status("/"), 200)                                                   # the page itself holds no data
            self.assertEqual(status("/api/state"), 403)                                          # no token
            self.assertEqual(status("/api/state", {"X-Beacon-Token": "wrong"}), 403)
            self.assertEqual(status("/api/state", {"X-Beacon-Token": "secret", "Host": "evil.test"}), 403)
            self.assertEqual(status("/api/state", {"X-Beacon-Token": "secret"}), 200)
            self.assertEqual(status("/../run.py"), 404)                                          # nothing outside the web folder
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_page_weight_counts_a_repeated_picture_once(self):
        with tempfile.TemporaryDirectory() as d:
            site = make_site(d)
            html = (pathlib.Path(d) / "index.html").read_text(encoding="utf-8")
            (pathlib.Path(d) / "pic.webp").write_bytes(b"x" * 4096)
            (pathlib.Path(d) / "index.html").write_text(html.replace("</body>", '<img src="pic.webp" loading="lazy" alt="again" width="1" height="1">' * 3 + "</body>"), encoding="utf-8")
            row = next(r for r in numbers.weight(site, live=False) if r["page"] == "index")
            self.assertEqual(row["first_pictures_kb"], 4)
            self.assertEqual(row["later_pictures_kb"], 0)


# ---------- a live site, read by its address (served from this computer; nothing leaves it)

LIVE_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{title}</title><meta name="description" content="{desc}"></head><body><h1>{title}</h1><p>{words}</p>{body}</body></html>"""


def live_site(refuse=False):
    """A tiny website on 127.0.0.1. Returns (server, address, the list of (path, client name) it was asked for)."""
    import http.server
    import threading
    asked = []
    pages = {
        "/": ("Home of the live test site", '<a href="/about">About it</a> <a href="blog/post">A post</a> <a href="/gone">Gone</a> '
                                            '<a href="/old">Old</a> <a href="/app">The app</a> <a href="/pic.png">A picture</a> <img src="/pic.png" alt="x">'),
        "/about": ("About the live test site", '<a href="/">Home</a>'),
        "/blog/post": ("A post on the live test site", '<a href="../about">About it</a> <a href="/">Home</a>'),
    }

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            asked.append((self.path, self.headers.get("User-Agent", "")))
            base = f"http://127.0.0.1:{self.server.server_address[1]}"
            code, kind, body, extra_headers = 404, "text/html; charset=utf-8", "<html><body>Not found</body></html>", {}
            if refuse:
                code, body = 403, "<html><body>Access denied</body></html>"
            elif self.path in pages:
                title, links = pages[self.path]
                code, body = 200, LIVE_PAGE.format(title=title, desc=DESC, words=WORDS, body=links)
            elif self.path == "/app":
                code, body = 200, '<!doctype html><html lang="en"><head><title>The app</title></head><body><div id="root"></div><script src="/a.js"></script></body></html>'
            elif self.path == "/old":
                code, body, extra_headers = 301, "", {"Location": "/about"}
            elif self.path == "/robots.txt":
                code, kind, body = 200, "text/plain", f"User-agent: *\nDisallow: /private\n\nSitemap: {base}/sitemap.xml\n"
            elif self.path == "/sitemap.xml":
                locs = "".join(f"<url><loc>{base}{p}</loc><lastmod>2026-01-01</lastmod></url>" for p in ("/", "/about", "/blog/post", "/private/x"))
                code, kind, body = 200, "application/xml", f"<urlset>{locs}</urlset>"
            data = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            for k, v in extra_headers.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}", asked


class LiveSites(unittest.TestCase):
    def setUp(self):
        from beacon import crawl
        self._data = tempfile.TemporaryDirectory()
        store.DATA = pathlib.Path(self._data.name)
        self._pause, crawl.PAUSE = crawl.PAUSE, 0
        self.crawl = crawl

    def tearDown(self):
        self.crawl.PAUSE = self._pause
        store.DATA = store.HOME / "data"
        self._data.cleanup()

    def test_a_live_site_is_read_and_checked(self):
        httpd, address, asked = live_site()
        try:
            site = Site(address)
            self.assertTrue(site.remote)
            self.crawl.crawl(site, say=lambda *_: None)
        finally:
            httpd.shutdown()
            httpd.server_close()
        self.assertEqual(sorted(site.crawl["pages"]), ["about", "app", "blog/post", "index"])
        self.assertTrue((site.built / "blog" / "post.html").is_file())                       # pages in sub-folders keep their place
        self.assertEqual(site.crawl["broken"], {"gone": 404})
        self.assertTrue(all(agent.startswith("Beacon/") for _, agent in asked))               # it says who it is, every time
        self.assertFalse(any(path.startswith("/private") or path == "/pic.png" for path, _ in asked))  # robots.txt obeyed, files left alone
        _, issues = audit.audit(site)
        found = {(i["kind"], i["page"]) for i in issues}
        for want in [("broken-internal-link", "index"), ("internal-link-redirects", "index"), ("needs-javascript", "app"),
                     ("missing-canonical", "about"), ("read-stopped-early", "robots.txt")]:
            self.assertIn(want, found)
        for kind in ("missing-file", "image-heavy", "missing-share-image", "orphan-page"):     # can't be known from a copy of the HTML: stay quiet
            self.assertNotIn(kind, {k for k, _ in found})
        self.assertNotIn(("broken-internal-link", "blog/post"), found)                       # "../about" from a sub-folder is a good link

    def test_a_site_that_says_no_is_left_alone(self):
        httpd, address, asked = live_site(refuse=True)
        try:
            site = Site(address)
            site.built.mkdir(parents=True)
            (site.built / "index.html").write_text("the last good copy", encoding="utf-8")
            with self.assertRaises(self.crawl.Refused):
                self.crawl.crawl(site, say=lambda *_: None)
        finally:
            httpd.shutdown()
            httpd.server_close()
        self.assertEqual(len(asked), 1)                                                      # one question, one no, and it stops
        self.assertEqual((site.built / "index.html").read_text(encoding="utf-8"), "the last good copy")

    def test_the_page_limit_is_kept_and_said(self):
        from beacon import cli
        httpd, address, _ = live_site()
        try:
            site = Site(address)
            site.folder.mkdir(parents=True, exist_ok=True)
            (site.folder / "beacon.json").write_text(json.dumps({"max_pages": 2}), encoding="utf-8")
            site = Site(address)
            said = []
            cli.run_check(site, say=said.append)
        finally:
            httpd.shutdown()
            httpd.server_close()
        self.assertEqual(len(site.crawl["pages"]), 2)
        self.assertEqual(site.crawl["stopped"], "page limit")
        snap = store.snapshots(site.key)[-1]
        self.assertIn("read-stopped-early", {i["kind"] for i in snap["issues"]})
        self.assertIn("answer_first", snap["pages"][0]["signals"])                           # the dashboard's "can an AI quote this" facts
        self.assertEqual(store.sites()[site.key]["address"], address)
        self.assertTrue((site.folder / "baseline.json").is_file())                           # its guard file lives in Beacon's folder

    def test_names_and_addresses(self):
        from beacon import cli
        from beacon.site import name_of_path
        self.assertEqual([name_of_path(p) for p in ("/", "/blog/", "/a/b.html", "/a/index.html", "/x/../y", "/pic.PNG", "/v1.2/notes")],
                         ["index", "blog", "a/b", "a", "x/y", None, "v1.2/notes"])
        self.assertTrue(cli.looks_like_address("example.com"))
        self.assertTrue(cli.looks_like_address("https://example.com/x"))
        self.assertFalse(cli.looks_like_address("about.html"))
        self.assertFalse(cli.looks_like_address("updraft"))

    def test_answer_signals_are_read_off_the_page(self):
        from beacon.page import read_page
        p = read_page(page("guide", "The guide to the Example site", DESC, '<ul><li>3 steps, 40% faster</li></ul><time datetime="2026-11-01">Nov 1</time>'))
        got = extra.answer_signals(p)
        self.assertTrue(got["answer_first"] and got["dated"])
        self.assertEqual((got["questions"], got["lists"]), (4, 2))
        self.assertTrue(got["figures"] >= 2)
        self.assertTrue(got["names_who"])                                                    # the fixture names Example Team

    def test_the_opening_the_sentences_and_the_target_phrase(self):
        from beacon.page import read_page
        with tempfile.TemporaryDirectory() as d:
            site = make_site(d)                                  # the clean site: its first starting phrase "testing site" is in every place
            self.assertEqual(extra.target_phrase(site, "about"), "testing site")
            folder = pathlib.Path(d)
            ramble = ("Our team has been thinking about a great many different things for a very long time now and we would like to take "
                      "this chance to share all of them with you here today, " * 3).strip(", ") + "."
            html = (folder / "about.html").read_text(encoding="utf-8")
            opening = html.split("<h1>")[1].split("</p>")[0].split("<p>")[1]
            (folder / "about.html").write_text(html.replace(opening, "Welcome and thanks for stopping by to read a little more on who we are and what we like to do all day long")
                                               .replace(f"<p>{WORDS}</p>", f"<p>{' '.join([ramble] * 12)}</p>"), encoding="utf-8")
            (folder / "beacon.json").write_text(json.dumps({"name": "Example", "seeds": {"about": ["testing site"]}, "targets": {"guide": "pizza oven"}}), encoding="utf-8")
            site = Site(d)
            _, issues = audit.audit(site)
            found = {(i["kind"], i["page"]): i for i in issues}
            self.assertEqual(found[("opening-off-topic", "about")]["severity"], "info")
            self.assertIn(("long-sentences", "about"), found)
            self.assertIn("the first 100 words", found[("target-phrase-missing", "about")]["detail"])       # the title and heading still hold it
            self.assertNotIn("the title", found[("target-phrase-missing", "about")]["detail"])
            self.assertIn("\"pizza oven\"", found[("target-phrase-missing", "guide")]["detail"])            # "targets" wins over the first starting phrase
            self.assertNotIn(("opening-off-topic", "guide"), found)
            got = extra.answer_signals(read_pages(site)["about"])
            self.assertFalse(got["on_topic"])
            self.assertFalse(got["fact_up_top"])
        p = read_page("<body><nav><p>Menu 1 2 3</p></nav><h1>Tea</h1><h2>Skip me</h2><p>Tea is a drink. It has 3 kinds.</p><footer><p>Fine print</p></footer></body>")
        self.assertEqual(p.opening, "Tea is a drink. It has 3 kinds.")                                      # headings, menus and footers are left out
        self.assertEqual(p.sentence_lengths(), [4, 4])

    def test_since_says_what_got_fixed(self):
        from beacon import cli
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
            store.DATA = pathlib.Path(data)
            try:
                site = make_site(d, breaks=True)
                cli.run_check(site, look=True, say=lambda *_: None)
                self.assertEqual(store.since(site.key), {"since": "the first check today", "fixed": [], "new": []})
                html = (pathlib.Path(d) / "about.html").read_text(encoding="utf-8")
                (pathlib.Path(d) / "about.html").write_text(html.replace("<head>", "<head><title>About the Example testing site</title>"), encoding="utf-8")
                said = []
                cli.run_check(site, look=True, say=said.append)
                change = store.since(site.key)
                self.assertIn({"kind": "missing-title", "page": "about"}, change["fixed"])
                self.assertEqual(change["new"], [])
                self.assertTrue(any(line.strip().startswith("Since the first check today") for line in said))
                # a check from an earlier day becomes the one to compare with
                today = store.snapshot_of(site.key, __import__("datetime").date.today().isoformat())
                store._write(store.DATA / site.key / "2020-01-01.json", {"day": "2020-01-01", "issues": [{"kind": "missing-h1", "page": "guide"}], "counts": today["counts"]})
                change = store.since(site.key)
                self.assertEqual(change["since"], "2020-01-01")
                self.assertEqual(change["fixed"], [{"kind": "missing-h1", "page": "guide"}])
                self.assertTrue(change["new"])
            finally:
                store.DATA = store.HOME / "data"

    def test_questions_people_ask(self):
        with tempfile.TemporaryDirectory() as d:
            site = make_site(d)
            asked = []

            def fake(engine, phrase):
                asked.append((engine, phrase))
                if engine == "duckduckgo":
                    raise numbers.urllib.error.URLError("refused")     # an engine that says no is dropped for the rest of the run
                return ["is it free testing site", "what is a testing site rocket", "testing site near me", "how to"] if phrase.startswith(("is ", "what ")) else []
            real, numbers._suggest, pause, numbers.time.sleep = numbers._suggest, fake, numbers.time.sleep, lambda _: None
            try:
                rows = numbers.questions(site, read_pages(site))
            finally:
                numbers._suggest, numbers.time.sleep = real, pause
            by = {r["question"]: r for r in rows}
            self.assertEqual(set(by), {"is it free testing site", "what is a testing site rocket"})      # only real questions are kept
            self.assertEqual(by["is it free testing site"]["engines"], 2)
            self.assertEqual(by["what is a testing site rocket"]["missing"], "rocket")
            self.assertEqual({r["page"] for r in rows}, {"about"})
            self.assertEqual(sum(1 for e, _ in asked if e == "duckduckgo"), 1)

    def test_dashboard_adds_and_removes_a_site(self):
        import threading
        import urllib.request
        from beacon import server
        where = {"port": 0}
        httpd = server.Server(("127.0.0.1", 0), server.make_handler("secret", where))
        where["port"] = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{where['port']}"

        def post(path, body=None):
            req = urllib.request.Request(base + path, data=json.dumps(body or {}).encode(), method="POST", headers={"X-Beacon-Token": "secret"})
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read())
        try:
            with tempfile.TemporaryDirectory() as d:
                make_site(d)
                got = post("/api/sites/add", {"where": d})
                self.assertEqual(got["added"], "example")
                self.assertEqual([s["key"] for s in got["state"]["sites"]], ["example"])
                self.assertFalse(got["state"]["sites"][0]["remote"])
                got = post("/api/site/example/forget")
                self.assertEqual(got["state"]["sites"], [])
                self.assertTrue((pathlib.Path(d) / "index.html").exists())                   # removing from the list touches nothing
        finally:
            httpd.shutdown()
            httpd.server_close()


class NewChecks(unittest.TestCase):
    """The 2026 additions: the AI-answer score, link ideas, the coach, file imports and the MCP pipe."""

    def test_score_rewards_the_shape_ai_answers_quote(self):
        from beacon import aeo
        with tempfile.TemporaryDirectory() as d:
            site = make_site(d)
            got = aeo.analyze(site, read_pages(site))
            self.assertIsNotNone(got["average"])
            self.assertGreaterEqual(got["average"], 60)
            self.assertTrue(all(0 <= row["score"] <= 100 for row in got["pages"].values()))
            self.assertEqual(set(got["pages"]["index"]["parts"]), {key for key, _, _ in aeo.PARTS})

    def test_a_wall_of_text_scores_low_and_says_why(self):
        from types import SimpleNamespace
        from beacon import aeo
        from beacon.page import read_page
        words = " ".join(["I built this thing myself and I like my work a lot."] * 70)
        p = read_page(f"<html><body><h1>Thing</h1><p>{words}</p></body></html>")
        s = aeo.page_signals(p)
        value, _ = aeo.score(s)
        self.assertLess(value, 40)
        self.assertFalse(s["comparison"])
        self.assertFalse(s["author"])
        self.assertGreater(s["first_person_per_100"], 1.5)
        found = []
        aeo.checks(SimpleNamespace(skip=set(), targets={}), {"index": p},
                   lambda kind, page, detail="": found.append((kind, page)))
        self.assertIn(("no-comparison-section", "index"), found)
        self.assertIn(("blog-tone", "index"), found)

    def test_near_duplicates_and_link_ideas(self):
        from types import SimpleNamespace
        from beacon import links
        from beacon.page import read_page
        same = " ".join(["Green tea is picked in spring and dried slowly for a clean cup."] * 40)
        a = read_page(f"<html><body><h1>Green tea</h1><p>{same}</p></body></html>")
        b = read_page(f"<html><body><h1>Green tea guide</h1><p>{same}</p></body></html>")
        pairs = links.near_duplicates({"a": a, "b": b}, SimpleNamespace(skip=set()))
        self.assertEqual(pairs[0][0], "a")
        self.assertGreaterEqual(pairs[0][2], 0.9)
        body = " ".join(["Coffee is roasted and ground before brewing."] * 40)
        c = read_page(f"<html><body><h1>Brewing coffee</h1><p>{body} See the Green tea page for leaves.</p></body></html>")
        site = SimpleNamespace(skip=set(), targets={}, seeds={}, label=lambda name: name)
        rows = links.opportunities(site, {"a": a, "c": c}, {"a": set(), "c": set()})
        self.assertTrue(any(row["to"] == "a" and row["page"] == "c" for row in rows))

    def test_coach_plan_is_ordered_and_the_brief_has_guard_rails(self):
        from beacon import aeo, coach
        with tempfile.TemporaryDirectory() as d:
            site = make_site(d, breaks=True)
            pages = read_pages(site)
            _, issues = audit.audit(site, pages)
            plan = coach.plan(site, pages, issues, aeo.analyze(site, pages))
            self.assertTrue(plan["actions"])
            self.assertTrue(all(action["steps"] for action in plan["actions"]))
            self.assertEqual(plan["actions"][0]["severity"], "critical")
            markdown = coach.brief(site, pages, issues, aeo.analyze(site, pages))
            self.assertIn("## Guard rails", markdown)
            self.assertIn(site.name, markdown)
            data = coach.brief(site, pages, issues, aeo.analyze(site, pages), fmt="json")
            self.assertEqual(data["schema"], "beacon.brief/1")
            self.assertTrue(data["guard_rails"])

    def test_import_reads_search_console_and_bing_ai_exports(self):
        from beacon import imports
        with tempfile.TemporaryDirectory() as d:
            gsc = pathlib.Path(d) / "Queries.csv"
            gsc.write_text("Top queries,Clicks,Impressions,CTR,Position\nbest tea,10,\"1,000\",10%,3.2\n", encoding="utf-8")
            data = imports.read(gsc)
            self.assertEqual(data["kind"], "queries")
            self.assertEqual(data["rows"][0]["query"], "best tea")
            self.assertEqual(data["rows"][0]["clicks"], 10)
            self.assertAlmostEqual(data["rows"][0]["ctr"], 0.1)
            bing = pathlib.Path(d) / "AI Performance.csv"
            bing.write_text("Date,URL,Citations,Grounding query\n2026-11-01,https://example.test/about,7,what is example\n", encoding="utf-8")
            ai = imports.read(bing)
            self.assertEqual(ai["kind"], "bing-ai")
            self.assertEqual(ai["rows"][0]["citations"], 7)
            heads, body = imports.table(ai)
            self.assertEqual(heads[0], "Page")
            self.assertEqual(body[0][1], 7)
            bad = pathlib.Path(d) / "unknown.csv"
            bad.write_text("colour,size\nred,big\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                imports.read(bad)

    def test_the_mcp_pipe_answers_a_chat_app(self):
        import io
        from beacon import mcp
        messages = "\n".join(json.dumps(m) for m in [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "beacon_sites", "arguments": {}}},
        ]) + "\n"
        out = io.StringIO()
        mcp.serve(io.StringIO(messages), out)
        replies = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual(replies[0]["result"]["protocolVersion"], "2025-06-18")
        names = {tool["name"] for tool in replies[1]["result"]["tools"]}
        self.assertTrue({"beacon_report", "beacon_score", "beacon_coach"} <= names)
        self.assertEqual(replies[2]["result"]["isError"], False)
        self.assertTrue(replies[2]["result"]["content"][0]["text"])

    def test_check_saves_the_score_with_the_snapshot(self):
        from beacon import cli
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
            store.DATA = pathlib.Path(data)
            try:
                site = make_site(d)
                cli.run_check(site, look=True, say=lambda *_: None)
                snap = store.snapshots(site.key)[-1]
                self.assertIn("aeo", snap)
                self.assertGreaterEqual(snap["aeo"]["average"], 60)
                self.assertTrue(all("aeo" in row for row in snap["pages"]))
            finally:
                store.DATA = store.HOME / "data"


class SearchDataAndCopies(unittest.TestCase):
    def test_search_data_for_a_business_a_product_and_a_rating(self):
        from beacon import extra
        business = {"@type": "HVACBusiness", "name": "Example Heating", "url": ADDRESS + "/", "logo": ADDRESS + "/share.png",
                    "sameAs": ["https://example.org/x"], "areaServed": "Springfield"}
        rest = [{"@type": "WebSite", "name": "Example", "url": ADDRESS + "/"},
                {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": "Is it free?", "acceptedAnswer": {"@type": "Answer", "text": "Yes."}}]}]
        bad = [business,
               {"@type": "Product", "name": "Filter", "offers": {"@type": "Offer", "price": "50"},
                "aggregateRating": {"@type": "AggregateRating", "ratingValue": "6", "reviewCount": 12}},
               {"@type": "SoftwareApplication", "name": "App", "offers": [{"@type": "Offer", "price": "0"}, {"@type": "Offer", "price": "50"}]},
               {"@type": "BlogPosting", "headline": "A post"}, {"@type": "Service", "name": "Tune-up"}]
        good = [{**business, "telephone": "+1-555-0100", "openingHoursSpecification": [{"@type": "OpeningHoursSpecification", "opens": "08:00"}]},
                {"@type": "Product", "name": "Filter", "offers": {"@type": "AggregateOffer", "lowPrice": "50", "priceCurrency": "USD"},
                 "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4,8", "ratingCount": 12}},
                {"@type": "SoftwareApplication", "name": "App", "offers": [{"@type": "Offer", "price": "0"}, {"@type": "Offer", "price": "50", "priceCurrency": "USD"}]},
                {"@type": "BlogPosting", "headline": "A post", "author": {"@type": "Person", "name": "Sam"}, "datePublished": "2026-01-01"},
                {"@type": "Service", "name": "Tune-up", "provider": {"@type": "HVACBusiness", "name": "Example Heating"}}]
        new = {"schema-local-business", "schema-product", "schema-rating", "schema-app", "schema-article", "schema-service"}
        for graph, want in ((bad, new), (good, set())):
            with tempfile.TemporaryDirectory() as d:
                site = make_site(d)
                home = pathlib.Path(d) / "index.html"
                home.write_text(home.read_text(encoding="utf-8").replace(json.dumps(HOME_LD), json.dumps({"@context": "https://schema.org", "@graph": graph + rest})),
                                encoding="utf-8")
                pages, issues = audit.audit(site)
                found = {i["kind"]: i["detail"] for i in issues}
                self.assertEqual(set(found), want)                                    # a business entry stands in for Organization: no schema-organization
                self.assertIn("HVACBusiness", extra.schema_types(pages, site))
                if want:
                    self.assertEqual(found["schema-local-business"], "missing its phone (telephone), its hours (openingHoursSpecification)")
                    self.assertIn("outside its scale of 1 to 5", found["schema-rating"])
                    self.assertIn("priced 50 has no currency", found["schema-app"])    # the free offer needs none
                    self.assertEqual(found["schema-article"], "missing author, datePublished")
        self.assertEqual(extra.header_canonical('<https://example.test/next>; rel="next", <https://example.test/a>; rel="canonical"'), "https://example.test/a")
        self.assertEqual(extra.header_canonical('<https://example.test/next>; rel="next"'), "")
        self.assertEqual(extra.header_canonical(None), "")

    def test_try_sets_a_copy_against_the_site_and_saves_nothing(self):
        from beacon import cli, market, mcp
        with tempfile.TemporaryDirectory() as broken, tempfile.TemporaryDirectory() as clean, tempfile.TemporaryDirectory() as data:
            store.DATA = pathlib.Path(data)
            try:
                bad, good = make_site(broken, breaks=True), make_site(clean)
                listing = lambda: [sorted(p.name for p in pathlib.Path(f).iterdir()) for f in (broken, clean, data)]
                before, said = listing(), []
                self.assertEqual(cli.run_try(clean, bad, say=said.append), 0)          # the clean copy fixes the broken site
                self.assertTrue(any(line.startswith("  FIXED    missing-title") and line.endswith("about") for line in said))
                self.assertIn("Safe to apply", said[-1])
                said = []
                self.assertEqual(cli.run_try(broken, good, say=said.append), 1)        # the broken copy is held back
                self.assertTrue(any(line.startswith("  NEW      CRITICAL missing-title") for line in said))
                self.assertTrue(any("LOST" in line and "the title was removed" in line for line in said))
                self.assertIn("Hold", said[-1])
                self.assertEqual(listing(), before)                                    # neither folder changed, and nothing was saved
                with self.assertRaises(SystemExit):
                    cli.run_try(clean, good)                                           # the site's own folder is not a copy
                self.assertIn("Safe to apply", mcp._try({"site": broken, "folder": clean}))
                with self.assertRaises(ValueError):
                    mcp._try({"site": broken})
                # the local plan ticks "the site says who you are" from the check's own record
                market.apply(good.key, {"do": "kind", "kind": "local"})
                step = lambda check: next(s for s in market.state(good.key, good, check)["plan"] if s["id"] == "site-entry")
                self.assertFalse(step({"issues": [], "counts": {"critical": 0}, "pages": [], "schema_types": ["WebSite"]})["done"])
                self.assertTrue(step({"issues": [], "counts": {"critical": 0}, "pages": [], "schema_types": ["HVACBusiness"]})["done"])
                self.assertFalse(step({"issues": [{"kind": "schema-local-business", "page": "index"}], "counts": {"critical": 0}, "pages": [],
                                       "schema_types": ["HVACBusiness"]})["done"])
                self.assertFalse(step({"issues": [], "counts": {"critical": 0}, "pages": []})["by_beacon"])   # an older check: left for the owner
                # a step says which pages hold it back, in the rules' own words, and every step has more to read
                market.apply(bad.key, {"do": "kind", "kind": "app"})
                _, issues = audit.audit(bad)
                issues.append({"severity": "info", "kind": "answer-not-first", "page": "guide", "detail": "the first paragraph is 12 characters"})
                issues.append({"severity": "info", "kind": "opening-off-topic", "page": "guide", "detail": ""})
                plan = {s["id"]: s for s in market.state(bad.key, bad, {"issues": issues, "counts": audit.counts(issues), "pages": [1]})["plan"]}
                self.assertEqual(plan["page-opening"]["detail"], "1 page to fix")              # one page with two problems is one page
                self.assertEqual([(g["means"], g["pages"]) for g in plan["page-opening"]["items"]],
                                 [(audit.RULES[k][1], [{"page": bad.label("guide"), "detail": d}])
                                  for k, d in (("answer-not-first", "the first paragraph is 12 characters"), ("opening-off-topic", ""))])
                self.assertEqual(plan["page-sound"]["detail"], f"{audit.counts(issues)['critical']} serious to fix")
                self.assertIn(bad.label("about"), [p["page"] for g in plan["page-sound"]["items"] for p in g["pages"]])
                self.assertEqual(plan["card"]["detail"], "still needs: Who it's for, What it does for them")
                self.assertEqual(plan["buy-button"]["items"], [])
                for kind in market.PLAYBOOKS:
                    for name in market.PLAYBOOKS[kind]:
                        self.assertTrue(len(market.more(kind, name)) >= 3, f"{kind} {name}")
            finally:
                store.DATA = store.HOME / "data"


class Phrases(unittest.TestCase):
    def test_phrases_from_the_dashboard_sit_on_top_of_the_sites_file(self):
        from beacon import extra, market, server
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
            store.DATA = pathlib.Path(data)
            try:
                site = make_site(d)                                                   # its beacon.json gives "about" one phrase
                before = sorted(p.name for p in pathlib.Path(d).iterdir())
                rows = {r["page"]: r for r in server.phrase_rows(site)}
                self.assertEqual([r["page"] for r in server.phrase_rows(site)], ["index", "about", "guide"])   # home first
                self.assertEqual((rows["about"]["seeds"], rows["about"]["from"], rows["guide"]["from"]), (["testing site"], "the site's beacon.json", ""))
                count = server.set_phrases(site, {"pages": [
                    {"page": "index", "seeds": " small site checker ,  Small Site Checker,\nfree seo check ", "target": "free seo check"},
                    {"page": "about", "seeds": "testing site", "target": ""},        # unchanged from the file: nothing is kept for it
                    {"page": "guide", "seeds": "", "target": ""}]})
                self.assertEqual(count, 2)
                self.assertEqual(store.phrases(site.key), {"seeds": {"index": ["small site checker", "free seo check"]}, "targets": {"index": "free seo check"}})
                again = Site(d)
                self.assertEqual(again.seeds, {"about": ["testing site"], "index": ["small site checker", "free seo check"]})
                self.assertEqual((extra.target_phrase(again, "index"), extra.target_phrase(again, "about")), ("free seo check", "testing site"))
                self.assertEqual({r["page"]: r["from"] for r in server.phrase_rows(again)}, {"index": "the dashboard", "about": "the site's beacon.json", "guide": ""})
                self.assertEqual(sorted(p.name for p in pathlib.Path(d).iterdir()), before)   # the site's own folder was not written to
                # emptying a box the file filled means "none": what the boxes show is what is in force
                server.set_phrases(again, {"pages": [{"page": "about", "seeds": "", "target": ""}]})
                self.assertEqual(Site(d).seeds["about"], [])
                # nothing private, nothing too long, not too many, and only this site's pages
                for bad in ({"page": "index", "seeds": "mail sam@example.test"}, {"page": "index", "seeds": "https://example.test/x"},
                            {"page": "index", "seeds": "C:\\Users\\someone"}, {"page": "index", "seeds": "x" * 81},
                            {"page": "index", "seeds": "a, b, c, d, e, f"}, {"page": "nope", "seeds": "a phrase"}):
                    with self.assertRaises(ValueError, msg=str(bad)):
                        server.set_phrases(again, {"pages": [bad]})
                with self.assertRaises(ValueError):
                    server.set_phrases(again, {"pages": []})
                # the plan's step lists the pages that still have none
                market.apply(site.key, {"do": "kind", "kind": "app"})
                step = next(s for s in market.state(site.key, Site(d))["plan"] if s["id"] == "phrases")
                self.assertEqual((step["done"], step["detail"]), (True, "2 pages without one"))
                self.assertEqual([p["page"] for p in step["items"][0]["pages"]], [again.label("about"), again.label("guide")])
            finally:
                store.DATA = store.HOME / "data"

    def test_dashboard_saves_phrases_with_the_token(self):
        import threading
        import urllib.error
        import urllib.request
        from beacon import server
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
            store.DATA = pathlib.Path(data)
            where = {"port": 0}
            httpd = server.Server(("127.0.0.1", 0), server.make_handler("secret", where))
            where["port"] = httpd.server_address[1]
            threading.Thread(target=httpd.serve_forever, daemon=True).start()

            def post(body, token="secret"):
                req = urllib.request.Request(f"http://127.0.0.1:{where['port']}/api/site/example/phrases", data=json.dumps(body).encode(), method="POST", headers={"X-Beacon-Token": token})
                try:
                    with urllib.request.urlopen(req, timeout=10) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read())
            try:
                store.add_site(make_site(d))
                good = {"pages": [{"page": "guide", "seeds": "site guide, how to check a site", "target": ""}]}
                self.assertEqual(post(good, token="wrong")[0], 403)
                self.assertEqual(store.phrases("example")["seeds"], {})                                    # no token, nothing saved
                code, got = post({"pages": [{"page": "guide", "seeds": "write to me@example.test"}]})
                self.assertEqual(code, 400)
                self.assertIn("looks like an email", got["error"])
                code, got = post(good)
                self.assertEqual(code, 200)
                self.assertIn("Saved. 1 page now has starting phrases.", got["said"][0])
                row = {r["page"]: r for r in got["state"]["sites"][0]["phrases"]}["guide"]
                self.assertEqual((row["seeds"], row["target_used"], row["from"]), (["site guide", "how to check a site"], "site guide", "the dashboard"))
            finally:
                httpd.shutdown()
                httpd.server_close()
                store.DATA = store.HOME / "data"


class Marketing(unittest.TestCase):
    def test_marketing_notebook(self):
        from beacon import market
        self.assertEqual(market.tag_link("example.test/app?x=1&utm_source=old", "Reddit r/HVAC", "post", "Launch Week"),
                         "https://example.test/app?x=1&utm_source=reddit-r-hvac&utm_medium=social&utm_campaign=launch-week")
        self.assertEqual(market.tag_link("https://example.test", "Yelp", "listing"), "https://example.test/?utm_source=yelp&utm_medium=referral")
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
            store.DATA = pathlib.Path(data)
            try:
                site = make_site(d)
                self.assertEqual(market.state(site.key)["plan"], [])                                     # nothing until the kind is chosen
                with self.assertRaises(ValueError):
                    market.apply(site.key, {"do": "tick", "id": "card", "done": True})
                market.apply(site.key, {"do": "kind", "kind": "local"})
                market.apply(site.key, {"do": "card", "card": {"name": "Example Heating", "who": "homeowners", "offer": "furnace repair",
                                                               "review_link": "https://g.page/r/x/review", "nonsense": "dropped"}})
                market.apply(site.key, {"do": "tick", "id": "gbp-claim", "done": True})
                for name in ("Bing Places", "Yelp", "Facebook Page", "Google Business Profile"):
                    market.apply(site.key, {"do": "place", "name": name, "status": "live", "link": "https://example.org/" + name[:3]})
                said = market.apply(site.key, {"do": "link", "page": "example.test", "where": "Nextdoor", "medium": "post"})
                self.assertIn("utm_source=nextdoor", said)
                market.apply(site.key, {"do": "post", "text": "Furnace tune-ups are open for fall.", "where": "Google Business Profile"})
                with self.assertRaises(ValueError):
                    market.apply(site.key, {"do": "post", "text": "   "})
                numbers_ = {"questions": [{"page": "about", "question": "how much is a furnace tune up", "engines": 3, "heading": "no"},
                                          {"page": "about", "question": "is it free", "engines": 2, "heading": "yes"}]}
                check = {"counts": {"critical": 1, "warning": 0, "info": 0}, "issues": [{"kind": "missing-title", "page": "about"}], "pages": [{}]}
                s = market.state(site.key, site, check, numbers_)
                step = {p["id"]: p for p in s["plan"]}
                self.assertNotIn("nonsense", s["card"])
                self.assertTrue(step["card"]["done"] and step["card"]["by_beacon"])                       # proved from the card itself
                self.assertTrue(step["gbp-claim"]["done"] and not step["gbp-claim"]["by_beacon"])         # ticked by the owner
                self.assertEqual((step["listed"]["done"], step["listed"]["detail"]), (True, "3 live"))    # Google's own profile is not one of the three
                self.assertFalse(step["page-sound"]["done"])                                              # Beacon's check found something serious
                self.assertFalse(step["rhythm"]["done"])                                                  # a draft is not a post
                self.assertFalse(step["answer-fast"]["done"])
                self.assertTrue(step["paid-leads"]["costs"])
                self.assertEqual(s["steps"], len(s["plan"]) - 1)                                          # the paid step is not counted
                self.assertEqual([i["text"] for i in s["ideas"]], ['Answer "how much is a furnace tune up"'])
                self.assertIn("https://g.page/r/x/review", s["review_ask"])
                post = s["posts"][0]["id"]
                market.apply(site.key, {"do": "post-status", "id": post, "status": "posted"})
                self.assertTrue({p["id"]: p for p in market.state(site.key)["plan"]}["rhythm"]["done"])
                market.apply(site.key, {"do": "remove", "what": "link", "id": s["links"][0]["id"]})
                self.assertEqual(market.state(site.key)["links"], [])
                lines = []
                market.brief(site.key, site, check, numbers_, say=lines.append)
                self.assertTrue(lines[0].startswith("Marketing notebook (a local service business)"))
                self.assertTrue(any("why:" in line for line in lines))
                self.assertFalse((pathlib.Path(d) / "market.json").exists())                             # the site's own folder is never written to
            finally:
                store.DATA = store.HOME / "data"
        for kind, steps in market.PLAYBOOKS.items():                                                      # every step speaks plain words
            for step, (group, title, why, how, costs) in steps.items():
                self.assertTrue(group and title and why and how, (kind, step))

    def test_a_helper_reads_the_notebook_and_leaves_a_draft(self):
        from beacon import market, mcp
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
            store.DATA = pathlib.Path(data)
            try:
                store.add_site(make_site(d))
                call = lambda name, args: mcp._answer({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
                self.assertTrue(call("beacon_market_draft", {"site": "example", "text": "Hello"})["isError"])        # no kind chosen yet: a sentence, not a crash
                market.apply("example", {"do": "kind", "kind": "app"})
                self.assertIn("Marketing notebook (an app or product sold from this site)", call("beacon_market", {"site": "example"})["content"][0]["text"])
                self.assertFalse(call("beacon_market_draft", {"site": "example", "text": "Version 2 is out.", "where": "Bluesky"})["isError"])
                self.assertEqual([(p["text"], p["status"]) for p in market.state("example")["posts"]], [("Version 2 is out.", "draft")])
                names = {t["name"] for t in mcp._answer({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]}
                self.assertTrue({"beacon_market", "beacon_market_draft"} <= names)
            finally:
                store.DATA = store.HOME / "data"

    def test_dashboard_keeps_the_marketing_notebook(self):
        import threading
        import urllib.error
        import urllib.request
        from beacon import server
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
            store.DATA = pathlib.Path(data)
            where = {"port": 0}
            httpd = server.Server(("127.0.0.1", 0), server.make_handler("secret", where))
            where["port"] = httpd.server_address[1]
            threading.Thread(target=httpd.serve_forever, daemon=True).start()

            def post(body, token="secret"):
                req = urllib.request.Request(f"http://127.0.0.1:{where['port']}/api/site/example/market", data=json.dumps(body).encode(), method="POST", headers={"X-Beacon-Token": token})
                try:
                    with urllib.request.urlopen(req, timeout=10) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read())
            try:
                store.add_site(make_site(d))
                self.assertEqual(post({"do": "kind", "kind": "app"}, token="wrong")[0], 403)             # no token, no change
                self.assertEqual(post({"do": "kind", "kind": "banana"})[0], 400)
                code, got = post({"do": "kind", "kind": "app"})
                self.assertEqual((code, got["state"]["sites"][0]["market"]["kind"]), (200, "app"))
                code, got = post({"do": "link", "page": "example.test/updraft", "where": "Show HN", "medium": "listing", "what": "launch"})
                self.assertEqual(got["state"]["sites"][0]["market"]["links"][0]["url"], "https://example.test/updraft?utm_source=show-hn&utm_medium=referral&utm_campaign=launch")
                self.assertTrue({p["id"]: p for p in got["state"]["sites"][0]["market"]["plan"]}["tagged"]["done"])
            finally:
                httpd.shutdown()
                httpd.server_close()
                store.DATA = store.HOME / "data"


if __name__ == "__main__":
    unittest.main()
