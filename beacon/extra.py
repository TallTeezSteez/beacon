"""More checks, beyond the OpenSEO core: AI-answer readiness, structured data, robots.txt, llms.txt,
share tags, links, pictures and document basics.

Where the idea came from (all permissive licenses; the code here is written for Beacon):
  Lighthouse (Apache-2.0)        robots.txt syntax, llms.txt shape, generic link text, uncrawlable links
  SEOnaut (MIT)                  snippet blockers, sitemap mixed signals, duplicate head tags, picture sizes,
                                 document basics, unsafe links
  ai-visibility-audit (MIT)      which AI crawlers must be let in, bot user-agent tests, answer-first headings
  OpenSEO's audit skill (MIT)    the split between crawlers that fetch pages for live answers and crawlers
                                 that only gather text to train models: blocking the second kind is a choice
  claude-seo (MIT)               structured-data hygiene, title/description match, drift (see store.py)
  Google Search Central docs     required and recommended structured-data properties
"""
import datetime
import json
import re
import urllib.error
import urllib.request

# kind: (severity, what it means, how to fix it)
EXTRA_RULES = {
    # --- AI answers and crawlers
    "ai-crawler-blocked": ("critical", "robots.txt tells a search engine, or a crawler that fetches pages for live AI answers, to stay out. "
                                       "That search engine or assistant can't show or quote the site.",
                           "Let the named crawler in: remove the Disallow that covers it."),
    "ai-training-blocked": ("info", "robots.txt keeps out a crawler that gathers text to train AI models. This does not hide the site from "
                                    "live AI answers; it means future models learn less about it from the site itself.",
                            "A choice, not a mistake. Remove the Disallow if you want models to learn about the site."),
    "ai-crawler-refused": ("critical", "The live site refuses a request that says it comes from an AI crawler, even though robots.txt allows it.",
                           "Check the host's bot protection or firewall and allow that crawler."),
    "robots-syntax": ("critical", "A line in robots.txt is not valid, which can make crawlers ignore the rules around it.",
                      "Fix or remove the line."),
    "robots-no-sitemap": ("warning", "robots.txt does not say where the sitemap is.", "Add a line: Sitemap: <the sitemap's full address>."),
    "llms-missing": ("info", "There is no llms.txt, a short guide to the site for AI tools. Coding assistants read it; AI search engines "
                             "mostly don't, and Google says it is not needed. Nice to have, not a priority.",
                     "Optional: add an llms.txt that names the site and links its pages."),
    "llms-invalid": ("warning", "llms.txt is not in the shape AI assistants expect.", "Fix what the detail names."),
    "snippet-blocked": ("warning", "The page forbids search engines and AI assistants from quoting its text or pictures.",
                        "Remove nosnippet, max-snippet:0 or noimageindex unless that is on purpose."),
    "canonical-conflict": ("warning", "The live server names one official address for this page in a header, and the page itself names another. "
                                      "Search engines may pick either.",
                           "Make the two match, or remove the Link header in the host's settings."),
    "header-noindex": ("critical", "The live server tells search engines not to list this page, in a header the page itself doesn't show.",
                       "Remove the X-Robots-Tag noindex header in the host's settings."),
    "no-question-headings": ("info", "The page has fewer than two headings phrased as a question. Assistants often quote question-and-answer pairs.",
                             "Add a short questions section that answers what people ask."),
    "answer-not-first": ("info", "The first paragraph under the main heading is very short or very long, so there is no clear one-sentence answer to quote.",
                         "Open with one or two plain sentences (40 to 320 characters) that say what this is."),
    "opening-off-topic": ("info", "The first 100 words under the main heading don't use the heading's own words. Studies of AI answers find most "
                                  "quotes are lifted from a page's opening, and that pages which name their topic and answer it there are quoted more.",
                          "Say what the page is about in its first sentence, using the main heading's words, then give the short answer."),
    "long-sentences": ("info", "The page's sentences average over 25 words. Long sentences are harder to read, and harder for an assistant to lift as a clean quote.",
                       "Split long sentences. Aim for about 20 words or fewer on average."),
    "target-phrase-missing": ("info", "The phrase this page is meant to be found for is missing from a place search engines weigh most: the title, "
                                      "the main heading, or the first 100 words.",
                              "Work the phrase's words into the places the detail names, where they read naturally and are true. "
                              "The phrase is the page's entry under \"targets\" in beacon.json, or else its first starting phrase."),
    # --- structured data
    "schema-broken-node": ("critical", "An item in the page's search data has no type, a wrong vocabulary, or leftover placeholder text. It will be ignored.",
                           "Fix the item named in the detail."),
    "schema-breadcrumb": ("critical", "The breadcrumb trail in the search data is incomplete, so Google will not show it.",
                          "Each step needs its position, a name and an address; there must be at least two steps."),
    "schema-website": ("warning", "The site's own entry in the search data is missing its name or address, or sits on a page other than the home page.",
                       "Keep one WebSite entry, on the home page, with a name and the home address."),
    "schema-organization": ("warning", "The home page does not fully say who is behind the site (name, address, logo, and a profile elsewhere).",
                            "Add the missing parts to the Organization entry."),
    "schema-app": ("warning", "An app's entry in the search data is missing its name, or lists an offer with no price, or a price with no currency.",
                   "Give the app a name, a price of 0 on its offer if it is free, and a priceCurrency such as USD when it has a price."),
    "schema-local-business": ("warning", "The business's entry in the search data is missing something a map result or an assistant needs: "
                                         "its name, where it is, its phone, or its hours.",
                              "Add the parts the detail names to the LocalBusiness entry, letter for letter as they are on the Google Business Profile."),
    "schema-product": ("warning", "A product's entry in the search data has no name, or an offer with no price or no currency, so its price cannot be shown in search.",
                       "Give the product a name, and each offer a price and a priceCurrency such as USD."),
    "schema-rating": ("warning", "A star rating in the search data has no score, no count of reviews, or a score outside its own scale. Search engines ignore it.",
                      "Give the rating its ratingValue and its reviewCount, taken from real reviews only."),
    "schema-article": ("info", "An article's entry in the search data does not say its headline, who wrote it, or when it was published.",
                       "Add the parts the detail names."),
    "schema-service": ("info", "A service's entry in the search data does not say what the service is called or who provides it.",
                       "Add the parts the detail names."),
    "faq-shape": ("warning", "A question in the search data has no text or no answer.", "Give every question a name and an answer."),
    "faq-not-visible": ("warning", "A question or answer in the search data does not appear on the page. Search engines want marked-up text to be visible.",
                        "Show the same words on the page, or remove them from the search data."),
    # --- sitemap
    "sitemap-lastmod": ("warning", "A date in the sitemap is missing, unreadable or in the future.", "Write real last-changed dates."),
    "sitemap-mixed-signal": ("warning", "The sitemap lists a page that also asks not to be listed, or that names another address as official.",
                             "Take it out of the sitemap, or remove the noindex or fix the canonical."),
    # --- head and document
    "duplicate-head-tag": ("warning", "The page has more than one title, description or canonical address, so search engines must guess.",
                           "Keep exactly one of each."),
    "canonical-not-absolute": ("warning", "The page's official address is not written out in full.", "Use the full address, starting with https://."),
    "share-tags-missing": ("warning", "The page is missing a tag used when it is shared (title, description, address, picture or card type).",
                           "Add the missing share tags."),
    "share-address-mismatch": ("warning", "The address in the share tags is different from the page's official address.", "Make them the same."),
    "document-basics": ("warning", "The page is missing a basic every browser and crawler expects.", "Add what the detail names."),
    "duplicate-id": ("warning", "Two parts of the page share the same name, so a link that jumps to it may land in the wrong place.",
                     "Give each part its own id."),
    # --- links and text
    "generic-link-text": ("warning", "A link's words say nothing about where it goes (\"click here\", \"read more\").",
                          "Use words that name the destination."),
    "uncrawlable-link": ("warning", "A link has no real address or no words, so crawlers and screen readers can't use it.",
                         "Give it an address and a name."),
    "unsafe-link": ("critical", "The page links to this computer (localhost) or still holds filler text. Something unfinished shipped.",
                    "Replace the link or text."),
    "insecure-link": ("warning", "The page uses an http:// address instead of https://.", "Switch it to https://."),
    "title-off-topic": ("info", "Few of the title's words appear in the page itself, so search engines may write their own title.",
                        "Use the page's own words in the title."),
    "description-off-topic": ("info", "Few of the description's words appear in the page itself.", "Use the page's own words in the description."),
    # --- pictures
    "image-no-size": ("warning", "A picture has no width and height, so the page jumps as it loads.", "Add width and height to the picture."),
    "image-heavy": ("warning", "A picture file is over 500 KB.", "Save it smaller (webp, 1800 pixels wide at most)."),
    # --- live
    "soft-404": ("warning", "A made-up address on the live site answers as if the page exists.", "Make unknown addresses answer \"not found\" (404)."),
    "not-compressed": ("info", "The live site sends pages uncompressed, which is slower.", "Turn on compression at the host."),
    "llms-wrong-type": ("warning", "The live llms.txt is served as a web page, not as plain text.", "Serve it as text/plain."),
    "security-headers": ("info", "The live site is missing a common safety header.", "Add the header the detail names."),
}

