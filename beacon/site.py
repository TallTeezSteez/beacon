"""A website Beacon looks after. There are two kinds:

  a folder    the site's finished .html files are on this computer (your own site, checked before it ships)
  an address  any live website, such as https://example.com. Beacon reads it page by page into its own
              folder (see crawl.py) and runs the same checks on that copy. Nothing on the site is changed.

A folder site may hold a `beacon.json` (all keys optional). A site added by its address keeps the same file
in Beacon's own folder for it, `data/<site>/beacon.json`:

    {
      "name": "Draftline",
      "built": ".",                         folder with the finished .html files, relative to beacon.json
      "skip": ["404"],                      pages to leave out of the checks
      "skip_folders": ["drafts"],           folders inside it that hold no pages (hidden ones, node_modules, src and tools never do)
      "github_owner": "SomeAccount",        whose public release pages hold the installers
      "releases": {"updraft": "updraft-releases"},      page name -> public release repo
      "names": {"updraft": "Updraft", "index": "Home"}, page name -> the name people know it by
      "seeds": {"updraft": ["dictation app for windows"]},  page name -> starting phrases for keyword ideas
      "targets": {"updraft": "dictation app"},  page name -> the one phrase the page is meant to be found for
                                            (left out, a page's first starting phrase is used)
      "ignore_links": ["api/"],             links that start like this are served by a program, not a page: don't check them
      "rank_check": false,                  true turns on the rank check (search engines often refuse it)
      "max_pages": 200                      address sites only: how many pages to read at most
    }

A folder site's address is never typed in: Beacon reads it from the home page's canonical link, or the sitemap.
"""
import json
import pathlib
import posixpath
import re
import urllib.parse

from . import store

NOT_PAGES = {"7z", "avi", "bmp", "css", "csv", "dmg", "doc", "docx", "exe", "gif", "gz", "ico", "jpeg", "jpg", "js", "json", "mov",
             "mp3", "mp4", "msi", "pdf", "png", "ppt", "pptx", "rar", "rss", "svg", "tar", "txt", "webm", "webp", "woff", "woff2",
             "xls", "xlsx", "xml", "zip"}


def is_address(where):
    return bool(re.match(r"https?://", str(where), re.I))


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "site"


NOT_SITE_FOLDERS = {"node_modules", "src", "tools", "__pycache__"}


def name_of_path(path):
    """The page name for an address path: "/" -> index, "/blog/" -> blog, "/a/b.html" -> a/b.
    None when the path is a file such as a picture or a PDF."""
    path = urllib.parse.unquote(path.split("?")[0].split("#")[0])
    parts = [p for p in path.split("/") if p not in ("", ".", "..")]
    if parts and parts[-1].lower() in ("index.html", "index.htm", "index.php"):
        parts.pop()
    if not parts:
        return "index"
    last = parts[-1]
    if re.search(r"\.(html?|php|aspx?)$", last, re.I):
        parts[-1] = last.rsplit(".", 1)[0]
    elif "." in last and last.rsplit(".", 1)[1].lower() in NOT_PAGES:
        return None
    name = "/".join(re.sub(r"[^A-Za-z0-9._~-]", "_", p) for p in parts)
    return name[:180]


