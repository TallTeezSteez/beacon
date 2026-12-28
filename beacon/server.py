"""The dashboard: a small web page served only to this computer.

It listens on 127.0.0.1, and every request for data must carry the token made at start-up, so no other
program or website can read your numbers or press the buttons.
"""
import http.server
import json
import pathlib
import secrets
import threading
import urllib.parse
import webbrowser

from . import audit, aeo, coach, extra, imports, indexnow, market, store
from .cli import open_site, run_check, run_numbers
from .page import read_pages
from .site import Site, is_address

WEB = pathlib.Path(__file__).resolve().parent / "web"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}
PARTS = ("downloads", "traffic", "keywords", "questions", "ranks", "mentions", "weight")
BUSY = threading.Lock()  # one check or numbers run at a time


def site_state(key, info):
    """Everything the page shows for one site: the newest of each part, and the history for the trend lines."""
    snaps = store.snapshots(key)
    out = {"key": key, "name": info["name"], "where": store.where(info), "remote": is_address(store.where(info)), "address": "",
           "label": {}, "missing_folder": False, "has_releases": False, "read": None}
    site = None
    try:
        site = Site(store.where(info))
        out["address"] = site.url
        out["label"] = {site.page_name(p): site.label(site.page_name(p)) for p in site.page_files()}
        out["has_releases"] = bool(site.releases)
        if site.remote and site.crawl:
            out["read"] = {"at": site.crawl.get("read_at"), "pages": len(site.crawl.get("pages", {})), "stopped": site.crawl.get("stopped", ""),
                           "left_unread": site.crawl.get("left_unread", 0)}
        out["phrases"] = phrase_rows(site)
    except SystemExit:
        out["missing_folder"] = True
    check = next((s for s in reversed(snaps) if "issues" in s), None)
    out["check"] = {k: check.get(k) for k in ("day", "checked_at", "live", "counts", "issues", "changed", "pages")} if check else None
    out["aeo"] = check.get("aeo") if check else None
    if check and out["aeo"] and site:
        saved = out["aeo"]
        pseudo = {"average": saved.get("average"), "scored_pages": len(saved.get("pages", {})),
                  "pages": {name: {"score": value} for name, value in saved.get("pages", {}).items()}}
        out["plan"] = coach.plan(site, {}, check["issues"], pseudo)
    else:
        out["plan"] = None
    out["since"] = store.since(key)
    latest = next((s for s in reversed(snaps) if "gathered_at" in s), None)
    out["numbers"] = {"gathered_at": latest.get("gathered_at"), "day": latest.get("day"), "notes": latest.get("notes", []),
                      **{p: latest.get(p, []) for p in PARTS if p != "traffic"}} if latest else None
    imported = next((s for s in reversed(snaps) if "search" in s), None)
    if imported:
        data = imported["search"]
        heads, body = imports.table(data)
        out["search"] = {"summary": imports.summary(data), "heads": heads, "body": body}
    else:
        out["search"] = None
    # GitHub keeps 14 days of release-page traffic, so stitch every snapshot's rows into one long record
    seen = {}
    for s in snaps:
        for r in s.get("traffic", []):
            seen[(r["page"], r["day"], r["kind"])] = r
    out["traffic"] = sorted(seen.values(), key=lambda r: (r["day"], r["page"], r["kind"]))
    out["market"] = market.state(key, site, check, latest)
    out["history"] = [{"day": s.get("day"),
                       "downloads": sum(r["downloads"] for r in s["downloads"]) if s.get("downloads") else None,
                       "by_page": {p: sum(r["downloads"] for r in s["downloads"] if r["page"] == p) for p in {r["page"] for r in s["downloads"]}} if s.get("downloads") else None,
                       "critical": s["counts"]["critical"] if s.get("counts") else None,
                       "warning": s["counts"]["warning"] if s.get("counts") else None,
                       "gaps": sum(1 for r in s["keywords"] if r["on_page"] != "yes") if s.get("keywords") else None}
                      for s in snaps]
    return out


