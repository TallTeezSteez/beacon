"""Beacon's commands. Run `beacon` with no words to see them."""
import datetime
import json
import pathlib
import re
import sys

from . import aeo, audit, coach, crawl, extra, imports, indexnow, market, numbers, store
from .page import read_pages
from .site import NOT_PAGES, Site, is_address

HELP = """Beacon: free search and AI-answer checks for any website, and traction numbers for your own.

  beacon open                     open the dashboard in your browser
  beacon check [site] [--live]    run the SEO check on a site's built pages (--live also tests the live site)
  beacon check example.com        read any live website by its address and check it
  beacon try <copy> [site]        set a copy of a site's folder against the site: what the copy fixes, what it breaks (saves nothing)
  beacon numbers [site]           gather downloads, keyword ideas, rankings, mentions and page weight
  beacon tell [site] [pages]      tell Bing which pages changed (all pages if none are named)
  beacon report [site]            the latest check and numbers as plain text
  beacon score [site]             the AI-answer score for every page, and the facts behind it
  beacon coach [site]             the ordered plan: what to fix first, why, and how (--json, --write)
  beacon brief [site]             the plan written for a chat assistant (--json)
  beacon import <file> [site]     read a Search Console or Bing export you downloaded (no key)
  beacon gaps [site] <page>       phrases people type whose words that page does not use
  beacon market [site]            the marketing notebook as plain text: the business card, the plan, ideas
  beacon add <folder or address>  add a site to Beacon's list: a folder on this computer, or an address like example.com
  beacon sites                    show the list
  beacon forget <site>            take a site off the list (its folder is not touched)
  beacon explain <problem>        what a problem means and how to fix it
  beacon mcp                      let a chat assistant read Beacon over a pipe (MCP, stdio)

[site] is a name from the list, a folder or an address. Leave it out inside a site's folder, or when there is only one site.
After a change you made on purpose trips the "changed by accident" guard, run:  beacon check --accept
To check without touching anything in the site's folder, add --look.
"""


def looks_like_address(word):
    """True for https://example.com and for a bare example.com, but not for a file name such as about.html."""
    if is_address(word):
        return True
    if not re.fullmatch(r"[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(/\S*)?", word):
        return False
    return word.split("/")[0].rsplit(".", 1)[1].lower() not in NOT_PAGES | {"html", "htm", "php"}


def open_site(where):
    """A Site from a folder on this computer, a full address, or a bare one like example.com."""
    where = str(where).strip().strip('"')
    if where and not is_address(where) and pathlib.Path(where).is_dir():
        return Site(where)
    if looks_like_address(where):
        return Site(crawl.resolve(where))  # one request, to learn where the address really lives
    raise SystemExit(f"\"{where}\" is not a folder on this computer and not a website address.")


def is_site_word(word):
    return word in store.sites() or pathlib.Path(word).is_dir() or looks_like_address(word)


def find_site(arg=None):
    known = store.sites()
    if arg and arg in known:
        return Site(store.where(known[arg]))
    if arg:
        return open_site(arg)
    here = pathlib.Path.cwd()
    if (here / "beacon.json").exists():
        return Site(here)
    if len(known) == 1:
        return Site(store.where(next(iter(known.values()))))
    raise SystemExit("Which site? Name one (`beacon sites` lists them) or run this inside the site's folder.")


