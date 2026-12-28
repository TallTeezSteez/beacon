"""Two things a crawler can see that a page-by-page check cannot: pages that are nearly the same,
and pages that should link to each other but do not.

Both are read from the pages Beacon already has. Nothing is fetched. A suggestion is a suggestion:
Beacon never edits a site.
"""
import collections
import math
import re

NEAR_DUPLICATE = 0.78   # cosine over the words each page actually uses; exact copies are caught elsewhere
MIN_WORDS = 200         # shorter pages share too many ordinary words to compare fairly
MIN_TERMS = 40          # after shared boilerplate is removed, a real page still has this much of its own text
MAX_SUGGESTIONS = 40

RULES = {
    "near-duplicate": ("warning", "Two pages say almost the same thing in different words, so search engines see one page "
                                  "repeated and split the credit.",
                       "Merge them, or give each one a different job and rewrite the overlap."),
    "link-opportunity": ("info", "One page names another page's subject but never links to it. A link would help both the reader "
                                 "and search engines.",
                         "Add a link, using the other page's own words as the link text."),
}


def _counts(text):
    return collections.Counter(w for w in re.findall(r"[a-z]{4,}", text.lower()))


def _cosine(a, b):
    if not a or not b:
        return 0.0
    common = set(a) & set(b)
    top = sum(a[w] * b[w] for w in common)
    return top / (math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values())))


def near_duplicates(pages, site):
    """Pairs of pages whose own paragraphs overlap heavily, as (page A, page B, similarity). Boilerplate that
    appears on most pages is removed first, so a shared menu does not make every page look alike."""
    body = {n: " ".join(p.paras) for n, p in pages.items() if n not in site.skip and p.words >= MIN_WORDS}
    if len(body) < 2:
        return []
    counts = {n: _counts(text) for n, text in body.items()}
    common = collections.Counter()
    for c in counts.values():
        common.update(set(c))
    boilerplate = {w for w, n in common.items() if n >= max(3, len(counts) - 1)}
    for n in counts:
        for w in boilerplate:
            counts[n].pop(w, None)
    counts = {n: c for n, c in counts.items() if sum(c.values()) >= MIN_TERMS}  # a page left with a few words is not compared
    names = sorted(counts)
    pairs = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            sim = _cosine(counts[a], counts[b])
            if sim >= NEAR_DUPLICATE:
                pairs.append((a, b, round(sim, 2)))
    return sorted(pairs, key=lambda row: -row[2])


def _phrases(site, name, p):
    """Names a reader would use for a page: its target phrase, title, main heading and label."""
    from .extra import target_phrase
    h1 = next((text for level, text in p.heading_texts if level == 1), "")
    out = []
    for text in (target_phrase(site, name), p.title, h1, site.label(name)):
        text = " ".join((text or "").split())
        if 2 <= len(text.split()) <= 8 and text.lower() not in ("home", "index"):
            out.append(text)
    return list(dict.fromkeys(out))


def opportunities(site, pages, targets):
    """Pages that mention another page's subject in their text but never link there. `targets` is the outgoing
    page map audit.py already built, so no link is resolved twice."""
    rows = []
    for name, p in sorted(pages.items()):
        if name in site.skip or not p.indexable or p.words < 120:
            continue
        text = " ".join(p.visible.lower().split())
        if not text:
            continue
        linked = targets.get(name, set())
        for other, q in sorted(pages.items()):
            if other == name or other in linked or other in site.skip:
                continue
            for phrase in _phrases(site, other, q):
                if phrase.lower() in text:
                    rows.append({"page": name, "to": other, "anchor": phrase, "words": len(phrase.split())})
                    break
    rows.sort(key=lambda r: (-r["words"], r["page"], r["to"]))
    return rows[:MAX_SUGGESTIONS]


def checks(site, pages, targets, report):
    for a, b, sim in near_duplicates(pages, site):
        report("near-duplicate", a, f"{round(sim * 100)}% the same words as {site.label(b)}")
    for row in opportunities(site, pages, targets):
        report("link-opportunity", row["page"], f'names "{row["anchor"]}" but does not link to {site.label(row["to"])}')
