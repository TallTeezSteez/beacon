"""Can an AI answer quote this page? A score, and the facts behind it.

The signals are the page-level things a 2026 position-controlled study of AI citations found
matter (Lee, "I Rank on Page 1 -- What Gets Me Cited by AI?", Zenodo 10.5281/zenodo.19432599,
CC BY 4.0): comparison structure, how well the page covers the words people ask with, subheading
depth, how many concrete figures it carries, and a plain factual voice rather than a personal blog
tone. The study controlled for Google position, so these are page facts, not a promise of rank.

This module only reads pages Beacon already has. It makes no request and needs no key. The score
is a 0-100 reading of those facts, not a measurement of what any AI engine will do: the engines do
not publish their ranking rules, and a single answer changes from run to run.
"""
import re

from .extra import QUESTION_STARTS, _words, opens_on_topic

CONTENT_WORDS = 300   # under this a page is usually a menu, a contact card or a stub: not scored
RICH_WORDS = 500      # the checks below only speak about pages with real reading on them
NUMBER = re.compile(r"(?<![\w.])\d[\d,.]*\s*(?:%|percent\b|million\b|billion\b|thousand\b|x\b|ms\b|"
                    r"seconds?\b|minutes?\b|hours?\b|days?\b|weeks?\b|months?\b|years?\b|kb\b|mb\b|gb\b)?", re.I)
FIRST_PERSON = re.compile(r"\b(I|we|We|my|My|our|Our|me|Me)\b")
COMPARE = re.compile(r"\b(vs\.?|versus|compare|comparison|alternatives?|best .+ for)\b", re.I)

RULES = {
    "no-comparison-section": ("info", "The page never compares its subject with the other choices. AI answers quote comparison "
                                      "tables and side-by-side sections more than any other page shape.",
                              "Add a short, honest comparison: the two or three real alternatives, what each is best at, and a table "
                              "a reader can scan."),
    "shallow-subheadings": ("info", "A long page has fewer than three section headings, so it reads as one wall of text. Answer "
                                    "engines lift short sections under clear headings.",
                            "Break the page into sections with a heading every 150 to 300 words; use smaller headings inside them."),
    "few-facts": ("info", "The page has very few concrete numbers. AI answers prefer pages that carry a real figure, a date or a "
                          "measured result they can repeat.",
                  "Add the numbers you already know: prices, sizes, times, counts, dates. Say where each one comes from."),
    "blog-tone": ("info", "The page talks about itself in the first person (\"I\", \"we\", \"my\"). The study found pages written as a "
                          "personal story are cited less than pages that state facts plainly.",
                  "Keep the facts, drop the diary voice: \"I built this in a weekend\" becomes \"It takes a weekend to build\"."),
    "no-author": ("info", "A long page does not name the person or team behind it. A named author is one of the trust signals AI "
                          "answers use when they choose a source.",
                  "Add a short byline and put the same name in the page's search data (Article.author, or Organization for a team)."),
    "same-target": ("warning", "Two pages are aimed at the same phrase, so they compete with each other and search engines must choose.",
                    "Give each page its own phrase, or merge the pages into one stronger page."),
}

# The score parts, in the order a reader meets them. Weights add to 100.
PARTS = (
    ("answer", "A short answer under the main heading", 12),
    ("topic", "The opening names the topic", 8),
    ("target", "The page covers the phrase it targets", 10),
    ("sections", "Enough section headings", 10),
    ("depth", "Smaller headings inside sections", 6),
    ("compare", "A comparison a reader can scan", 12),
    ("facts", "Concrete numbers", 10),
    ("questions", "Headings written as questions", 10),
    ("lists", "Lists or tables", 5),
    ("dated", "A visible date", 6),
    ("author", "A name behind the page", 6),
    ("links", "Links to related pages", 5),
)

LABELS = ((85, "strong"), (70, "good"), (55, "getting there"), (40, "weak"), (0, "thin"))


def label(score):
    return next(word for floor, word in LABELS if score >= floor)


def _ratio(n, d):
    return min(1.0, n / d) if d else 0.0


def _schema_types(p):
    return p.types()


def _has_author(p, kinds):
    return bool(p.author) or bool(kinds & {"Person", "Organization", "LocalBusiness"}) or any(
        n.get("author") or n.get("publisher") for n in p.nodes())


def _has_date(p, nodes):
    return p.times > 0 or any(n.get("dateModified") or n.get("datePublished") for n in nodes)


def _target_coverage(target, p):
    """How much of the target phrase's own words the page uses, 0 to 1. The exact phrase scores highest."""
    words = _words(target or "")
    if not words:
        return 1.0
    body = set(re.findall(r"[a-z0-9]+", p.visible.lower()))
    have = sum(1 for w in words if w in body)
    exact = 1.0 if " ".join(words) in " ".join(p.visible.lower().split()) else 0.0
    return round(0.75 * have / len(words) + 0.25 * exact, 3)