# crawlers that fetch pages for a search index or a live answer; blocking one of these costs visibility
ANSWER_BOTS = ["Googlebot", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "Claude-SearchBot", "Claude-User", "PerplexityBot",
               "Perplexity-User", "Applebot", "DuckAssistBot"]
# crawlers that only gather text to train models; blocking one is the owner's choice
TRAINING_BOTS = ["GPTBot", "ClaudeBot", "Google-Extended", "Applebot-Extended", "CCBot", "Meta-ExternalAgent", "Amazonbot", "Bytespider"]
BOT_AGENTS = {
    "OAI-SearchBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot",
    "GPTBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.1; +https://openai.com/gptbot)",
    "ClaudeBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)",
    "PerplexityBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)",
}
BEACON_AGENT = "Beacon/1.0 (site check)"  # the name Beacon gives when it reads someone's live site
BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
REFUSED = {401, 403, 405, 406, 429, 503}
ROBOTS_WORDS = {"user-agent", "disallow", "allow", "sitemap", "crawl-delay", "clean-param", "host", "request-rate", "visit-time", "noindex"}
GENERIC_LINKS = {"click here", "click this", "go", "here", "information", "learn more", "more", "more info", "more information",
                 "right here", "read more", "see more", "start", "this"}
QUESTION_STARTS = ("who", "what", "why", "how", "when", "where", "is", "can", "does", "do", "are", "should", "which", "will")
STOP = set("a an and are as at be by for from has have how in is it its of on or that the this to was what when where which who "
           "why will with you your our we i my not no can do does".split())
