"""Reads one built page into the facts the rules need. Standard library only."""
import collections
import hashlib
import json
import re
from html.parser import HTMLParser

NON_CONTENT = {"script", "style", "noscript", "svg"}
MENUS = {"nav", "footer", "button", "form"}
OPENING_WORDS = 100  # studies of AI answers find most quotes come from about the first hundred words
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.raw_len = 0
        self.doctype = False
        self.lang = None
        self.charset = None
        self.viewport = False
        self.title = ""
        self.title_count = 0
        self.desc = None
        self.desc_count = 0
        self.robots = None
        self.canonical = None
        self.canonical_count = 0
        self.og = {}            # og:* and twitter:* -> content
        self.og_image = None
        self.meta_in_body = 0
        self.headings = []      # levels, in order
        self.heading_texts = []  # (level, text)
        self.first_para = None  # the first paragraph after the main heading
        self.opening = ""       # the first 100 words after the main heading (headings and menus left out)
        self.paras = []         # the text of every paragraph, for sentence lengths
        self.links = []         # every href, in order
        self.anchors = []       # {href, text, rel, label, onclick}
        self.images = []        # alt text or None, in order
        self.imgs = []          # {src, alt, width, height, loading, fetchpriority}
        self.files = []         # pictures and non-page links that must exist in the site
        self.ids = set()
        self.id_counts = collections.Counter()
        self.ld = []            # raw JSON-LD blocks
        self.times = 0          # <time datetime="..."> tags: a date a reader and a crawler can both see
        self.author = None      # <meta name="author">
        self.scripts = 0        # <script src="..."> tags
        self.lists = 0          # lists and tables in the body
        self.tables = 0         # tables in the body: the comparison shape AI answers quote most
        self.elements = 0
        self.words = 0
        self.text = []
        self._stack = []
        self._in_title = False
        self._in_body = False
        self._ld = None
        self._anchor = None
        self._heading = None
        self._para = None
        self._p = None
        self._opening_left = OPENING_WORDS
        self._seen_h1 = False

    def handle_decl(self, decl):
        if decl.lower().startswith("doctype html"):
            self.doctype = True

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.elements += 1
        if tag not in VOID:
            self._stack.append(tag)
        if a.get("id"):
            self.ids.add(a["id"])
            self.id_counts[a["id"]] += 1
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title" and "svg" not in self._stack:
            self._in_title = True
            self.title_count += 1
        elif tag == "body":
            self._in_body = True
        elif tag == "meta":
            if self._in_body:
                self.meta_in_body += 1
            name = (a.get("name") or "").lower()
            prop = a.get("property") or ""
            if a.get("charset"):
                self.charset = a["charset"].lower()
            if name == "viewport":
                self.viewport = True
            if name == "author" and a.get("content"):
                self.author = a["content"].strip()
            if name == "description":
                self.desc_count += 1
                if self.desc is None:
                    self.desc = (a.get("content") or "").strip()
            elif name == "robots" and self.robots is None:
                self.robots = a.get("content") or ""
            if prop.startswith("og:") or name.startswith("twitter:"):
                self.og.setdefault(prop or name, a.get("content") or "")
            if prop == "og:image":
                self.og_image = a.get("content")
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical_count += 1
            if self.canonical is None:
                self.canonical = a.get("href")
        elif tag == "a":
            self._anchor = {"href": a.get("href"), "text": "", "rel": (a.get("rel") or "").lower(),
                            "label": a.get("aria-label") or "", "onclick": "onclick" in a}
            if a.get("href") is not None:
                self.links.append(a["href"])
        elif tag == "img":
            self.images.append(a.get("alt") if "alt" in a else None)
            self.imgs.append({k: a.get(k) for k in ("src", "alt", "width", "height", "loading", "fetchpriority")})
            if a.get("src"):
                self.files.append(a["src"])
            if self._anchor is not None and a.get("alt"):
                self._anchor["label"] = self._anchor["label"] or a["alt"]
        elif re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))
            self._heading = [int(tag[1]), ""]
        elif tag == "p":
            self._end_p()  # a paragraph left open ends where the next one starts
            self._p = ""
            if self._seen_h1 and self.first_para is None and self._para is None:
                self._para = ""
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._ld = []
        elif tag == "script" and a.get("src"):
            self.scripts += 1
        elif tag == "time" and a.get("datetime"):
            self.times += 1
        elif tag in ("ul", "ol", "table") and self._in_body and "nav" not in self._stack:
            self.lists += 1
            if tag == "table":
                self.tables += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "script" and self._ld is not None:
            self.ld.append("".join(self._ld))
            self._ld = None
        if tag == "a" and self._anchor is not None:
            self._anchor["text"] = " ".join(self._anchor["text"].split())
            self.anchors.append(self._anchor)
            self._anchor = None
        if self._heading is not None and tag == f"h{self._heading[0]}":
            self.heading_texts.append((self._heading[0], " ".join(self._heading[1].split())))
            if self._heading[0] == 1:
                self._seen_h1 = True
            self._heading = None
        if tag == "p":
            self._end_p()
        if tag == "p" and self._para is not None:
            text = " ".join(self._para.split())
            self._para = None
            if text:
                self.first_para = text
        if tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass

    def handle_data(self, data):
        if self._ld is not None:
            self._ld.append(data)
            return
        if self._in_title:
            self.title += data
            return
        if not self._in_body or (NON_CONTENT & set(self._stack)):
            return
        self.text.append(data)
        self.words += sum(1 for t in data.split() if re.search(r"\w", t))
        if self._anchor is not None:
            self._anchor["text"] += data
        if self._heading is not None:
            self._heading[1] += data
        if self._para is not None:
            self._para += data
        menu = bool(MENUS & set(self._stack))
        if self._p is not None and not menu:
            self._p += data
        if self._seen_h1 and self._opening_left > 0 and self._heading is None and not menu:
            words = data.split()[:self._opening_left]
            self._opening_left -= len(words)
            self.opening = (self.opening + " " + " ".join(words)).strip()

    def _end_p(self):
        if self._p is not None:
            text = " ".join(self._p.split())
            self._p = None
            if text:
                self.paras.append(text)

    def sentence_lengths(self):
        """How many words each sentence in the page's paragraphs has. Scraps under three words are left out."""
        out = []
        for para in self.paras:
            for s in re.split(r"(?<=[.!?])\s+", para):
                n = sum(1 for t in s.split() if re.search(r"\w", t))
                if n >= 3:
                    out.append(n)
        return out

    @property
    def indexable(self):
        return "noindex" not in (self.robots or "").lower()

    @property
    def visible(self):
        return " ".join(" ".join(self.text).split())

    @property
    def content_hash(self):
        return hashlib.sha256(self.visible.encode()).hexdigest()

    def nodes(self):
        """Every structured-data item on the page, with @graph opened up. Broken blocks are skipped."""
        out = []
        for block in self.ld:
            try:
                data = json.loads(block)
            except ValueError:
                continue
            for item in data if isinstance(data, list) else [data]:
                if isinstance(item, dict):
                    out.extend(n for n in item.get("@graph", [item]) if isinstance(n, dict))
        return out

    def types(self):
        found = set()
        for n in self.nodes():
            t = n.get("@type")
            found.update(t if isinstance(t, list) else [t] if t else [])
        return found


def read_page(raw):
    p = Page()
    p.feed(raw)
    p.raw_len = len(raw)
    p.title = p.title.strip()
    return p


def read_pages(site):
    return {site.page_name(f): read_page(f.read_text(encoding="utf-8", errors="replace")) for f in site.page_files()}
