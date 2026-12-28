"""Turns a check into a short, ordered plan a person or an AI helper can follow.

The check says what is wrong. This says what to do first, in what order, and why it matters. Every
action comes from a rule Beacon already printed, so the plan never invents work. The brief is the same
plan written for a chat assistant: it carries the site's real page facts, the rules, and the guard
rails (do not invent facts, ask before deleting, check again after each change).
"""
import datetime

from . import audit, store

# How long a fix usually takes, and how much it usually moves the needle. Used only to order the plan.
EFFORT = {"quick": 1, "medium": 2, "long": 3}
IMPACT = {"high": 3, "medium": 2, "low": 1}

# The actions worth writing by hand. Everything else falls back to the rule's own plain words.
RECIPES = {
    "missing-title": ("Give every page its own title", "quick", "high", [
        "Open the page's HTML and find the <title> line in its head.",
        "Write 50 to 60 characters that say what the page is and include the phrase it targets.",
        "Use a different title on every page. Check again when done."]),
    "missing-meta-description": ("Write a description for every page", "quick", "medium", [
        "In the page's head, add <meta name=\"description\" content=\"...\">.",
        "Aim for 70 to 160 characters: what the page offers and one reason to click.",
        "Do not copy the same description onto other pages."]),
    "missing-h1": ("Give each page one main heading", "quick", "high", [
        "Add one <h1> near the top that says what the page is about.",
        "Make every other heading an <h2> or smaller."]),
    "multiple-h1": ("Keep one main heading per page", "quick", "medium", [
        "Pick the heading that best names the page and keep it as the only <h1>.",
        "Change the others to <h2>."]),
    "thin-content": ("Make short pages worth reading, or fold them in", "long", "medium", [
        "Decide what job the page does. If it is a stub, merge it into a fuller page.",
        "If it should stand alone, add the details a reader came for: what it is, who it is for, what it costs, what happens next."]),
    "ai-crawler-blocked": ("Let the answer crawlers in", "quick", "high", [
        "Open robots.txt and find the User-agent group named in the detail.",
        "Remove the Disallow line that covers the page, or change it to Allow.",
        "Save, then check again."]),
    "ai-crawler-refused": ("Let AI crawlers past the firewall", "medium", "high", [
        "Open the host's bot protection (Cloudflare, Vercel, your firewall).",
        "Allow the named crawler, or turn off the challenge for it.",
        "Ask the host's support if you cannot find the switch."]),
    "robots-syntax": ("Fix the broken line in robots.txt", "quick", "high", [
        "Open robots.txt and find the line number in the detail.",
        "A rule needs User-agent: first, then Allow: or Disallow: on its own line.",
        "Delete the line if you do not need it."]),
    "bad-structured-data": ("Repair the broken search data", "medium", "high", [
        "Open the page and find the <script type=\"application/ld+json\"> block.",
        "Paste it into a JSON checker and fix the comma or bracket it names.",
        "Keep one @context and give every item an @type."]),
    "schema-broken-node": ("Repair the search-data item", "medium", "medium", [
        "Find the JSON-LD block and the item named in the detail.",
        "Give it @type, remove placeholder text, and check the commas."]),
    "schema-organization": ("Say who is behind the site", "quick", "medium", [
        "On the home page, add an Organization item to the JSON-LD.",
        "Include name, url, logo and one sameAs profile (GitHub, LinkedIn, X)."]),
    "no-comparison-section": ("Add one honest comparison", "medium", "high", [
        "Pick the two or three things a reader would compare you with.",
        "Add a small table: option, best for, price or effort, one caveat.",
        "Keep it factual. A comparison that hides the trade-offs is not trusted."]),
    "few-facts": ("Add the numbers you already know", "quick", "high", [
        "List the real numbers: price, size, time, count, date, measured result.",
        "Put the strongest one in the first 100 words and the rest where they belong.",
        "Say where each number comes from. Never make one up."]),
    "blog-tone": ("Take the diary voice out", "medium", "medium", [
        "Search the page for I, we, my and our.",
        "Rewrite each sentence so it states the fact: \"I built it in a weekend\" becomes \"It takes a weekend to build\".",
        "Keep one personal sentence if it carries real experience."]),
    "shallow-subheadings": ("Break the page into sections", "medium", "medium", [
        "Add a heading every 150 to 300 words, each naming what its section answers.",
        "Use <h2> for sections and <h3> for the parts inside them."]),
    "no-author": ("Put a name behind the page", "quick", "medium", [
        "Add a short byline: who wrote it and why they can be trusted.",
        "Put the same name in Article.author in the search data, or Organization for a team."]),
    "near-duplicate": ("Merge or split the look-alike pages", "long", "high", [
        "Read both pages side by side and pick the one that should survive.",
        "Move anything unique into it, then point the other page at it or delete it.",
        "If both should exist, give each a different job and rewrite the shared text."]),
    "link-opportunity": ("Add the links a reader would expect", "quick", "medium", [
        "On the first page, find the sentence that names the other page's subject.",
        "Link those words to the other page. Use its own words, not \"click here\"."]),
    "unsafe-link": ("Remove the unfinished link or filler", "quick", "high", [
        "Find the localhost link or the lorem-ipsum text in the page.",
        "Replace it with the real address, or delete it before the page ships."]),
    "llms-invalid": ("Fix the shape of llms.txt", "quick", "low", [
        "Start the file with \"# Your site's name\".",
        "Put a one-line summary that starts with > under it.",
        "Link the main pages as \"- [Page name](full address): one line\".",
        "Save it as plain text, not as a web page."]),
    "robots-no-sitemap": ("Point robots.txt at the sitemap", "quick", "medium", [
        "Add one line to robots.txt: Sitemap: https://your-site/sitemap.xml",
        "Use the full address, with https://."]),
    "share-tags-missing": ("Add the tags a share needs", "quick", "medium", [
        "In the head, add og:title, og:description, og:url, og:image and twitter:card.",
        "Use the same words and address as the page's title, description and canonical."]),
    "image-no-size": ("Give every picture a size", "quick", "medium", [
        "Add width and height attributes to each <img>, in the picture's real pixels.",
        "This stops the page jumping while it loads."]),
    "generic-link-text": ("Name where each link goes", "quick", "medium", [
        "Replace \"click here\" or \"read more\" with the destination's own words.",
        "Example: \"click here\" becomes \"the tea brewing guide\"."]),
    "broken-anchor": ("Fix the links that jump nowhere", "quick", "medium", [
        "Find the link ending in #the-name in the detail.",
        "Add id=\"the-name\" to the heading or paragraph it should land on, or correct the link."]),
    "ai-training-blocked": ("Decide whether training crawlers may read the site", "quick", "low", [
        "This is a choice, not a fault: live AI answers can still use the site either way.",
        "If you want future models to learn from it, remove the Disallow for the named crawler.",
        "If not, leave it alone and move on."]),
    "faq-not-visible": ("Show the FAQ words on the page", "quick", "medium", [
        "Either put the exact question and answer on the page as visible text,",
        "or remove them from the FAQ search data. Search engines want the two to match."]),
    "same-target": ("Give each page its own phrase", "medium", "medium", [
        "Decide which page should own the phrase.",
        "Change the other page's target in beacon.json, or merge the pages."]),
    "orphan-page": ("Link to the page nobody links to", "quick", "medium", [
        "Add a link from the home page, the menu, or a related page.",
        "Use words that say where the link goes."]),
    "broken-internal-link": ("Fix the links that go nowhere", "quick", "high", [
        "Open the page and find the link named in the detail.",
        "Point it at the real page, or remove it."]),
    "missing-file": ("Add the missing picture or file", "quick", "medium", [
        "Put the file at the address the page asks for, or correct the address.",
        "Check the page in a browser before shipping."]),
    "images-missing-alt": ("Describe the pictures", "quick", "medium", [
        "For each picture, add alt=\"...\" saying what it shows.",
        "Leave alt empty only when the picture is pure decoration."]),
    "no-question-headings": ("Ask the questions people type", "medium", "medium", [
        "Turn two section headings into the questions a reader would ask.",
        "Answer each in the first sentence under it."]),
    "answer-not-first": ("Open with the short answer", "quick", "high", [
        "Under the main heading, write one or two plain sentences (40 to 320 characters) that answer the page's question.",
        "Put the detail after that."]),
    "opening-off-topic": ("Make the opening name the topic", "quick", "medium", [
        "Rewrite the first sentence so it uses the main heading's own words.",
        "Then give the short answer."]),
    "long-sentences": ("Split the long sentences", "medium", "medium", [
        "Aim for about 20 words a sentence.",
        "One idea per sentence; start a new one at the second \"and\" or \"which\"."]),
    "target-phrase-missing": ("Use the page's target phrase", "quick", "high", [
        "Put the phrase in the title, the main heading and the first 100 words.",
        "Only where it reads naturally and is true. Do not stuff it."]),
    "missing-canonical": ("State the page's official address", "quick", "medium", [
        "In the head, add <link rel=\"canonical\" href=\"the full https address\">.",
        "Use the address the page really lives at."]),
    "not-in-sitemap": ("Put the page in the sitemap", "quick", "medium", [
        "Add the page's full address to sitemap.xml with a real last-changed date.",
        "Tell Bing once it is live."]),
    "noindex-page": ("Check whether the page should be hidden", "quick", "high", [
        "If the page should appear in search, remove the noindex tag or header.",
        "If it should stay hidden, leave it and add it to \"skip\" in beacon.json."]),
}