LONG_SENTENCES = 25  # words a sentence, on average
PLACEHOLDERS = ("[Your", "[URL]", "[url]", "REPLACE_", "example.com/your", "Lorem ipsum")


def _plain(s):
    """Text made comparable: curly quotes straightened, spaces squeezed, lower case."""
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace(" ", " ")
    return " ".join(s.split()).lower()


def _words(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 1]


def _share_on_page(text, body_words):
    words = _words(text)
    return sum(1 for w in words if w in body_words or w + "s" in body_words or (w.endswith("s") and w[:-1] in body_words)) / len(words) if words else 1


# ---------- robots.txt

def parse_robots(text):
    """Returns (groups, sitemaps, problems). A group is (agents, rules); a rule is (allow?, path)."""
    groups, sitemaps, problems = [], [], []
    agents, rules, open_agents = [], [], False
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if ":" not in line:
            problems.append(f"line {n}: no colon in \"{line}\"")
            continue
        key, value = (x.strip() for x in line.split(":", 1))
        key = key.lower()
        if key not in ROBOTS_WORDS:
            problems.append(f"line {n}: \"{key}\" is not a robots.txt word")
            continue
        if key == "user-agent" and not value:
            problems.append(f"line {n}: User-agent names no crawler")
            continue
        if key == "user-agent":
            if not open_agents and agents:
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(value.lower())
            open_agents = True
        elif key in ("allow", "disallow"):
            if not agents:
                problems.append(f"line {n}: {key} comes before any User-agent")
                continue
            if value and not value.startswith(("/", "*")):
                problems.append(f"line {n}: \"{value}\" should start with / or *")
            if "$" in value[:-1]:
                problems.append(f"line {n}: $ may only end a pattern")
            rules.append((key == "allow", value))
            open_agents = False
        elif key == "sitemap":
            if not re.match(r"https?://", value):
                problems.append(f"line {n}: the sitemap address must be a full address")
            sitemaps.append(value)
        else:
            open_agents = False
    if agents:
        groups.append((agents, rules))
    return groups, sitemaps, problems