def run_check(site, live=False, accept=False, look=False, say=print, fresh=True):
    """Runs the check, saves it, and returns the exit code: 1 when something critical needs fixing.
    A site added by its address is read from the live site first; fresh=False reuses the last copy."""
    if site.remote:
        if fresh or not site.crawl:
            crawl.crawl(site, say=say)
            live = True
        look = False  # its baseline lives in Beacon's own folder, so nothing of the site's is touched either way
    pages = read_pages(site)
    _, issues = audit.audit(site, live=live, pages=pages)
    scored = aeo.analyze(site, pages)
    serious, small, facts = store.drift(site, pages)
    n = audit.counts(issues)
    where = "the live site" if site.remote else "built pages" + (" and the live site" if live else "")
    say(f"Beacon check, {site.name} ({where}): {len(pages)} pages, {n['critical']} critical, {n['warning']} warning, {n['info']} info")
    for i in issues:
        say(f"  {i['severity'].upper():8} {i['kind']:26} {i['page']:12} {i['detail']}")
    held = serious and not accept
    for line in serious:
        say(f"  {'CHANGED ' if held else 'accepted'} {line}")
    if held:
        say("  Something search engines rely on went missing since the last good check. If you meant it, run:  beacon check --accept")
    elif not look:
        store.accept(site, facts)  # the new state becomes the one to guard
    store.add_site(site)
    today = datetime.date.today().isoformat()
    snap = {"day": today, "checked_at": datetime.datetime.now().isoformat(timespec="minutes"),
            "live": live, "counts": n, "issues": issues, "changed": {"serious": serious if held else [], "small": small},
            "pages": [{"page": name, "title_chars": len(p.title), "description_chars": len(p.desc or ""), "words": p.words,
                       "pictures": len(p.imgs), "links": len(p.links), "sentence_words": _sentence_words(p),
                       "target": extra.target_phrase(site, name), "signals": extra.answer_signals(p),
                       "aeo": scored["pages"].get(name, {}).get("score")}
                      for name, p in sorted(pages.items()) if name not in site.skip],
            "schema_types": extra.schema_types(pages, site)}
    snap["aeo"] = {"average": scored["average"], "label": aeo.label(scored["average"]) if scored["average"] is not None else None,
                   "pages": {name: row["score"] for name, row in scored["pages"].items()}}
    if "first_issues" not in store.snapshot_of(site.key, today):  # kept from the day's first check, so later checks can say what got fixed
        snap["first_issues"] = [[i["kind"], i["page"]] for i in issues]
    store.save_snapshot(site, snap)
    change = store.since(site.key)
    if change and (change["fixed"] or change["new"]):
        say(f"  Since {change['since']}: {len(change['fixed'])} fixed, {len(change['new'])} new")
    return 1 if n["critical"] or held else 0


def run_try(copy, site, say=print):
    """Reads a copy of a site and the site itself, both from their folders, and says what the copy would fix and
    what it would break. Nothing is saved and neither folder is touched. Returns 1 when the copy should be held
    back: it brings a new critical problem, or loses something search engines rely on."""
    if site.remote:
        raise SystemExit("A site added by its address has no folder to copy. `beacon try` is for a site whose folder is on this computer.")
    folder = pathlib.Path(str(copy).strip().strip('"'))
    if not folder.is_dir():
        raise SystemExit(f"\"{copy}\" is not a folder on this computer.")
    draft = Site(folder)
    if draft.folder == site.folder:
        raise SystemExit("That is the site's own folder. Give the folder of the copy.")
    read = []
    for side in (site, draft):
        pages = read_pages(side)
        _, issues = audit.audit(side, pages=pages)
        read.append((pages, issues, aeo.analyze(side, pages)["average"]))
    (old_pages, old_issues, old_score), (new_pages, new_issues, new_score) = read
    say(f"Beacon try, {site.name}: the copy in {folder.name} set against the site as it is now (built pages only; nothing is saved)")
    for label, pages, issues, score in (("Now: ", old_pages, old_issues, old_score), ("Copy:", new_pages, new_issues, new_score)):
        n = audit.counts(issues)
        say(f"  {label} {len(pages)} pages, {n['critical']} critical, {n['warning']} warning, {n['info']} info"
            + (f", AI-answer score {score}" if score is not None else ""))
    before = {(i["kind"], i["page"]) for i in old_issues}
    after = {(i["kind"], i["page"]) for i in new_issues}
    for kind, page in sorted(before - after):
        say(f"  FIXED    {kind:26} {page}")
    fresh = [i for i in new_issues if (i["kind"], i["page"]) in after - before]
    for i in fresh:
        say(f"  NEW      {i['severity'].upper():8} {i['kind']:26} {i['page']:12} {i['detail']}")
    lost, _ = store.lost(draft, store.page_facts(old_pages, site), store.page_facts(new_pages, draft))
    for line in lost:
        say(f"  LOST     {line}")
    serious = sum(1 for i in fresh if i["severity"] == "critical")
    if serious or lost:
        say(f"  Hold: the copy brings {serious} new serious problem(s) and loses {len(lost)} thing(s) search engines rely on. Fix the copy first.")
        return 1
    if not (before - after) and not fresh:
        say("  No difference Beacon can see between the copy and the site.")
    else:
        say(f"  Safe to apply as far as Beacon can tell: {len(before - after)} fixed, nothing serious is new, nothing was lost.")
    return 0