GENERIC_EFFORT = {"critical": "quick", "warning": "medium", "info": "quick"}
GENERIC_IMPACT = {"critical": "high", "warning": "medium", "info": "low"}


def _action(kind, rows):
    severity, means, fix = audit.RULES[kind]
    title, effort, impact, steps = RECIPES.get(kind, (fix.rstrip("."), GENERIC_EFFORT[severity], GENERIC_IMPACT[severity], [fix]))
    seen = {}
    for row in rows:
        entry = seen.setdefault(row["page"], [])
        if row.get("detail"):
            entry.append(row["detail"])
    pages = [{"page": page, "detail": "; ".join(details)} for page, details in seen.items()]
    return {"id": kind, "severity": severity, "title": title, "why": means, "steps": steps,
            "pages": pages, "count": len(rows), "effort": effort, "impact": impact}


SEVERITY = {"critical": 3, "warning": 2, "info": 1}


def _weight(action):
    """Bigger first: serious beats worth-fixing beats small; then impact; then a quick win gets a nudge."""
    reach = min(action["count"], 5) ** 0.5
    return SEVERITY[action["severity"]] * 100 + IMPACT[action["impact"]] * 10 + reach / EFFORT[action["effort"]]


def plan(site, pages, issues, aeo_result=None):
    """The ordered plan, the score, and a one-line summary. `issues` is what audit.audit returned."""
    from . import aeo as aeo_module
    aeo_result = aeo_result or aeo_module.analyze(site, pages)
    grouped = {}
    for issue in issues:
        grouped.setdefault(issue["kind"], []).append(issue)
    actions = [_action(kind, rows) for kind, rows in grouped.items() if kind in audit.RULES]
    actions.sort(key=lambda a: (-_weight(a), a["title"]))
    quick = [a for a in actions if a["effort"] == "quick" and a["severity"] != "info"]
    critical = [a for a in actions if a["severity"] == "critical"]
    average = aeo_result.get("average")
    if not actions:
        headline = "Nothing needs fixing. Keep an eye on the score as the pages change."
    elif critical:
        headline = f"{len(critical)} serious thing{'s' if len(critical) != 1 else ''} to fix first. Start with \"{actions[0]['title']}\"."
    else:
        headline = f"{len(actions)} things to improve. Start with \"{actions[0]['title']}\"."
    return {
        "site": {"key": site.key, "name": site.name, "url": site.url},
        "generated_at": datetime.datetime.now().isoformat(timespec="minutes"),
        "score": average,
        "score_label": aeo_module.label(average) if average is not None else None,
        "pages_scored": aeo_result.get("scored_pages", 0),
        "headline": headline,
        "actions": actions,
        "quick_wins": [a["id"] for a in quick[:5]],
        "counts": {"critical": sum(1 for i in issues if i["severity"] == "critical"),
                   "warning": sum(1 for i in issues if i["severity"] == "warning"),
                   "info": sum(1 for i in issues if i["severity"] == "info")},
    }