def robots_allows(groups, bot, path):
    """Longest matching rule wins; a tie goes to Allow. A group that names the bot beats the * group."""
    named = [r for agents, r in groups if any(a != "*" and a in bot.lower() for a in agents)]
    rules = [x for r in named for x in r] if named else [x for agents, r in groups if "*" in agents for x in r]
    best = (-1, True)
    for allow, pattern in rules:
        if not pattern:
            continue
        rx = "^" + re.escape(pattern).replace(r"\*", ".*")
        rx = rx[:-2] + "$" if pattern.endswith("$") else rx
        if re.match(rx, path) and (len(pattern), allow) > best:
            best = (len(pattern), allow)
    return best[1]


# ---------- the checks on built files

def extra_checks(site, pages, in_sitemap, report):
    live_pages = {n: p for n, p in pages.items() if n not in site.skip}
    paths = ["/"] + [f"/{n}" for n in live_pages if n != "index"]

    # robots.txt and the AI crawlers
    robots = site.built / "robots.txt"
    if robots.exists():
        groups, sitemaps, problems = parse_robots(robots.read_text(encoding="utf-8-sig"))  # -sig: a file saved by Notepad may start with a hidden mark
        for prob in problems:
            report("robots-syntax", "robots.txt", prob)
        if not sitemaps:
            report("robots-no-sitemap", "robots.txt")
        for kind, bots in (("ai-crawler-blocked", ANSWER_BOTS), ("ai-training-blocked", TRAINING_BOTS)):
            for bot in bots:
                shut = [p for p in paths if not robots_allows(groups, bot, p)]
                if shut:
                    report(kind, "robots.txt", f"{bot} is kept out of {', '.join(shut[:4])}{' and more' if len(shut) > 4 else ''}")

    # llms.txt
    llms = site.built / "llms.txt"
    if not llms.exists():
        report("llms-missing", "llms.txt")
    else:
        text = llms.read_text(encoding="utf-8-sig")
        lines = text.splitlines()
        links = re.findall(r"\[[^\]]+\]\(([^)\s]+)\)", text)
        wrong = []
        if not (lines and re.match(r"#\s+\S", lines[0])):
            wrong.append("the first line should be a heading: \"# Name\"")
        if not any(l.startswith(">") for l in lines[:25]):
            wrong.append("no one-line summary starting with > near the top")
        if not links:
            wrong.append("it links to no pages")
        if len(text) < 50:
            wrong.append("it is nearly empty")
        if re.search(r"<html|<!doctype", text, re.I):
            wrong.append("it is a web page, not plain text")
        if len(text.encode()) > 250_000:
            wrong.append("it is over 250 KB")
        listed = set()
        for href in links:
            name = site.page_of(href)
            if name is None:
                continue
            listed.add(name)
            gone = name in site.crawl.get("broken", {}) if site.remote else name not in pages and not (site.built / name).exists()
            if gone:
                wrong.append(f"it links to {href}, which is not a page")
        missing = sorted(n for n in in_sitemap if n in live_pages and n not in listed and n != "index")  # the file itself stands for the home page
        if links and missing:
            wrong.append("it leaves out: " + ", ".join(site.label(n) for n in missing[:8]) + (f" and {len(missing) - 8} more" if len(missing) > 8 else ""))
        for w in wrong:
            report("llms-invalid", "llms.txt", w)

    # the sitemap's dates and mixed signals
    sm = site.built / "sitemap.xml"
    if sm.exists():
        today = datetime.date.today()
        undated = []
        for loc, mod in re.findall(r"<url>\s*<loc>(.*?)</loc>(?:\s*<lastmod>(.*?)</lastmod>)?", sm.read_text(encoding="utf-8")):
            name = site.page_of(loc) or loc
            try:
                when = datetime.date.fromisoformat(mod[:10]) if mod else None
            except ValueError:
                when = "bad"
            if when is None:
                undated.append(name)
            elif when == "bad":
                report("sitemap-lastmod", name, f"\"{mod}\" is not a date")
            elif when > today:
                report("sitemap-lastmod", name, f"{mod} is in the future")
            p = pages.get(name)
            if p and not p.indexable:
                report("sitemap-mixed-signal", name, "listed in the sitemap but marked noindex")
            elif p and p.canonical and p.canonical.rstrip("/") != site.url_of(name).rstrip("/"):
                report("sitemap-mixed-signal", name, f"listed in the sitemap but its official address is {p.canonical}")
        if len(undated) > 10:  # a big site: one line, not hundreds
            report("sitemap-lastmod", "sitemap.xml", f"{len(undated)} addresses have no last-changed date")
        else:
            for name in undated:
                report("sitemap-lastmod", name, "no last-changed date")

    for name, p in live_pages.items():
        url = site.url_of(name)
        body_words = set(re.findall(r"[a-z0-9]+", p.visible.lower()))

        # document basics
        lacking = [what for ok, what in ((p.doctype, "the <!doctype html> line"), ((p.charset or "") == "utf-8", "charset utf-8"),
                                         (bool(p.lang), "a language on <html>"), (p.viewport, "the viewport tag for phones")) if not ok]
        if lacking:
            report("document-basics", name, "missing " + ", ".join(lacking))
        for what, n in (("title", p.title_count), ("description", p.desc_count), ("canonical", p.canonical_count)):
            if n > 1:
                report("duplicate-head-tag", name, f"{n} {what} tags")
        for ident, n in p.id_counts.items():
            if n > 1:
                report("duplicate-id", name, f'id="{ident}" is used {n} times')
        if p.canonical and not re.match(r"https?://", p.canonical):
            report("canonical-not-absolute", name, p.canonical)

        # share tags
        if p.indexable:
            lost = [t for t in ("og:title", "og:description", "og:url", "og:image", "twitter:card") if not p.og.get(t)]
            if lost:
                report("share-tags-missing", name, ", ".join(lost))
            if p.og.get("og:url") and p.canonical and p.og["og:url"].rstrip("/") != p.canonical.rstrip("/"):
                report("share-address-mismatch", name, f"{p.og['og:url']} vs {p.canonical}")
        if re.search(r"nosnippet|max-snippet\s*:\s*0\b|noimageindex", p.robots or "", re.I):
            report("snippet-blocked", name, p.robots)

        # links and text
        for a in p.anchors:
            href = a["href"]
            if href is None or href.strip() in ("", "#") and a["onclick"] or (href or "").lower().startswith("javascript:"):
                report("uncrawlable-link", name, f"\"{a['text'][:40] or 'a link'}\" has no real address")
                continue
            if not a["text"] and not a["label"]:
                report("uncrawlable-link", name, f'the link to "{href}" has no words')
            if re.match(r"https?://(localhost|127\.0\.0\.1)", href, re.I):
                report("unsafe-link", name, f"links to {href}")
            elif href.lower().startswith("http://"):
                report("insecure-link", name, href)
            text = a["text"].strip().lower().rstrip(".!")
            if text in GENERIC_LINKS and "nofollow" not in a["rel"] and not href.startswith(("#", "mailto:")):
                report("generic-link-text", name, f'"{a["text"]}" links to {href}')
        if "lorem ipsum" in p.visible.lower():
            report("unsafe-link", name, "filler text (lorem ipsum) is on the page")
        if p.words >= 50:
            if p.title and _share_on_page(p.title, body_words) < 0.3:
                report("title-off-topic", name, p.title)
            if p.desc and _share_on_page(p.desc, body_words) < 0.2:
                report("description-off-topic", name)

        # pictures
        for im in p.imgs:
            src = im.get("src") or ""
            if not (im.get("width") and im.get("height")):
                report("image-no-size", name, src)
            if src.lower().startswith("http://"):
                report("insecure-link", name, src)
            f = site.built / site.inside(name, src.split("?")[0])
            if not re.match(r"(?:[a-z]+:|//)", src) and f.is_file() and f.stat().st_size > 500_000:
                report("image-heavy", name, f"{src.split('?')[0]} is {f.stat().st_size // 1024} KB")

        # answer-first writing (pages with real reading on them, not lists and small print)
        if p.indexable and p.words >= 500:
            questions = [t for lvl, t in p.heading_texts if lvl in (2, 3) and (t.rstrip().endswith("?") or t.lower().split(" ")[0] in QUESTION_STARTS)]
            if len(questions) < 2:
                report("no-question-headings", name, f"{len(questions)} found")
            if p.first_para is not None and not 40 <= len(p.first_para) <= 320:
                report("answer-not-first", name, f"the first paragraph is {len(p.first_para)} characters")

        # the opening, the sentences, and the phrase the page is meant to be found for
        h1 = next((t for lvl, t in p.heading_texts if lvl == 1), "")
        if p.indexable and p.words >= 300 and not opens_on_topic(p):
            report("opening-off-topic", name, f"main heading: \"{h1[:70]}\"")
        lengths = p.sentence_lengths()
        if p.indexable and len(lengths) >= 10 and sum(lengths) / len(lengths) > LONG_SENTENCES:
            report("long-sentences", name, f"{sum(lengths) / len(lengths):.0f} words a sentence on average, across {len(lengths)} sentences")
        target = target_phrase(site, name)
        if target and p.indexable:
            lacking = [where for where, text in (("the title", p.title), ("the main heading", h1), ("the first 100 words", p.opening))
                       if _share_on_page(target, set(re.findall(r"[a-z0-9]+", text.lower()))) < 1]
            if lacking:
                report("target-phrase-missing", name, f"\"{target}\" is not in " + ", ".join(lacking))

        _schema(site, name, p, url, report)