def phrase_rows(site):
    """One row a page for the dashboard's phrase boxes: what is in force now, and where it came from."""
    saved = store.phrases(site.key)
    rows = []
    for name in sorted({site.page_name(f) for f in site.page_files()} - site.skip, key=lambda n: (n != "index", n)):
        seeds = [str(s) for s in site.seeds.get(name) or []]
        rows.append({"page": name, "label": site.label(name), "seeds": seeds, "target": str(site.targets.get(name) or ""),
                     "target_used": extra.target_phrase(site, name),
                     "from": "the dashboard" if name in saved["seeds"] or name in saved["targets"] else "the site's beacon.json" if seeds or site.targets.get(name) else ""})
    return rows


def set_phrases(site, given):
    """Saves what the dashboard's phrase boxes hold. Only what differs from the site's own beacon.json is kept, in
    Beacon's own folder. Raises ValueError with a plain sentence when a box holds something it should not."""
    pages = {site.page_name(f) for f in site.page_files()} - site.skip
    rows = given.get("pages") if isinstance(given, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("Beacon could not read that.")
    file_seeds, file_targets = site.config.get("seeds", {}), site.config.get("targets", {})
    saved = store.phrases(site.key)
    seeds, targets = dict(saved["seeds"]), dict(saved["targets"])
    for row in rows:
        name = row.get("page") if isinstance(row, dict) else None
        if name not in pages:
            raise ValueError(f"\"{name}\" is not a page of this site.")
        mine = store.clean_phrases(row.get("seeds"))
        target = (store.clean_phrases([row.get("target") or ""]) or [""])[0]
        for box, value, in_file in ((seeds, mine, list(file_seeds.get(name) or [])), (targets, target, str(file_targets.get(name) or ""))):
            if value == in_file:
                box.pop(name, None)  # the same as the site's own file: nothing to keep
            else:
                box[name] = value
    store.save_phrases(site.key, seeds, targets)
    return sum(1 for row in rows if store.clean_phrases(row.get("seeds")))


def full_state():
    return {"sites": [site_state(k, v) for k, v in store.sites().items()],
            "rules": {k: {"severity": v[0], "means": v[1], "fix": v[2]} for k, v in audit.RULES.items()}}


def make_handler(token, where):
    def hosts():
        return {f"127.0.0.1:{where['port']}", f"localhost:{where['port']}"}

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def _allowed(self):
            if self.headers.get("Host") not in hosts():
                return False  # a request aimed here from another name: refuse
            return secrets.compare_digest(self.headers.get("X-Beacon-Token") or "", token)

        def do_GET(self):
            path = urllib.parse.urlparse(self.path).path
            if path == "/api/state":
                return self._send(200, full_state()) if self._allowed() else self._send(403, {"error": "Open Beacon from its own start button."})
            if self.headers.get("Host") not in hosts():
                return self._send(403, b"", "text/plain")
            name = "index.html" if path in ("/", "") else path.lstrip("/")
            f = (WEB / name).resolve()
            if WEB not in f.parents or not f.is_file():
                return self._send(404, b"Not found", "text/plain; charset=utf-8")
            self._send(200, f.read_bytes(), TYPES.get(f.suffix, "application/octet-stream"))

        def do_POST(self):
            if not self._allowed():
                return self._send(403, {"error": "Open Beacon from its own start button."})
            parts = urllib.parse.urlparse(self.path).path.strip("/").split("/")
            adding = parts == ["api", "sites", "add"]
            if not adding and (len(parts) != 4 or parts[:2] != ["api", "site"]):
                return self._send(404, {"error": "Unknown action."})
            key, action = ("", "add") if adding else (parts[2], parts[3])
            info = store.sites().get(key)
            if not adding and not info:
                return self._send(404, {"error": "That site is not on the list."})
            if action == "forget":  # only takes it off the list; nothing on disk is removed
                store.forget_site(key)
                return self._send(200, {"said": ["Taken off the list."], "state": full_state()})
            if not BUSY.acquire(blocking=False):
                return self._send(409, {"error": "Beacon is already working on something. Give it a minute."})
            lines = []
            try:
                if adding:
                    try:
                        size = min(int(self.headers.get("Content-Length") or 0), 4000)
                        where = str(json.loads(self.rfile.read(size).decode("utf-8")).get("where", "")).strip()
                    except (ValueError, AttributeError):
                        where = ""
                    if not where:
                        return self._send(400, {"error": "Type a website address (like example.com) or a folder on this computer."})
                    site = open_site(where)
                    store.add_site(site)
                    return self._send(200, {"said": [f"Added {site.name}."], "added": site.key, "state": full_state()})
                if action == "market":  # one change to the marketing notebook; nothing is sent anywhere
                    try:
                        size = min(int(self.headers.get("Content-Length") or 0), 20000)
                        change = json.loads(self.rfile.read(size).decode("utf-8"))
                        said = market.apply(key, change if isinstance(change, dict) else {})
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        return self._send(400, {"error": "Beacon could not read that."})
                    except ValueError as err:  # market.apply says in plain words what was wrong
                        return self._send(400, {"error": str(err)})
                    return self._send(200, {"said": [said], "state": full_state()})
                site = Site(store.where(info))
                if action == "phrases":  # saved in Beacon's own folder; the site's folder is not touched, and nothing is sent anywhere yet
                    try:
                        size = min(int(self.headers.get("Content-Length") or 0), 60000)
                        count = set_phrases(site, json.loads(self.rfile.read(size).decode("utf-8")))
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        return self._send(400, {"error": "Beacon could not read that."})
                    except ValueError as err:
                        return self._send(400, {"error": str(err)})
                    return self._send(200, {"said": [f"Saved. {count} page{'' if count == 1 else 's'} now ha{'s' if count == 1 else 've'} starting phrases. "
                                                     "Press Refresh numbers to look up what people type around them."], "state": full_state()})
                if action == "check":
                    run_check(site, live=True, say=lines.append)
                elif action == "accept":
                    run_check(site, live=False, accept=True, say=lines.append, fresh=False)
                elif action == "numbers":
                    run_numbers(site, say=lines.append)
                elif action == "tell" and site.remote:
                    lines.append("Telling Bing needs the site's key file, so it works for a site whose folder is on this computer.")
                elif action == "tell":
                    lines.append(indexnow.tell(site)[1])
                elif action == "brief":
                    pages = read_pages(site)
                    _, issues = audit.audit(site, pages=pages)
                    return self._send(200, {"said": ["Brief ready to paste into a chat."],
                                            "brief": coach.brief(site, pages, issues, aeo.analyze(site, pages)),
                                            "state": full_state()})
                else:
                    return self._send(404, {"error": "Unknown action."})
            except SystemExit as err:
                return self._send(500, {"error": str(err)})
            except Exception as err:  # the page should get a sentence, not a dropped connection
                return self._send(500, {"error": f"That did not work: {err}"})
            finally:
                BUSY.release()
            self._send(200, {"said": lines, "state": full_state()})

    return Handler


class Server(http.server.ThreadingHTTPServer):
    # Windows would otherwise let a second Beacon share the first one's port, and then neither answers properly.
    allow_reuse_address = False


def serve(open_browser=True, port=4480):
    token = secrets.token_urlsafe(24)
    where = {"port": port}
    httpd = None
    for candidate in (port, 0):  # the usual port, or any free one when another Beacon already has it
        try:
            httpd = Server(("127.0.0.1", candidate), make_handler(token, where))
            break
        except OSError:
            continue
    if httpd is None:
        raise SystemExit("Beacon could not open a port on this computer. Close other copies of Beacon and try again.")
    real = where["port"] = httpd.server_address[1]
    address = f"http://127.0.0.1:{real}/#t={token}"
    print(f"Beacon is open at {address}\nLeave this window open while you use it. Close it (or press Ctrl+C) to stop.", flush=True)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(address)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nBeacon closed.")
    return 0