class Site:
    def __init__(self, where):
        self.remote = is_address(where)
        if self.remote:
            parts = urllib.parse.urlsplit(str(where))
            host = parts.netloc.lower()
            self.url = f"{parts.scheme.lower()}://{host}"
            self.key = _slug(host.removeprefix("www."))
            self.folder = store.DATA / self.key           # Beacon's own folder for this site
            self.built = self.folder / "mirror"           # the copy of its pages the checks read
            self.baseline_file = self.folder / "baseline.json"
            self.where = self.url
            cfg_file = self.folder / "beacon.json"
        else:
            self.folder = pathlib.Path(where).resolve()
            self.baseline_file = self.folder / "beacon-baseline.json"
            self.where = str(self.folder)
            cfg_file = self.folder / "beacon.json"
        self.config = json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else {}
        self.crawl = {}  # address sites: what the last read of the live site saw (crawl.py)
        if self.remote:
            self.name = self.config.get("name") or host.removeprefix("www.")
            self.load_crawl()
        else:
            self.built = (self.folder / self.config.get("built", ".")).resolve()
            if not self.built.is_dir():
                raise SystemExit(f"{self.built} is not a folder. Check \"built\" in {cfg_file}.")
            self.name = self.config.get("name") or self.folder.name
            self.key = _slug(self.name)
        self.skip = set(self.config.get("skip", ["404"]))
        self.skip_folders = set(self.config.get("skip_folders", []))
        self.owner = self.config.get("github_owner", "")
        self.releases = self.config.get("releases", {})
        self.names = self.config.get("names", {})
        saved = store.phrases(self.key)  # set from the dashboard, kept in Beacon's own folder; they win over the site's file, page by page
        self.seeds = {**self.config.get("seeds", {}), **saved["seeds"]}
        self.targets = {**self.config.get("targets", {}), **saved["targets"]}
        self.ignore_links = self.config.get("ignore_links", ["api/"])
        if not self.remote:
            self.url = self._address()

    def load_crawl(self):
        try:
            self.crawl = json.loads((self.built / "_crawl.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.crawl = {}

    def _address(self):
        home = self.built / "index.html"
        if home.exists():
            m = re.search(r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"', home.read_text(encoding="utf-8"))
            if m:
                return m.group(1).rstrip("/")
        sm = self.built / "sitemap.xml"
        if sm.exists():
            m = re.search(r"<loc>(https?://[^/<]+)", sm.read_text(encoding="utf-8"))
            if m:
                return m.group(1)
        return ""

    def page_files(self):
        if self.remote:
            return sorted(self.built.rglob("*.html")) if self.built.is_dir() else []
        return sorted(f for f in self.built.rglob("*.html") if self._is_page(f))

    def _is_page(self, file):
        """In a folder site, working folders (hidden ones, node_modules, src, tools and any in "skip_folders") hold no pages.
        blog/index.html is left out when blog.html is there too: both would be the page "blog"."""
        inside = file.relative_to(self.built).parts[:-1]
        if any(part.startswith(".") or part in NOT_SITE_FOLDERS or part in self.skip_folders for part in inside):
            return False
        return not (inside and file.name == "index.html" and file.parent.with_name(file.parent.name + ".html").exists())

    def page_name(self, file):
        name = file.relative_to(self.built).with_suffix("").as_posix()
        return name.removesuffix("/index")  # blog/index.html is the page people reach at /blog

    def inside(self, page, path):
        """A path as written on a page, counted from the site's front folder: "../a.png" on blog/post -> "a.png"."""
        if path.startswith("/"):
            return path.strip("/")
        own_folder = (self.built / page / "index.html").is_file() and not (self.built / f"{page}.html").is_file()  # blog/index.html
        whole = posixpath.normpath(posixpath.join(page if own_folder else posixpath.dirname(page), path))
        while whole.startswith("../"):
            whole = whole[3:]
        return "" if whole in (".", "..") else whole

    def page_of(self, address):
        """The page name behind a full address on this site, or None when the address is somewhere else."""
        if not self.url:
            return None
        if self.remote:
            parts = urllib.parse.urlsplit(address)
            if parts.netloc.lower().removeprefix("www.") != self.host().removeprefix("www."):
                return None
            return name_of_path(parts.path)
        if not address.startswith(self.url):
            return None
        return address[len(self.url):].split("#")[0].strip("/") or "index"

    def url_of(self, page):
        seen = self.crawl.get("pages", {}).get(page, {}).get("url")
        return seen or self.url + ("/" if page == "index" else f"/{page}")

    def label(self, page):
        if page.endswith((".txt", ".xml")):
            return page  # robots.txt and llms.txt are file names, not page titles
        return self.names.get(page) or ("Home" if page == "index" else page.replace("-", " ").title())

    def host(self):
        return self.url.split("//", 1)[-1]