# The kinds of local business people most often mark up. schema.org lists many more; these all need the same four things.
LOCAL_BUSINESS = {"LocalBusiness", "HVACBusiness", "Plumber", "Electrician", "HomeAndConstructionBusiness", "GeneralContractor",
                  "RoofingContractor", "HousePainter", "Locksmith", "MovingCompany", "ProfessionalService", "AutoRepair", "AutomotiveBusiness",
                  "Store", "Restaurant", "FoodEstablishment", "Dentist", "MedicalBusiness", "LegalService", "Attorney", "AccountingService",
                  "FinancialService", "InsuranceAgency", "RealEstateAgent", "HealthAndBeautyBusiness", "LodgingBusiness", "ChildCare",
                  "EmergencyService", "SelfStorage", "TravelAgency", "SportsActivityLocation", "EntertainmentBusiness"}
ARTICLES = {"Article", "BlogPosting", "NewsArticle", "TechArticle"}


def _types(node):
    t = node.get("@type")
    return set(t if isinstance(t, list) else [t] if t else [])


def schema_types(pages, site):
    """Every kind of search-data item found on the site's pages, for the snapshot."""
    return sorted({t for name, p in pages.items() if name not in site.skip for n in p.nodes() for t in _types(n) if isinstance(t, str)})


def _offer_gaps(offers, free_needs_no_currency=False):
    """What an offer (or a list of them) is missing, as plain phrases. A price range (AggregateOffer) counts by its low price."""
    out = []
    for offer in offers if isinstance(offers, list) else [offers] if offers else []:
        if not isinstance(offer, dict):
            continue
        price = offer.get("price") if offer.get("price") not in (None, "") else offer.get("lowPrice")
        if price in (None, ""):
            out.append("an offer has no price")
            continue
        free = str(price).strip() in ("0", "0.0", "0.00")
        if not offer.get("priceCurrency") and not (free and free_needs_no_currency):
            out.append(f"an offer priced {price} has no currency (priceCurrency)")
    return out