def page_signals(p, target=""):
    """Every fact the score uses, as plain numbers and booleans, so the dashboard can show its work."""
    nodes = p.nodes()
    kinds = _schema_types(p)
    h2 = sum(1 for level in p.headings if level == 2)
    h3 = sum(1 for level in p.headings if level == 3)
    questions = sum(1 for level, text in p.heading_texts
                    if level in (2, 3) and (text.rstrip().endswith("?") or text.lower().split(" ")[0] in QUESTION_STARTS))
    numbers = len(NUMBER.findall(p.visible))
    per_100 = round(numbers * 100 / p.words, 2) if p.words else 0.0
    first_person = len(FIRST_PERSON.findall(p.visible))
    first_person_100 = round(first_person * 100 / p.words, 2) if p.words else 0.0
    compare = p.tables > 0 or any(COMPARE.search(text) for _, text in p.heading_texts)
    author = _has_author(p, kinds)
    return {
        "words": p.words,
        "scored": p.words >= CONTENT_WORDS and p.indexable,
        "h2": h2, "h3": h3, "tables": p.tables,
        "questions": questions,
        "numbers": numbers, "numbers_per_100": per_100,
        "first_person": first_person, "first_person_per_100": first_person_100,
        "comparison": compare,
        "answer_first": p.first_para is not None and 40 <= len(p.first_para) <= 320,
        "on_topic": opens_on_topic(p),
        "target_coverage": _target_coverage(target, p),
        "dated": _has_date(p, nodes),
        "author": author,
        "lists": p.lists,
        "links": len(p.links),
        "schema": sorted(kinds),
        "faq_schema": "FAQPage" in kinds,
    }


def score(s):
    """0 to 100, and the same score broken into its parts. A part is a 0-1 share of its weight."""
    parts = {
        "answer": 1.0 if s["answer_first"] else 0.0,
        "topic": 1.0 if s["on_topic"] else 0.0,
        "target": max(0.0, min(1.0, (s["target_coverage"] - 0.4) / 0.6)),
        "sections": 1.0 if s["words"] < RICH_WORDS else _ratio(s["h2"], 3),
        "depth": 1.0 if s["h3"] and s["h2"] else 0.0,
        "compare": 1.0 if s["comparison"] else 0.0,
        "facts": _ratio(s["numbers_per_100"], 0.7),
        "questions": _ratio(s["questions"], 2),
        "lists": _ratio(s["lists"], 2),
        "dated": 1.0 if s["dated"] else 0.0,
        "author": 1.0 if s["author"] else 0.0,
        "links": _ratio(s["links"], 3),
    }
    total = sum(weight * parts[key] for key, _, weight in PARTS)
    return round(total), {key: round(parts[key], 3) for key, _, _ in PARTS}


def analyze(site, pages):
    """One entry per page: the signals, the score and its parts. This is what the dashboard and helpers read."""
    out = {}
    for name, p in sorted(pages.items()):
        if name in site.skip:
            continue
        from .extra import target_phrase
        s = page_signals(p, target_phrase(site, name))
        value, parts = score(s)
        out[name] = {"score": value, "label": label(value), "parts": parts, "signals": s}
    scored = [row["score"] for row in out.values() if row["signals"]["scored"]]
    return {"pages": out, "average": round(sum(scored) / len(scored)) if scored else None,
            "scored_pages": len(scored), "total_pages": len(out)}


def checks(site, pages, report):
    """The few new rules. All are info except a shared target, so they guide without crying wolf."""
    targets = {}
    for name, p in pages.items():
        if name in site.skip or not p.indexable or p.words < RICH_WORDS:
            continue
        s = page_signals(p, "")
        if not s["comparison"]:
            report("no-comparison-section", name, f"{s['words']} words, no table and no comparison heading")
        if s["h2"] < 3:
            report("shallow-subheadings", name, f"{s['h2']} section headings across {s['words']} words")
        if s["numbers_per_100"] < 0.5:
            report("few-facts", name, f"{s['numbers']} numbers across {s['words']} words")
        if s["first_person_per_100"] > 1.5:
            report("blog-tone", name, f"first person {s['first_person']} times across {s['words']} words")
        if s["words"] >= 800 and not s["author"]:
            report("no-author", name, "no byline and no author in the search data")
        target = (site.targets.get(name) or "").strip().lower()
        if target:
            targets.setdefault(target, []).append(name)
    for target, names in targets.items():
        if len(names) > 1:
            report("same-target", names[0], f"\"{target}\" is also the target of {', '.join(names[1:])}")