def _sentence_words(p):
    """Average words a sentence in the page's paragraphs, or None when there are too few sentences to say."""
    lengths = p.sentence_lengths()
    return round(sum(lengths) / len(lengths)) if len(lengths) >= 10 else None


def run_numbers(site, say=print):
    pages = read_pages(site)
    say(f"Beacon numbers, {site.name}")
    snap = numbers.gather(site, pages, say=say)
    snap["gathered_at"] = datetime.datetime.now().isoformat(timespec="minutes")
    for note in snap["notes"]:
        say(f"  note: {note}")
    store.add_site(site)
    store.save_snapshot(site, snap)
    return 0


def report(site, only_gaps_for=None, gaps=False, say=print):
    """The latest saved numbers as plain text: for a person in a hurry, or a helper that can't open the dashboard."""
    snaps = store.snapshots(site.key)
    check = next((s for s in reversed(snaps) if "issues" in s), None)
    nums = next((s for s in reversed(snaps) if "gathered_at" in s), None)
    if not gaps:
        say(f"Beacon report, {site.name} ({site.url})")
        if check:
            c = check["counts"]
            say(f"SEO check ({check['checked_at']}): {c['critical']} critical, {c['warning']} warning, {c['info']} info")
            score = check.get("aeo") or {}
            if score.get("average") is not None:
                say(f"AI-answer score: {score['average']} ({score.get('label')})")
            for i in check["issues"]:
                say(f"  {i['severity']:8} {i['kind']:26} {site.label(i['page']):14} {i['detail']}")
            change = store.since(site.key)
            if change and (change["fixed"] or change["new"]):
                say(f"Since {change['since']}: {len(change['fixed'])} fixed, {len(change['new'])} new")
                for word, rows in (("fixed", change["fixed"]), ("new", change["new"])):
                    for r in rows:
                        say(f"  {word:8} {r['kind']:26} {site.label(r['page'])}")
        else:
            say("SEO check: not run yet (beacon check)")
        if not nums:
            say("Numbers: not gathered yet (beacon numbers)")
            return 0
        say(f"Numbers ({nums['gathered_at']}):")
        per = {}
        for r in nums.get("downloads", []):
            per[r["page"]] = per.get(r["page"], 0) + r["downloads"]
        say("  downloads: " + (", ".join(f"{site.label(p)} {n}" for p, n in sorted(per.items(), key=lambda x: -x[1])) or "none"))
        days = sorted({r["day"] for r in nums.get("traffic", [])})[-14:]
        say(f"  release-page visitors, last 14 days: {sum(r['people'] for r in nums.get('traffic', []) if r['kind'] == 'views' and r['day'] in days)}")
        say(f"  mentions elsewhere: {len(nums.get('mentions', []))}")
        heavy = [f"{site.label(r['page'])} {r['first_load_kb']} KB" for r in nums.get("weight", []) if (r.get("first_load_kb") or 0) > 400]
        say("  pages over 400 KB on first load: " + (", ".join(heavy) or "none"))
        for n in nums.get("notes", []):
            say(f"  note: {n}")
    if not nums:
        say("No keyword ideas yet (beacon numbers)")
        return 0
    say("Phrases people type whose words the page does not use (seen on 2 or more search engines first):")
    for page in sorted({r["page"] for r in nums.get("keywords", [])}):
        if only_gaps_for and page != only_gaps_for:
            continue
        rows = sorted((r for r in nums["keywords"] if r["page"] == page and r["on_page"] != "yes" and r["kind"] != "starting phrase"),
                      key=lambda r: (-r["engines"], r["phrase"]))
        say(f"  {site.label(page)}: {len(rows)} phrases")
        for r in rows[:40 if only_gaps_for else 8]:
            say(f"    [{r['engines']}/3] {r['phrase']}   (missing: {r['missing']})")
    asked = [r for r in nums.get("questions", []) if r["heading"] != "yes" and (not only_gaps_for or r["page"] == only_gaps_for)]
    if asked:
        say("Questions people ask that no heading on the page asks:")
        for r in sorted(asked, key=lambda r: (-r["engines"], r["page"], r["question"]))[:40 if only_gaps_for else 12]:
            say(f"    [{r['engines']}/3] {site.label(r['page'])}: {r['question']}")
    return 0