def _rating_gap(rating):
    """What is wrong with a star rating, or an empty string."""
    value = rating.get("ratingValue")
    if value in (None, ""):
        return "the rating has no score (ratingValue)"
    if rating.get("reviewCount") in (None, "") and rating.get("ratingCount") in (None, ""):
        return "the rating does not say how many reviews it is from (reviewCount)"
    try:
        score = float(str(value).replace(",", "."))
        low, high = float(rating.get("worstRating") or 1), float(rating.get("bestRating") or 5)
    except ValueError:
        return f"the rating's score is not a number: {value}"
    if not low <= score <= high:
        return f"the score {value} is outside its scale of {low:g} to {high:g}"
    return ""


def header_canonical(link):
    """The official address a server names in its Link header, or an empty string."""
    for part in (link or "").split(","):
        found = re.match(r"\s*<([^>]+)>(.*)", part)
        if found and re.search(r"rel\s*=\s*\"?[^\";]*\bcanonical\b", found.group(2), re.I):
            return found.group(1).strip()
    return ""


def _schema(site, name, p, url, report):
    visible = _plain(p.visible)
    for block in p.ld:
        try:
            data = json.loads(block)
        except ValueError:
            continue  # audit.py already reports a block that does not parse
        ctx = data.get("@context") if isinstance(data, dict) else None
        if isinstance(data, dict) and "schema.org" not in str(ctx):
            report("schema-broken-node", name, "@context is not schema.org")
        for mark in PLACEHOLDERS:
            if mark in block:
                report("schema-broken-node", name, f"leftover placeholder text: {mark}")
    nodes = p.nodes()
    for n in nodes:
        t = n.get("@type")
        types = set(t if isinstance(t, list) else [t] if t else [])
        if not types:
            report("schema-broken-node", name, "an item has no @type")
            continue
        if "BreadcrumbList" in types:
            items = n.get("itemListElement") or []
            items = [it for it in (items if isinstance(items, list) else [items]) if isinstance(it, dict)]
            if len(items) < 2:
                report("schema-breadcrumb", name, "fewer than two steps")
            for i, it in enumerate(items):
                inner = it.get("item") if isinstance(it.get("item"), dict) else {}  # a step may carry its name inside "item"
                lacking = [k for k in ("position", "name") if it.get(k) in (None, "") and not (k == "name" and inner.get("name"))]
                if i < len(items) - 1 and not it.get("item"):
                    lacking.append("item")
                if lacking:
                    report("schema-breadcrumb", name, f"step {i + 1} is missing {', '.join(lacking)}")
        if "WebSite" in types:
            if not (n.get("name") and n.get("url")):
                report("schema-website", name, "no name or address")
            if name != "index":
                report("schema-website", name, "the WebSite entry belongs on the home page only")
        if types & {"SoftwareApplication", "VideoGame", "MobileApplication", "WebApplication"}:
            if not n.get("name"):
                report("schema-app", name, "the app has no name")
            for lack in _offer_gaps(n.get("offers"), free_needs_no_currency=True):
                report("schema-app", name, lack)
        if types & LOCAL_BUSINESS:
            lacking = [label for label, there in (
                ("its name", n.get("name")),
                ("where it is (an address, or the towns it serves under areaServed)", n.get("address") or n.get("areaServed")),
                ("its phone (telephone)", n.get("telephone")),
                ("its hours (openingHoursSpecification)", n.get("openingHoursSpecification") or n.get("openingHours")),
            ) if not there]
            if lacking:
                report("schema-local-business", name, "missing " + ", ".join(lacking))
        if "Product" in types:
            if not n.get("name"):
                report("schema-product", name, "the product has no name")
            for lack in _offer_gaps(n.get("offers")):
                report("schema-product", name, lack)
        if types & ARTICLES:
            lacking = [k for k in ("headline", "author", "datePublished") if not n.get(k)]
            if lacking:
                report("schema-article", name, "missing " + ", ".join(lacking))
        if "Service" in types:
            lacking = [k for k in ("name", "provider") if not n.get(k)]
            if lacking:
                report("schema-service", name, "missing " + ", ".join(lacking))
        rating = n.get("aggregateRating")
        if isinstance(rating, dict):
            lack = _rating_gap(rating)
            if lack:
                report("schema-rating", name, lack)
        if "FAQPage" in types:
            main = n.get("mainEntity") or []
            for q in main if isinstance(main, list) else [main]:  # one question may be written without a list
                if not isinstance(q, dict):
                    continue
                question = q.get("name") or ""
                answer = (q.get("acceptedAnswer") or {}).get("text") or ""
                if not question or not answer:
                    report("faq-shape", name, question[:60] or "a question with no text")
                    continue
                for label, text in (("question", question), ("answer", answer)):
                    if _plain(text) not in visible:
                        report("faq-not-visible", name, f"{label}: \"{text[:70]}\"")
    if name == "index":
        # a local business entry says who is behind the site just as an Organization entry does
        org = next((n for n in nodes if ({"Organization"} | LOCAL_BUSINESS) & _types(n)), None)
        if org is None:
            report("schema-organization", name, "no Organization entry")
        else:
            lacking = [k for k in ("name", "url", "logo", "sameAs") if not org.get(k)]
            if lacking:
                report("schema-organization", name, "missing " + ", ".join(lacking))


