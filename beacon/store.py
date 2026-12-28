"""What Beacon remembers: the sites it looks after, a dated snapshot of each run, and each site's baseline.

Everything is plain JSON.
  <data>/sites.json                        name -> folder or address     (this computer only, never in git)
  <data>/<site>/<date>.json                one snapshot per day          (this computer only, never in git)
  <data>/<site>/mirror/                    a site added by its address: the copy of its pages the checks read
  <site folder>/beacon-baseline.json       the page facts that must not change by accident (kept with the site, in git)
  <data>/<site>/baseline.json              the same, for a site added by its address

<data> is the `data` folder beside the code. When Beacon runs as Beacon.exe there is no folder beside the code,
so it is the Beacon/data folder under %LOCALAPPDATA% instead. Setting BEACON_DATA puts it anywhere you like.
"""
import datetime
import json
import os
import pathlib
import re
import sys

HOME = pathlib.Path(__file__).resolve().parent.parent
FROZEN = bool(getattr(sys, "frozen", False))  # true inside Beacon.exe


def _data_folder():
    if os.environ.get("BEACON_DATA"):
        return pathlib.Path(os.environ["BEACON_DATA"])
    if FROZEN:
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or str(pathlib.Path.home() / ".local" / "share")
        return pathlib.Path(base) / "Beacon" / "data"
    return HOME / "data"


DATA = _data_folder()


def _read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


# ---------- the list of sites

def sites():
    return _read(DATA / "sites.json", {})


def where(info):
    """What to hand to Site() for one entry of the list: its address, or its folder."""
    return info.get("address") or info["folder"]


def add_site(site):
    known = sites()
    entry = {"name": site.name, "address": site.url} if site.remote else {"name": site.name, "folder": str(site.folder)}
    if known.get(site.key) != entry:
        known[site.key] = entry
        _write(DATA / "sites.json", known)


def forget_site(key):
    known = sites()
    if known.pop(key, None) is not None:
        _write(DATA / "sites.json", known)
        return True
    return False


# ---------- snapshots: one per site per day

def save_snapshot(site, snap):
    day = snap.get("day") or datetime.date.today().isoformat()
    old = _read(DATA / site.key / f"{day}.json", {})
    old.update(snap)  # a check and a numbers run on the same day share one file
    _write(DATA / site.key / f"{day}.json", old)


def snapshots(key):
    """Every snapshot of a site, oldest first."""
    folder = DATA / key
    return [_read(f, {}) for f in sorted(folder.glob("20*.json"))] if folder.is_dir() else []


def snapshot_of(key, day):
    """One day's snapshot of a site, or an empty one when there is none yet."""
    return _read(DATA / key / f"{day}.json", {})


def since(key):
    """What the newest check fixed and what is new, set against the last check from an earlier day. With no
    earlier day to look back to, it is set against the first check of the same day. None when there is nothing
    to compare. A problem is told apart by its kind and its page, so a detail that only changed its wording
    is not counted as new."""
    checks = [s for s in snapshots(key) if "issues" in s]
    if not checks:
        return None
    now = checks[-1]
    pairs = lambda rows: {(r["kind"], r["page"]) if isinstance(r, dict) else (r[0], r[1]) for r in rows}
    if len(checks) > 1:
        before, label = pairs(checks[-2]["issues"]), checks[-2].get("day") or "the check before"
    elif "first_issues" in now:
        before, label = pairs(now["first_issues"]), "the first check today"
    else:
        return None
    current = pairs(now["issues"])
    rows = lambda found: [{"kind": k, "page": p} for k, p in sorted(found)]
    return {"since": label, "fixed": rows(before - current), "new": rows(current - before)}


# ---------- phrases set from the dashboard. They are kept here, in Beacon's own folder, so a site's folder is never written to.

PHRASE_CHARS = 80
PHRASES_A_PAGE = 5


def clean_phrases(given):
    """A page's phrases as a tidy list, from a list or from text with commas or new lines between them.
    Raises ValueError with a plain sentence. Phrases are sent to search engines, so nothing private may be in one."""
    parts = given if isinstance(given, list) else re.split(r"[,\n]", str(given or ""))
    out = []
    for part in parts:
        phrase = " ".join(str(part).split())
        if not phrase or phrase.lower() in (p.lower() for p in out):
            continue
        if len(phrase) > PHRASE_CHARS:
            raise ValueError(f"A phrase can be {PHRASE_CHARS} characters at most: \"{phrase[:30]}...\" is longer.")
        if re.search(r"@|://|\\|www\.", phrase):
            raise ValueError(f"\"{phrase[:40]}\" looks like an email, a web address or a file path. A phrase is sent to search engines, "
                             "so use only the plain words someone would type.")
        out.append(phrase)
    if len(out) > PHRASES_A_PAGE:
        raise ValueError(f"Give a page {PHRASES_A_PAGE} starting phrases at most. One to three is plenty.")
    return out


def phrases(key):
    """What the dashboard saved for a site: {"seeds": {page: [phrases]}, "targets": {page: phrase}}."""
    saved = _read(DATA / key / "phrases.json", {})
    part = lambda name: saved.get(name) if isinstance(saved, dict) and isinstance(saved.get(name), dict) else {}
    return {"seeds": part("seeds"), "targets": part("targets")}


def save_phrases(key, seeds, targets):
    _write(DATA / key / "phrases.json", {"seeds": seeds, "targets": targets})


# ---------- the baseline: catches a page losing something by accident

def page_facts(pages, site):
    """The few facts per page whose silent loss would hurt: title, main heading, canonical, noindex, search-data types."""
    return {name: {"title": p.title, "h1": next((t for lvl, t in p.heading_texts if lvl == 1), ""), "canonical": p.canonical or "",
                   "noindex": not p.indexable, "types": sorted(p.types()), "description": p.desc or ""}
            for name, p in pages.items() if name not in site.skip}


def drift(site, pages):
    """Compares the pages with the site's saved baseline. Returns (serious, small): lists of plain sentences.
    Serious: something search engines rely on vanished. Small: wording changed."""
    base = _read(site.baseline_file, None)
    now = page_facts(pages, site)
    if base is None:
        return [], [], now
    return (*lost(site, base, now), now)


def lost(site, base, now):
    """(serious, small): what went missing or changed between two sets of page facts, as plain sentences."""
    serious, small = [], []
    for name, old in base.items():
        new = now.get(name)
        label = site.label(name)
        if new is None:
            serious.append(f"{label}: the page is gone")
            continue
        if old.get("title") and not new["title"]:
            serious.append(f"{label}: the title was removed")
        elif old.get("title") != new["title"]:
            small.append(f"{label}: title changed")
        if old.get("h1") and not new["h1"]:
            serious.append(f"{label}: the main heading was removed")
        if old.get("canonical") and old["canonical"] != new["canonical"]:
            serious.append(f"{label}: the official address changed from {old['canonical']} to {new['canonical'] or 'nothing'}")
        if new["noindex"] and not old.get("noindex"):
            serious.append(f"{label}: the page now asks search engines not to list it")
        for t in sorted(set(old.get("types", [])) - set(new["types"])):
            serious.append(f"{label}: the {t} search data was removed")
        if old.get("description") != new["description"]:
            small.append(f"{label}: description changed")
    return serious, small


def accept(site, facts):
    path = site.baseline_file
    if _read(path, None) != facts:  # leave the file alone when nothing changed, so the site's history stays quiet
        _write(path, facts)