def run_score(site, as_json=False, say=print):
    """The AI-answer score per page, with the facts it is built from."""
    pages = read_pages(site)
    result = aeo.analyze(site, pages)
    if as_json:
        print(json.dumps({"site": site.name, "average": result["average"], "pages": result["pages"]}, ensure_ascii=False, indent=1))
        return 0
    avg = result["average"]
    say(f"Beacon AI-answer score, {site.name}: {avg if avg is not None else 'no page long enough to score'}"
        f"{f' ({aeo.label(avg)})' if avg is not None else ''}")
    for name, row in sorted(result["pages"].items()):
        s = row["signals"]
        if not s["scored"]:
            say(f"  {row['score']:3}  {row['label']:13} {site.label(name):26} short page, not counted in the average")
        else:
            say(f"  {row['score']:3}  {row['label']:13} {site.label(name):26} {s['words']} words, {s['h2']} sections, "
                f"{s['numbers_per_100']} numbers per 100 words, comparison {'yes' if s['comparison'] else 'no'}")
    return 0


def run_coach(site, as_json=False, write=False, say=print):
    """What to fix first, in order, with the steps and the pages."""
    pages = read_pages(site)
    _, issues = audit.audit(site, pages=pages)
    result = aeo.analyze(site, pages)
    plan = coach.plan(site, pages, issues, result)
    if write:
        say(f"Brief written to {coach.save(site, coach.brief(site, pages, issues, result))}")
    if as_json:
        print(json.dumps(plan, ensure_ascii=False, indent=1))
        return 0
    say(f"Beacon plan, {site.name}")
    say(f"  {plan['headline']}")
    if plan["score"] is not None:
        say(f"  AI-answer score {plan['score']} ({plan['score_label']}), from {plan['pages_scored']} pages")
    for n, action in enumerate(plan["actions"], 1):
        say(f"\n  {n}. {action['title']}  [{action['severity']}, {action['effort']}]")
        say(f"     {action['why']}")
        for step in action["steps"]:
            say(f"     - {step}")
        if action["pages"]:
            labels = ", ".join(site.label(row["page"]) for row in action["pages"][:8])
            say(f"     Pages: {labels}{' and more' if len(action['pages']) > 8 else ''}")
    return 0


def run_brief(site, as_json=False, say=print):
    pages = read_pages(site)
    _, issues = audit.audit(site, pages=pages)
    print(coach.brief(site, pages, issues, aeo.analyze(site, pages), fmt="json" if as_json else "md"))
    return 0