# ---------- can an AI quote this page?

def target_phrase(site, name):
    """The phrase a page is meant to be found for: its "targets" entry in beacon.json, or else its first starting phrase."""
    seeds = site.seeds.get(name) or []
    return str(site.targets.get(name) or (seeds[0] if seeds else "")).strip()


def opens_on_topic(p):
    """True when the first 100 words use at least half of the main heading's own words. A page with no main
    heading, or with too little under it to judge (under 20 words), is not marked down here."""
    h1 = next((t for lvl, t in p.heading_texts if lvl == 1), "")
    if not _words(h1) or len(p.opening.split()) < 20:
        return True
    return _share_on_page(h1, set(re.findall(r"[a-z0-9]+", p.opening.lower()))) >= 0.5


def answer_signals(p):
    """What studies of AI answers link to a page being quoted, read off the page as plain facts. None is a
    promise: Google's own guide says pages written well for people are what its AI features pick up."""
    nodes = p.nodes()
    kinds = p.types()
    return {
        "answer_first": p.first_para is not None and 40 <= len(p.first_para) <= 320,
        "on_topic": opens_on_topic(p),
        "fact_up_top": bool(re.search(r"\d", p.opening)),
        "questions": sum(1 for lvl, t in p.heading_texts if lvl in (2, 3) and (t.rstrip().endswith("?") or t.lower().split(" ")[0] in QUESTION_STARTS)),
        "figures": len(re.findall(r"(?<![\w.])\d[\d,.]*%?", p.visible)),
        "lists": p.lists,
        "dated": p.times > 0 or any(n.get("dateModified") or n.get("datePublished") for n in nodes),
        "names_who": bool(p.author) or any(n.get("author") or n.get("publisher") for n in nodes) or bool(kinds & {"Organization", "Person", "LocalBusiness"}),
    }