def _page_rows(site, pages, aeo_result):
    from .extra import target_phrase
    rows = []
    for name, p in sorted(pages.items()):
        if name in site.skip:
            continue
        row = aeo_result["pages"].get(name, {})
        rows.append({"page": name, "label": site.label(name), "url": site.url_of(name),
                     "title": p.title, "words": p.words, "target": target_phrase(site, name),
                     "score": row.get("score")})
    return rows


def brief(site, pages, issues, aeo_result=None, fmt="md"):
    """The plan written for a chat assistant. Markdown by default; `json` for a program."""
    from . import aeo as aeo_module
    aeo_result = aeo_result or aeo_module.analyze(site, pages)
    p = plan(site, pages, issues, aeo_result)
    rows = _page_rows(site, pages, aeo_result)
    if fmt == "json":
        return {
            "schema": "beacon.brief/1",
            "site": p["site"], "generated_at": p["generated_at"], "headline": p["headline"],
            "score": p["score"], "score_label": p["score_label"], "pages_scored": p["pages_scored"],
            "counts": p["counts"], "actions": p["actions"], "pages": rows,
            "rules": {a["id"]: {"severity": a["severity"], "means": audit.RULES[a["id"]][1], "fix": audit.RULES[a["id"]][2]}
                      for a in p["actions"]},
            "guard_rails": [
                "Use only facts that are on the site or in this brief. Never invent a number, a quote, a date or a person.",
                "Ask the owner before deleting a page, changing an address, or removing content.",
                "Change one page at a time, then run: python run.py check <site folder>",
                "Keep the site's own voice and language.",
                "A score is a reading of page facts, not a promise that an AI engine will quote the page.",
            ],
            "commands": {"check": "python run.py check <site> --live", "report": "python run.py report <site>",
                         "coach": "python run.py coach <site>"},
        }
    lines = [
        f"# Brief for {site.name}",
        "",
        f"Site: {site.url or 'not published yet'}  ",
        f"Generated: {p['generated_at']}  ",
        f"AI-answer score: {p['score'] if p['score'] is not None else 'not enough pages'} ({p['score_label'] or 'n/a'})  ",
        f"Needs fixing: {p['counts']['critical']} serious, {p['counts']['warning']} worth fixing, {p['counts']['info']} small",
        "",
        "## What I want from you",
        p["headline"],
    ]
    if p["actions"]:
        lines += ["Work through the plan in order. Change one page at a time. Keep every fact that is already there,",
                  "and do not invent numbers, quotes, people or dates. Ask me before you delete a page or change its address."]
    else:
        lines += ["Nothing needs changing right now. Read the page facts below, and keep the pages as they are.",
                  "If you change something, run the check again."]
    lines += ["", "## The plan"]
    if not p["actions"]:
        lines.append("Nothing to change right now.")
    for n, action in enumerate(p["actions"], 1):
        lines.append(f"### {n}. {action['title']}  ({action['severity']}, {action['effort']})")
        lines.append(action["why"])
        for step in action["steps"]:
            lines.append(f"- {step}")
        if action["pages"]:
            shown = ", ".join(row["page"] if not row["detail"] else f"{row['page']} ({row['detail']})"
                              for row in action["pages"][:8])
            lines.append(f"- Pages: {shown}{' and more' if len(action['pages']) > 8 else ''}")
        lines.append("")
    lines += ["## The pages as they are now", "",
              "| Page | Words | Target phrase | Score | Title |", "|---|---:|---|---:|---|"]
    for row in rows:
        lines.append(f"| {row['label']} | {row['words']} | {row['target'] or '—'} | {row['score'] if row['score'] is not None else '—'} | {row['title'].replace('|', '/')} |")
    lines += ["", "## Guard rails", ""]
    for rule in [
        "Use only facts on the site or in this brief. Never invent a number, a quote, a date or a person.",
        "Ask before deleting a page, changing an address, or removing content.",
        "Change one page at a time, then run the check again.",
        "Keep the site's own voice and language.",
        "The score reads page facts. It is not a promise that an AI engine will quote the page.",
    ]:
        lines.append(f"- {rule}")
    lines += ["", "## After each change", "", "```", "python run.py check <site folder> --live", "python run.py coach <site>", "```", ""]
    return "\n".join(lines)


def save(site, text):
    """Write the brief inside Beacon's own folder for the site. A site's own folder is never touched."""
    path = store.DATA / site.key / "brief.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path