def run_import(path, site, say=print):
    data = imports.read(path)
    store.save_snapshot(site, {"day": datetime.date.today().isoformat(), "search": data})
    say(f"Read {imports.summary(data)}.")
    say("The dashboard now shows it under \"Search data you imported\". Nothing was sent anywhere.")
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    flags = {a for a in args if a.startswith("--")}
    words = [a for a in args if not a.startswith("--")]
    cmd = words[0] if words else "open" if store.FROZEN else "help"  # double-clicking Beacon.exe opens the dashboard
    rest = words[1:]
    if cmd in ("help", "-h") or "--help" in flags:
        print(HELP)
        return 0
    if cmd == "open":
        from . import server
        return server.serve(open_browser="--no-browser" not in flags)
    if cmd in ("score", "coach", "brief"):
        site = find_site(rest[0] if rest and is_site_word(rest[0]) else None)
        if cmd == "score":
            return run_score(site, as_json="--json" in flags)
        if cmd == "coach":
            return run_coach(site, as_json="--json" in flags, write="--write" in flags)
        return run_brief(site, as_json="--json" in flags)
    if cmd == "import":
        if not rest:
            raise SystemExit("Import what?  beacon import <the file you downloaded> [site]")
        return run_import(rest[0], find_site(rest[1] if len(rest) > 1 else None))
    if cmd == "mcp":
        from . import mcp
        return mcp.serve()
    if cmd == "check":
        return run_check(find_site(rest[0] if rest else None), live="--live" in flags, accept="--accept" in flags, look="--look" in flags)
    if cmd == "try":
        if not rest:
            raise SystemExit("Try what?  beacon try <the folder of the copy> [site]")
        return run_try(rest[0], find_site(rest[1] if len(rest) > 1 else None))
    if cmd == "numbers":
        return run_numbers(find_site(rest[0] if rest else None))
    if cmd == "tell":
        site = find_site(rest[0] if rest and is_site_word(rest[0]) else None)
        pages = rest[1:] if rest and is_site_word(rest[0]) else rest
        ok, line = indexnow.tell(site, pages)
        print(line)
        return 0 if ok else 1
    if cmd in ("report", "gaps"):
        site = find_site(rest[0] if rest and is_site_word(rest[0]) else None)
        words = rest[1:] if rest and is_site_word(rest[0]) else rest
        return report(site, only_gaps_for=words[0] if cmd == "gaps" and words else None, gaps=cmd == "gaps")
    if cmd == "market":
        site = find_site(rest[0] if rest else None)
        snaps = store.snapshots(site.key)
        return market.brief(site.key, site, next((s for s in reversed(snaps) if "issues" in s), None),
                            next((s for s in reversed(snaps) if "gathered_at" in s), None))
    if cmd == "add":
        if not rest:
            raise SystemExit("Add what?  beacon add <folder>   or   beacon add example.com")
        site = open_site(rest[0])
        store.add_site(site)
        if site.remote:
            print(f"Added {site.name} ({site.url}). Now run:  beacon check {site.key}")
        else:
            print(f"Added {site.name} ({site.folder}). Its address: {site.url or 'not found yet: build the site first'}")
        return 0
    if cmd == "sites":
        known = store.sites()
        if not known:
            print("No sites yet. Add one:  beacon add <folder>   or   beacon add example.com")
        for key, s in known.items():
            print(f"  {key:16} {s['name']:20} {store.where(s)}")
        return 0
    if cmd == "forget":
        print("Taken off the list." if rest and store.forget_site(rest[0]) else "No site by that name on the list.")
        return 0
    if cmd == "explain":
        rule = audit.RULES.get(rest[0]) if rest else None
        if not rule:
            print("Problems Beacon knows:\n  " + "\n  ".join(sorted(audit.RULES)))
            return 0
        print(f"{rest[0]} ({rule[0]})\n  What it means: {rule[1]}\n  How to fix it: {rule[2]}")
        return 0
    print(f"Beacon doesn't know \"{cmd}\".\n\n{HELP}")
    return 2