# ---------- the checks that need the live site

def _fetch(url, agent=BROWSER, extra=None):
    """(status, headers, first bytes) without following redirects off the answer we want to see."""
    req = urllib.request.Request(url, headers={"User-Agent": agent, **(extra or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.headers, r.read(2000)
    except urllib.error.HTTPError as e:
        return e.code, e.headers, b""
    except urllib.error.URLError:
        return 0, {}, b""


def live_extra(site, pages, report):
    home = site.url + "/"
    plain = BEACON_AGENT if site.remote else BROWSER  # on your own built site the comparison is with a browser; elsewhere Beacon keeps its own name
    status, headers, _ = _fetch(home, agent=plain, extra={"Accept-Encoding": "gzip, br"})
    if status == 0:
        return  # audit.py already reports a site that does not answer
    if (headers.get("Content-Encoding") or "").lower() not in ("gzip", "br", "zstd"):
        report("not-compressed", "index")
    for header, label in (("Strict-Transport-Security", "Strict-Transport-Security (always use https)"),
                          ("X-Content-Type-Options", "X-Content-Type-Options: nosniff"), ("Content-Security-Policy", "Content-Security-Policy")):
        if not headers.get(header):
            report("security-headers", "index", label)
    for bot, agent in BOT_AGENTS.items():
        code, _, _ = _fetch(home, agent=agent)
        if code in REFUSED:
            report("ai-crawler-refused", "index", f"{bot} got {code}")
        elif code and code != status:
            report("ai-crawler-refused", "index", f"{bot} got {code}, {'Beacon' if site.remote else 'a browser'} got {status}")
    for name in sorted(n for n in pages if n not in site.skip and not site.remote):  # an address site's headers were kept by the crawl
        code, h, _ = _fetch(site.url_of(name))
        tag = (h.get("X-Robots-Tag") or "").lower() if code else ""
        if re.search(r"noindex|\bnone\b", tag):
            report("header-noindex", name, f"X-Robots-Tag: {tag}")
        named, own = header_canonical(h.get("Link") if code else ""), pages[name].canonical or ""
        if named and own and named.rstrip("/") != own.rstrip("/"):
            report("canonical-conflict", name, f"the header says {named}, the page says {own}")
    code, _, _ = _fetch(site.url + "/this-page-should-not-exist-7f3a", agent=plain)
    if code == 200:
        report("soft-404", "index", "a made-up address answered 200")
    if (site.built / "llms.txt").exists():
        code, h, _ = _fetch(site.url + "/llms.txt", agent=plain)
        if code == 200 and "text/plain" not in (h.get("Content-Type") or ""):
            report("llms-wrong-type", "llms.txt", h.get("Content-Type") or "no type")
